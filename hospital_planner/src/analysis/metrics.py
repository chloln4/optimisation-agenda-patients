"""Indicateurs de l'optimisation (repris de l'algorithme final)."""
import pandas as pd


def compute_metrics(df: pd.DataFrame) -> dict:
    """Calcule les indicateurs à partir du planning de sortie."""
    nb_total = len(df)
    nb_opt = int(df["Optimise"].sum())
    nb_dec = int(df["Jour_decale"].sum())

    par_patient = df.groupby("IPP").agg(
        nb_rdv=("id_rdv", "count"),
        jours_avant=("DateRDV_avant", "nunique"),
        jours_apres=("DateRDV_apres", "nunique"),
        optimise=("Optimise", "any"),
    )
    par_patient["visites_evitees"] = par_patient["jours_avant"] - par_patient["jours_apres"]
    ameliores = par_patient[par_patient["visites_evitees"] > 0]

    jours_groupes = df.groupby(["IPP", "DateRDV_apres"]).size()
    decales = df.loc[df["Jour_decale"], "Nb_jours_decalage"]

    return {
        "nb_rdv": nb_total,
        "nb_rdv_optimises": nb_opt,
        "nb_rdv_decales": nb_dec,
        "decalage_moyen_jours": float(decales.mean()) if len(decales) else 0.0,
        "decalage_max_jours": int(decales.abs().max()) if len(decales) else 0,
        "visites_evitees": int(par_patient["visites_evitees"].sum()),
        "patients_ameliores": int(len(ameliores)),
        "patients_optimises": int(par_patient["optimise"].sum()),
        "journees_groupees": int((jours_groupes >= 2).sum()),
        "top_patients": ameliores.nlargest(10, "visites_evitees").reset_index().to_dict("records"),
    }


def print_metrics(df: pd.DataFrame) -> dict:
    m = compute_metrics(df)
    print("\n" + "=" * 60)
    print("📊 MÉTRIQUES D'OPTIMISATION")
    print("=" * 60)
    pct = m["nb_rdv_decales"] / m["nb_rdv_optimises"] * 100 if m["nb_rdv_optimises"] else 0
    print(f"► RDV optimisés : {m['nb_rdv_optimises']} sur {m['nb_rdv']}")
    print(f"► RDV décalés   : {m['nb_rdv_decales']} ({pct:.1f} % des optimisés)")
    if m["nb_rdv_decales"]:
        print(f"   décalage moyen {m['decalage_moyen_jours']:.1f} j, max {m['decalage_max_jours']} j")
    print(f"► Jours de venue évités : {m['visites_evitees']} "
          f"({m['patients_ameliores']} patients sur {m['patients_optimises']} optimisés)")
    print(f"► Journées avec au moins 2 RDV pour un même patient : {m['journees_groupees']}")
    if m["top_patients"]:
        print("► Patients les plus améliorés :")
        for row in m["top_patients"][:5]:
            print(f"   • {row['IPP']} : {row['jours_avant']} → {row['jours_apres']} jours ({row['nb_rdv']} RDV)")
    return m
