"""Atelier 5. Produire un stress à deux facteurs et comparer les réponses."""
from modele import prevision, tableau, graphique, exporter

CHOC_DEMANDE, CHOC_ENERGIE = .20, .50
APPORT, COUSSIN, DSCR_MIN = 8, 3, 1.20
RETARD_SOLAIRE = 1  # Années de retard de livraison du PPA dans le test dédié.
DEMANDE_FRONTIERE = .10
# Le scénario de taux et les paramètres du prêt restent ceux du cas.
options = [
    ("Détention, prêt 14", dict()),
    ("PPA, prêt 5", dict(ppa=True, pret=5)),
    ("PPA, fonds propres", dict(ppa=True, pret=0, apport=APPORT)),
]
trajectoires = [(nom, prevision(CHOC_DEMANDE, CHOC_ENERGIE, **fin))
                for nom, fin in options]

def scenario(demande, energie):
    return prevision(demande, energie, ppa=True, pret=5)[0]

def seuil(critere, limite, demande):
    """Premier choc énergie qui amène l’indicateur A1 à sa limite.
    À demande fixée, le prix réduit le flux, avec une pente qui change à impôt nul.
    """
    bas, haut = 0.0, 1.0
    if scenario(demande, bas)[critere] <= limite:
        return 0.0
    while scenario(demande, haut)[critere] > limite:
        haut *= 2
    for _ in range(60):
        milieu = (bas + haut) / 2
        if scenario(demande, milieu)[critere] > limite:
            bas = milieu
        else:
            haut = milieu
    return haut

limite_dscr = seuil("dscr", DSCR_MIN, DEMANDE_FRONTIERE)
limite_cash = seuil("cash", COUSSIN, DEMANDE_FRONTIERE)
demandes_frontiere = [i / 100 for i in range(0, 31, 5)]
prix_dscr = [100 * seuil("dscr", DSCR_MIN, d) for d in demandes_frontiere]
prix_cash = [100 * seuil("cash", COUSSIN, d) for d in demandes_frontiere]
grille = [[100*d, 100*e, ligne["cash"], ligne["dscr"],
           "Oui" if ligne["cash"] >= COUSSIN else "Non",
           "Oui" if ligne["dscr"] >= DSCR_MIN else "Non"]
          for d in (0, .10, .20) for e in (0, .30, .50, .70)
          for ligne in [scenario(d, e)]]

def minimum(lignes, cle):
    return min(lignes, key=lambda ligne: ligne[cle])

synthese = []
for nom, lignes in trajectoires:
    cash, dscr = minimum(lignes, "cash"), minimum(lignes, "dscr")
    synthese.append([nom, cash["cash"], f"A{cash['annee']}", dscr["dscr"],
                     f"A{dscr['annee']}", "Oui" if cash["cash"] >= COUSSIN
                     and dscr["dscr"] >= DSCR_MIN else "Non"])

sans_apport = prevision(CHOC_DEMANDE, CHOC_ENERGIE, pret=0, ppa=True)
apport_min = max(0, COUSSIN - minimum(sans_apport, "cash")["cash"])
financement_ppa = dict(pret=0, ppa=True, apport=APPORT)
ppa_a_lheure = trajectoires[-1][1]
ppa_retarde = prevision(CHOC_DEMANDE, CHOC_ENERGIE, retard_solaire=RETARD_SOLAIRE,
                        **financement_ppa)
comparaison_livraison = [[f"A{a['annee']}", a["cash"], b["cash"], a["dscr"], b["dscr"]]
                         for a, b in zip(ppa_a_lheure, ppa_retarde)]
