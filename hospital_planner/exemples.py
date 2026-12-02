"""Jeu de RDV fictif, au format de l'export brut, pour essayer le planificateur sans données réelles.

    python hospital_planner/exemples.py            # écrit exemples/rdv_exemple.csv
"""
import os
import random

import pandas as pd

# Communes dont les coordonnées sont connues sans géocodage (src/config.py, MANUAL_COORDS)
VILLES = ["PLOUBERT", "LANNEUFRET", "LHOPITAL CAMFROUT", "LANDIVISIAU CEDEX", "LAMPAUL GUIMILLIAU",
          "PLOUGASTE-DAOULAS", "POUGUERNEAU", "LANARVILLY"]

ACTES = [
    # (libellé, type, secteur, UF réalisatrice, durée)
    ("IRM du genou", "Salle", "IMAGERIE", 8301, 30),
    ("Scanner thoracique", "Salle", "IMAGERIE", 8302, 20),
    ("radiographie du poignet", "Salle", "IMAGERIE", 8301, 15),
    ("échographie abdominale", "Salle", "IMAGERIE", 8303, 20),
    ("consultation de cardiologie", "Médecin", "CONSULTATION", 2011, 20),
    ("consultation de rhumatologie", "Médecin", "CONSULTATION", 2021, 20),
    ("consultation pré-anesthésique", "Médecin", "CONSULTATION", 2031, 15),
    ("bilan sanguin", "Salle", "HDJ", 2514, 15),
]


def make_sample(start="2026-01-05", seed=42) -> pd.DataFrame:
    """RDV fictifs : patients à plusieurs RDV dispersés (à regrouper) et cas à ne pas toucher."""
    rng = random.Random(seed)
    start = pd.Timestamp(start)
    rows = []

    def add(ipp, day_offset, hour, acte, ville):
        lib, typ, secteur, uf, duree = acte
        rows.append({
            "IPP": ipp,
            "DateRDV": (start + pd.Timedelta(days=day_offset)).strftime("%d/%m/%Y"),
            "HeureRDV": hour,
            "Durée": duree,
            "Libellé_long_acte": lib,
            "Type_acte": typ,
            "Libellé_du_secteur": secteur,
            "UF_réalisatrice": uf,
            "Code_acte": lib[:6].upper().replace(" ", "-"),
            "Ville": ville,
        })

    # 1. Patients avec 2 à 4 RDV répartis sur plusieurs jours d'un même mois : à regrouper
    for k in range(12):
        ipp = 700000 + k
        ville = rng.choice(VILLES)
        actes = rng.sample(ACTES, rng.randint(2, 4))
        base = rng.randint(0, 20)
        for acte in actes:
            add(ipp, base + rng.randint(0, 25), rng.randint(8, 16), acte, ville)

    # 2. Patients à un seul RDV : inchangés
    for k in range(10):
        add(710000 + k, rng.randint(0, 50), rng.randint(8, 16), rng.choice(ACTES), rng.choice(VILLES))

    # 3. RDV trop éloignés (5 mois) : pas de regroupement
    add(720000, 0, 9, ACTES[4], VILLES[0])
    add(720000, 150, 9, ACTES[0], VILLES[0])

    # 4. Suivi hebdomadaire du même acte : ne doit pas être déplacé
    for week in range(3):
        add(730000, 7 * week, 10, ACTES[7], VILLES[1])

    df = pd.DataFrame(rows).sort_values(["DateRDV", "HeureRDV"]).reset_index(drop=True)
    return df


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "exemples", "rdv_exemple.csv")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    make_sample().to_csv(out, index=False)
    print(f"Exemple fictif écrit : {os.path.normpath(out)}")
