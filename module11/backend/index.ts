const origin = "https://aboufarasse.github.io";
const headers = {
  "access-control-allow-origin": origin,
  "access-control-allow-methods": "POST, OPTIONS",
  "access-control-allow-headers": "content-type",
  "content-type": "application/json; charset=utf-8",
  "cache-control": "no-store",
};

const send = (data: unknown, status = 200) => new Response(JSON.stringify(data), { status, headers });
const url = Deno.env.get("SUPABASE_URL");
const service = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
const adminActions = new Set(["results", "set_open", "delete_result"]);
const studentActions = new Set(["start", "submit", "corrections"]);

async function digest(value: string) {
  const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
  return Array.from(new Uint8Array(bytes), n => n.toString(16).padStart(2,"0")).join("");
}

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers });
  if (req.method !== "POST") return send({ error: "Méthode non autorisée." },405);
  try {
    const raw = await req.text();
    if (raw.length > 16000) return send({ error: "Requête trop volumineuse." },413);
    const input = JSON.parse(raw);
    if (!input || typeof input !== "object" || Array.isArray(input)) return send({error:"Requête invalide."},400);
    const admin = adminActions.has(input.action);
    if (!admin && !studentActions.has(input.action)) return send({ error:"Action inconnue." },400);
    if (typeof input.code !== "string") return send({ error:"Code requis." },400);
    const code = input.code.trim().toUpperCase();
    if (!(admin ? /^[A-Z2-9]{24}$/ : /^[A-Z2-9]{8}$/).test(code)) return send({ error:"Code invalide." },403);
    if (!url || !service) throw new Error("Configuration du serveur manquante.");
    const client = req.headers.get("cf-connecting-ip") || req.headers.get("x-real-ip") ||
      req.headers.get("x-forwarded-for")?.split(",").at(-1)?.trim() || "unknown";
    const { action, code: _code, ...data } = input;
    const res = await fetch(url + "/rest/v1/rpc/module11_quiz", {
      method: "POST",
      headers: { apikey: service, authorization: "Bearer " + service, "content-type":"application/json" },
      body: JSON.stringify({ p_action: action, p_digest: await digest(code),
         p_input: data, p_client: await digest("module11:" + client.slice(0,128)) }),
    });
    if (!res.ok) {
      console.error("QCM11 database error", res.status, (await res.json()).code);
      return send({ error:"Le service du QCM est momentanément indisponible." },502);
    }
    const result = await res.json();
    return send(result, result.status || 200);
  } catch (error) {
    if (error instanceof SyntaxError) return send({ error:"Requête invalide." },400);
    console.error("QCM11 edge", error instanceof Error ? error.name : "Error");
    return send({ error:"Le service du QCM est momentanément indisponible." },500);
  }
});
