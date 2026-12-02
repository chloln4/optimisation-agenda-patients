"""Choix des patients dont les RDV peuvent être regroupés."""
from typing import List, Tuple

import pandas as pd

from src.config import (
    IMAG_TYPES, MAX_ECART_REGROUPEMENT_JOURS, MAX_PATIENTS, MAX_RDV_PATIENT, MIN_JOURS_PATIENT, MIN_RDV_PATIENT,
    RECURRENCE_GAP_DAYS, SEANCE_AVANT_IMAGERIE_JOURS,
)


def select_candidates(df: pd.DataFrame) -> List:
    """Patients ayant entre 2 et 8 RDV sur au moins 2 jours, tous compris dans une fenêtre
    de 90 jours (sinon le regroupement décalerait des RDV de plusieurs mois) ;
    on garde les 200 au plus fort potentiel."""
    groups = df.groupby("IPP").agg(
        nb_rdv=("id_rdv", "count"),
        nb_jours=("DateRDV", "nunique"),
        premier=("DateRDV", "min"),
        dernier=("DateRDV", "max"),
    )
    groups["potentiel"] = groups["nb_rdv"] * groups["nb_jours"]
    ecart = (groups["dernier"] - groups["premier"]).dt.days
    filtered = groups[
        (groups["nb_rdv"] >= MIN_RDV_PATIENT)
        & (groups["nb_rdv"] <= MAX_RDV_PATIENT)
        & (groups["nb_jours"] >= MIN_JOURS_PATIENT)
        & (ecart <= MAX_ECART_REGROUPEMENT_JOURS)
    ]
    return filtered.nlargest(min(MAX_PATIENTS, len(filtered)), "potentiel").index.tolist()


def validate_patient_constraints(patient_rdvs: pd.DataFrame) -> Tuple[bool, str]:
    """Exclut les patients dont le parcours ne doit pas être regroupé."""
    cats = patient_rdvs["cat_acte"].tolist()
    dates = patient_rdvs["DateRDV"].tolist()

    # 1. Séance prévue bien avant une imagerie : parcours incohérent
    im_dates = [d for d, c in zip(dates, cats) if c in IMAG_TYPES]
    se_dates = [d for d, c in zip(dates, cats) if c == "Seance"]
    if im_dates and se_dates and min(se_dates) < max(im_dates) - pd.Timedelta(days=SEANCE_AVANT_IMAGERIE_JOURS):
        return False, "Séance beaucoup trop tôt avant imagerie (>6 mois)"

    # 2. Même acte répété à intervalle régulier : suivi programmé à ne pas déplacer
    if "Libellé_long_acte" in patient_rdvs.columns:
        for libelle, grp in patient_rdvs.groupby("Libellé_long_acte"):
            if pd.isna(libelle) or str(libelle).strip().lower() in ("nan", "", "none") or len(grp) < 2:
                continue
            dates_grp = grp.sort_values("DateRDV")["DateRDV"].tolist()
            ecarts = [(b - a).days for a, b in zip(dates_grp, dates_grp[1:])]
            if any(e >= RECURRENCE_GAP_DAYS for e in ecarts):
                return False, (f"RDV récurrent : '{libelle}' ({len(dates_grp)} occurrences, "
                               f"écarts {ecarts} jours), suivi programmé à ne pas déplacer")

    return True, "OK"


def filter_valid_patients(df: pd.DataFrame, candidates: List) -> List:
    """Garde les candidats dont le parcours peut être regroupé."""
    valid, _ = split_valid_patients(df, candidates)
    return valid


def split_valid_patients(df: pd.DataFrame, candidates: List):
    """Renvoie (patients retenus, [(patient exclu, raison)])."""
    valid, invalid = [], []
    candidate_set = set(candidates)
    for ipp, rdvs in df[df["IPP"].isin(candidate_set)].groupby("IPP"):
        ok, reason = validate_patient_constraints(rdvs)
        (valid if ok else invalid).append(ipp if ok else (ipp, reason))
    # Conserver l'ordre de potentiel décroissant
    order = {ipp: i for i, ipp in enumerate(candidates)}
    valid.sort(key=order.get)
    return valid, invalid