annees = [f"A{i}" for i in range(1, 6)]
duree_retard = f"{RETARD_SOLAIRE} an" + ("s" if RETARD_SOLAIRE > 1 else "")
RESULTATS = {
    "tableaux": [
        tableau("Grille A1 • PPA et prêt de 5", ["Baisse CA (%)", "Énergie + (%)",
                "Cash (M MAD)", "DSCR (×)", "Coussin OK", "DSCR OK"], grille),
        tableau("Bilan des financements sur A1–A5", ["Montage", "Cash min.", "Année",
                "DSCR min. (×)", "Année", "Deux seuils respectés"], synthese),
        tableau("Seuils de décision et besoin de fonds propres", ["Indicateur", "Valeur", "Unité"],
                [[f"Choc énergie au seuil de DSCR en A1 (ventes −{100*DEMANDE_FRONTIERE:g} %)", 100*limite_dscr, "%"],
                 [f"Choc énergie au coussin de trésorerie en A1 (ventes −{100*DEMANDE_FRONTIERE:g} %)", 100*limite_cash, "%"],
                 ["Apport minimal pour le coussin A1–A5, sans nouveau prêt", apport_min, "M MAD"]]),
        tableau(f"Contrat financé par apport • retard solaire de {duree_retard}",
                ["Année", "Cash à l’heure (M MAD)", "Cash retard (M MAD)", "DSCR à l’heure (×)", "DSCR retard (×)"],
                comparaison_livraison)],
    "graphiques": [
        graphique("Frontières de résistance en A1 selon la baisse des ventes", "Hausse du prix de l’énergie (%)",
            [f"{100*d:.0f} %" for d in demandes_frontiere],
            [("Seuil du DSCR", prix_dscr), ("Coussin de trésorerie", prix_cash)]),
        graphique("Trajectoires de trésorerie", "M MAD", annees,
           [(nom, [x["cash"] for x in lignes]) for nom, lignes in trajectoires]
           + [("Coussin", [COUSSIN]*5)]),
        graphique("Trajectoires de couverture de la dette", "DSCR (×)", annees,
           [(nom, [x["dscr"] for x in lignes]) for nom, lignes in trajectoires]
           + [("Seuil", [DSCR_MIN]*5)])],
    "commentaires": [
        f"Pour une demande en baisse de {100*DEMANDE_FRONTIERE:g} %, le PPA avec prêt de 5 atteint le seuil de DSCR à +{100*limite_dscr:.2f} % d’énergie et le coussin à +{100*limite_cash:.2f} %. Le premier seuil est celui de {'couverture' if limite_dscr <= limite_cash else 'trésorerie'}.",
        f"En l’absence de nouveau prêt, il faut au moins {apport_min:.3f} M MAD d’apport en A1 pour atteindre le coussin sur les cinq clôtures. Le DSCR minimal sans nouveau prêt vaut {minimum(sans_apport, 'dscr')['dscr']:.2f}× ; injecter davantage de fonds propres sans modifier le service de la dette ne change pas ce ratio.",
        "La baisse de demande réduit l’EBITDA mais libère du BFR dans ce modèle à ratio de 20 %. Le surcoût d’énergie frappe l’exposition résiduelle. Comparer séparément l’année de la contrainte de couverture et celle de la contrainte de cash ; les tests ne donnent pas une probabilité de défaut."
    ],
}
def fr(valeur, precision=3):
    return f"{valeur:.{precision}f}".replace(".", ",").replace("-", "−")


def lecture_retard():
    if not RETARD_SOLAIRE:
        return ("Les deux trajectoires sont identiques lorsque le retard est nul. "
                "Ce cas contrôle que l’écart provient bien du calendrier de livraison.")
    a, b = ppa_a_lheure[1], ppa_retarde[1]
    manque_cash = max(0, COUSSIN - b["cash"])
    manque_flux = max(0, DSCR_MIN * b["service"] - b["cfads"])
    return (
        f"En A2, le cash passe de {fr(a['cash'])} à {fr(b['cash'])} M MAD et le DSCR "
        f"de {fr(a['dscr'])} à {fr(b['dscr'])}×. Le retard décale le gain du contrat et "
        "maintient l’exposition au prix du réseau. À échéancier inchangé, il manque "
        f"{fr(manque_cash)} M MAD de trésorerie pour atteindre le coussin d’A2 "
        f"et {fr(manque_flux)} M MAD de flux disponible pour atteindre le DSCR cible "
        "en A2. L’apport agit sur le premier écart. Pour le second, il faut agir "
        "sur les flux ou revoir le service de la dette."
    )


cash_ppa, dscr_ppa = (minimum(ppa_a_lheure, critere) for critere in ("cash", "dscr"))
cash_ppa_dette = minimum(trajectoires[1][1], "cash")
dscr_ppa_dette = minimum(trajectoires[1][1], "dscr")
acceptes = [ligne[0] for ligne in synthese if ligne[-1] == "Oui"]
decision = ("Montages qui respectent les deux limites sur toutes les clôtures : "
            + ", ".join(acceptes) + "." if acceptes
            else "Aucun montage ne respecte les deux limites sur toutes les clôtures.")
reference = grille[0]
exemple = grille[6]
def constat(oui):
    return "respecté" if oui == "Oui" else "franchi"

