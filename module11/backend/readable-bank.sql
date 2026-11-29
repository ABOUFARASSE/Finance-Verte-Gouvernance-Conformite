-- Preserve previously submitted attempts and the original wording of questions already drawn.
alter table qcm11.questions drop constraint questions_bank_version_check;
alter table qcm11.questions add constraint questions_bank_version_check check (bank_version in (1,2,3));
alter table qcm11.questions add column explanation text;
alter table qcm11.attempts drop constraint attempts_bank_version_check;
alter table qcm11.attempts add constraint attempts_bank_version_check check (bank_version in (1,2,3));
alter table qcm11.attempts drop constraint attempts_question_count_by_version;
alter table qcm11.attempts add constraint attempts_question_count_by_version
  check ((bank_version=1 and cardinality(question_ids)=(number+1)*8)
      or (bank_version in (2,3) and cardinality(question_ids)=20));

create or replace function public.module11_quiz(p_action text, p_digest text, p_input jsonb, p_client text)
returns jsonb language plpgsql security invoker set search_path = '' as $$
declare
  cfg qcm11.settings%rowtype;
  person qcm11.students%rowtype;
  attempt qcm11.attempts%rowtype;
  name_value text;
  opened boolean;
  next_number integer;
  permitted integer;
  ids integer[];
  n_correct integer;
  response jsonb;
  best numeric;
  result_count integer;