RESULTATS["entete_pdf"] = {
    "titre": "Stress tests et décisions adaptatives",
    "introduction": (
        "Module 11, séance 3. Corrigé commenté de l’atelier 5, cas Maghreb Agro-Industries. "
        "Le PPA est un contrat d’achat d’électricité. Le DSCR rapporte le flux disponible "
        "au service de la dette. Les limites du cas sont "
        f"{fr(COUSSIN, 1)} M MAD (millions de dirhams marocains) et {fr(DSCR_MIN, 2)}×."
    ),
}
lectures_tableaux = [
    (f"Sans choc, la trésorerie atteint {fr(reference[2])} M MAD et le DSCR "
     f"{fr(reference[3])}×. À −10 % de ventes et +30 % d’énergie, le surcoût est "
     f"de {fr(.30 * 8 * 1.02)} M MAD et la trésorerie atteint {fr(grille[5][2])} M MAD "
     f"pour un DSCR de {fr(grille[5][3])}×. À +50 % d’énergie, ils valent "
     f"{fr(exemple[2])} M MAD et {fr(exemple[3])}× (coussin {constat(exemple[4])}, "
     f"seuil de DSCR {constat(exemple[5])}). La baisse des ventes réduit la marge, "
     "tandis que la libération initiale de besoin en fonds de roulement amortit la baisse "
     "de trésorerie. Le renchérissement touche les achats de réseau encore exposés."),
    (f"Avec −{fr(100 * CHOC_DEMANDE, 0)} % de ventes et +{fr(100 * CHOC_ENERGIE, 0)} % "
     "sur l’énergie, le PPA avec prêt de 5 atteint son point bas de trésorerie en "
     f"A{cash_ppa_dette['annee']} ({fr(cash_ppa_dette['cash'])} M MAD) et son point "
     f"bas de couverture en A{dscr_ppa_dette['annee']} ({fr(dscr_ppa_dette['dscr'])}×). "
     f"{decision} Sans prêt neuf, la dette historique reste à servir."),
    (f"À −{fr(100 * DEMANDE_FRONTIERE, 1)} % de ventes, les limites d’énergie sont "
     f"+{fr(100 * limite_dscr, 2)} % pour le DSCR et +{fr(100 * limite_cash, 2)} % "
     "pour le coussin. Un zéro signale une limite déjà atteinte à prix inchangé. "
     f"L’apport minimal de {fr(apport_min)} M MAD protège le coussin sur les cinq "
     "clôtures sans prêt neuf. Il ne crée aucun flux d’exploitation et laisse inchangé "
     "le DSCR à échéancier constant."),
    lecture_retard(),
]
lectures_figures = [
    ("En abscisse, lisez l’ampleur de la baisse des ventes. Pour cette baisse, la courbe "
     "la plus basse donne la première limite. Les points au-dessus des deux courbes enfreignent "
     "les deux exigences. La pente change lorsque l’impôt devient nul : le surcoût cesse "
     "alors de procurer une économie d’impôt. Les courbes décrivent des seuils conditionnels "
     "en A1, sans estimer la probabilité de ces chocs."),
    (f"Avec l’apport de {fr(APPORT, 1)} M MAD, la liquidité est minimale en "
     f"A{cash_ppa['annee']} à {fr(cash_ppa['cash'])} M MAD. Le solde de clôture "
     "cumule les flux des périodes, les dépenses de transition et le financement. "
     f"Sa marge sur le coussin est de {fr(cash_ppa['cash'] - COUSSIN)} M MAD au point bas. "
     "Une remontée en fin de plan ne couvre pas un besoin de financement antérieur. "
     "Les résultats annuels ne mesurent pas le creux infra-annuel."),
    (f"Le PPA financé par fonds propres atteint un minimum de {fr(dscr_ppa['dscr'])}× "
     f"en A{dscr_ppa['annee']}. Le profil reflète les flux disponibles de chaque année et "
     "l’échéancier. Sous 1×, les flux disponibles sont insuffisants pour payer le service "
     f"de l’année. Entre 1× et {fr(DSCR_MIN, 2)}×, ils peuvent couvrir les échéances tout en manquant "
     "la marge exigée dans ce cas. Remplacer le prêt neuf par un apport réduit le service. "
     "Augmenter l’apport seul, à dette inchangée, relève la trésorerie mais ne relève "
     "pas ce ratio. En comité, suivre séparément les deux seuils et la date de livraison."),
]
for cle, lectures in (("tableaux", lectures_tableaux), ("graphiques", lectures_figures)):
    for bloc, lecture in zip(RESULTATS[cle], lectures):
        bloc["interpretation"] = lecture

if __name__ == "__main__":
    exporter(RESULTATS, "stress")