begin
  -- The public API wrapper authenticates commands by server-side credential hash.
  -- Limit credential checks per client, and periodically purge expired counters.
  if random() < 0.01 then
    delete from qcm11.rate_limit where window_start < now() - interval '30 minutes';
  end if;
  insert into qcm11.rate_limit (client, window_start, count)
  values (p_client, date_trunc('minute', now()), 1)
  on conflict (client) do update set
    count=case when qcm11.rate_limit.window_start=excluded.window_start
               then least(qcm11.rate_limit.count+1, 81) else 1 end,
    window_start=excluded.window_start
  returning count into permitted;
  if permitted > 80 then
    return jsonb_build_object('error','Trop de requêtes. Réessayez dans une minute.', 'status',429);
  end if;

  if p_action in ('results','set_open','delete_result') then
    select * into cfg from qcm11.settings where id;
    if cfg.admin_hash is distinct from p_digest then
      return jsonb_build_object('error','Code enseignant incorrect.', 'status',403);
    end if;
    if p_action='set_open' then
      if jsonb_typeof(p_input->'open') is distinct from 'boolean' then
        return jsonb_build_object('error','État demandé invalide.', 'status',400);
      end if;
      update qcm11.settings set is_open=(p_input->>'open')::boolean where id returning is_open into cfg.is_open;
    elsif p_action='delete_result' then
      update qcm11.attempts set answers=null, correct=null, deleted_at=now()
      where id::text=p_input->>'attempt' and submitted_at is not null and deleted_at is null;
      if not found then
        return jsonb_build_object('error','Résultat introuvable ou déjà supprimé.', 'status',404);
      end if;
    end if;
    select coalesce(jsonb_agg(jsonb_build_object('id',a.id,'student',s.label,'name',s.name,
             'attempt',a.number,'submitted',a.submitted_at,'correct',a.correct,
             'total',cardinality(a.question_ids),'score',round(20.0*a.correct/cardinality(a.question_ids),2),
             'best',round(a.best,2))
           order by a.submitted_at desc),'[]'::jsonb) into response
      from (
        select *, max(20.0*correct/cardinality(question_ids)) over (partition by student_id) best
        from qcm11.attempts where submitted_at is not null and deleted_at is null
      ) a join qcm11.students s on a.student_id=s.id;
    return jsonb_build_object('open',cfg.is_open,'results',response);
  end if;

  if p_action not in ('start','submit','corrections') then
    return jsonb_build_object('error','Action inconnue.','status',400);
  end if;
  select is_open into opened from qcm11.settings where id for share;
  if opened is distinct from true and p_action <> 'corrections' then
    return jsonb_build_object('error','Le QCM est fermé par l’enseignant.','status',423);
  end if;
  select * into person from qcm11.students where secret_hash=p_digest and active for update;
  if not found then
    return jsonb_build_object('error','Code étudiant invalide.','status',403);
  end if;
  if p_action='corrections' then
    name_value := regexp_replace(trim(coalesce(p_input->>'name','')), '[[:space:]]+', ' ', 'g');
    if person.name is not null and lower(person.name) <> lower(name_value) then
      return jsonb_build_object('error','Utilisez les mêmes prénom et nom que lors de la remise.','status',403);
    end if;
    select coalesce(jsonb_agg(jsonb_build_object(
      'number',a.number,'questions',a.items) order by a.number),'[]'::jsonb) into response
    from (
      select t.number, jsonb_agg(jsonb_build_object(
        'prompt',q.prompt,'choices',q.choices,'answer',q.answer,
        'selected',(t.answers->>q.id::text)::integer,'explanation',q.explanation
      ) order by pos.ordinality) as items
      from qcm11.attempts t
      cross join lateral unnest(t.question_ids) with ordinality as pos(id,ordinality)
      join qcm11.questions q on q.id=pos.id
      where t.student_id=person.id and t.submitted_at is not null and t.deleted_at is null
      group by t.number
    ) a;
    return jsonb_build_object('attempts',response);
  end if;
  if p_action='start' then
    name_value := regexp_replace(trim(coalesce(p_input->>'name','')), '[[:space:]]+', ' ', 'g');
    if char_length(name_value) not between 2 and 120 then
      return jsonb_build_object('error','Saisissez votre nom et votre prénom.','status',400);
    end if;
    if person.name is null then
      update qcm11.students set name=name_value where id=person.id;
    elsif lower(person.name) <> lower(name_value) then
      return jsonb_build_object('error','Ce code est déjà associé à un autre nom. Utilisez la même saisie ou contactez l’enseignant.','status',403);
    end if;
    select * into attempt from qcm11.attempts where student_id=person.id and submitted_at is null;
    if not found then
      select count(*)::integer+1 into next_number from qcm11.attempts where student_id=person.id;
      if next_number > 3 then
        select max(20.0*correct/cardinality(question_ids)), count(correct) into best,result_count
        from qcm11.attempts where student_id=person.id and deleted_at is null;
        return jsonb_build_object('complete',true,'best',round(best,2),'retained',result_count);
      end if;
      select array_agg(q.id order by q.block, q.draw_order) into ids from (
        select id, session, block, draw_order,
          row_number() over(partition by session,block order by draw_order) position
        from (
          select id, session, block, random() draw_order
          from qcm11.questions question
          where question.bank_version=3 and not exists(
            select 1 from qcm11.attempts used
            cross join lateral unnest(used.question_ids) as prior(id)
            where used.student_id=person.id and (prior.id - 1) % 200 = (question.id - 1) % 200
          )
        ) candidates
      ) q where q.position <= case
        when (q.block='A') = (((q.session - next_number + 4) % 4) < 2) then 3
        else 2 end;
      if cardinality(ids) is distinct from 20 then
        return jsonb_build_object('error','La banque ne permet pas de constituer cette tentative.','status',503);
      end if;
      insert into qcm11.attempts(student_id,number,question_ids,bank_version)
      values(person.id,next_number,ids,3) returning * into attempt;
    end if;
    select jsonb_agg(jsonb_build_object('id',q.id,'block',q.block,'prompt',q.prompt,'choices',q.choices)
                    order by pos.ordinality) into response
    from unnest(attempt.question_ids) with ordinality pos(id,ordinality)
    join qcm11.questions q on q.id=pos.id;
    return jsonb_build_object('id',attempt.id,'number',attempt.number,'questions',response);
  end if;

  select * into attempt from qcm11.attempts
  where id::text=p_input->>'attempt' and student_id=person.id;
  if not found or attempt.deleted_at is not null then
    return jsonb_build_object('error','Tentative introuvable.','status',404);
  end if;
  if attempt.submitted_at is null then
    if jsonb_typeof(p_input->'answers') is distinct from 'object' then
      return jsonb_build_object('error','Réponses invalides.','status',400);
    end if;
    if exists (
      select 1 from jsonb_each(p_input->'answers') as a(key,value)
      where not exists (
        select 1 from unnest(attempt.question_ids) as question(id)
        where question.id::text=a.key
      ) or (a.value #>> '{}') is null or (a.value #>> '{}') !~ '^[0-3]$'
    ) then
      return jsonb_build_object('error','La remise contient une réponse invalide.','status',400);
    end if;
    select count(*)::integer into n_correct from qcm11.questions q
      where q.id=any(attempt.question_ids) and q.answer::text=(p_input->'answers')->>q.id::text;
    update qcm11.attempts set answers=p_input->'answers', correct=n_correct, submitted_at=now()
      where id=attempt.id returning * into attempt;
  end if;
  select max(20.0*correct/cardinality(question_ids)) into best from qcm11.attempts
    where student_id=person.id and deleted_at is null;
  return jsonb_build_object('attempt',attempt.number,'correct',attempt.correct,
      'total',cardinality(attempt.question_ids),'score',round(20.0*attempt.correct/cardinality(attempt.question_ids),2),
      'best',round(best,2));
end;
$$;
revoke all on function public.module11_quiz(text,text,jsonb,text) from public, anon, authenticated;
grant execute on function public.module11_quiz(text,text,jsonb,text) to service_role;
