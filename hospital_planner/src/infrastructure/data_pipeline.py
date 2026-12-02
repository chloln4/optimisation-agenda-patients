import pandas as pd

from src.config import CONTROL_GAP_DAYS
from src.domain.rules import classify_act, effective_advance, effective_duration

REQUIRED_COLUMNS = {
    "id_rdv", "IPP", "DateRDV", "HeureRDV", "temps_avance_requis", "Durée", "Type_acte", "UF_réalisatrice",
}


def parse_dates(series: pd.Series) -> pd.Series:
    """Accepte les dates françaises (31/12/2025) comme ISO (2025-12-31)."""
    iso = pd.to_datetime(series, format="%Y-%m-%d", errors="coerce")
    fr = pd.to_datetime(series, format="%d/%m/%Y", errors="coerce")
    return iso.fillna(fr)


def prepare_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Nettoyage et enrichissement pour le modèle"""
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"Colonnes manquantes dans le fichier : {sorted(missing)}")

    df = df.copy()
    # 1. Typage
    df["DateRDV"] = parse_dates(df["DateRDV"])
    # Heure entière (10) ou « 10:00 » : on garde l'heure
    heure = df["HeureRDV"].astype(str).str.split(":").str[0]
    df["HeureRDV"] = pd.to_numeric(heure, errors="coerce").fillna(8).astype(int)
    df["temps_avance_requis"] = pd.to_numeric(df["temps_avance_requis"], errors="coerce").fillna(0).astype(int)
    df["Durée"] = pd.to_numeric(df["Durée"], errors="coerce").fillna(20).astype(int)
    if "distance" in df.columns:
        df["distance"] = pd.to_numeric(df["distance"], errors="coerce").fillna(0.0)
    else:
        df["distance"] = 0.0

    df = df.dropna(subset=["DateRDV"])

    # 2. Règles métier (durées et temps d'avance effectifs)
    df["cat_acte"] = df.apply(classify_act, axis=1)
    df["dur_eff"] = [effective_duration(c, b) for c, b in zip(df["cat_acte"], df["Durée"])]
    df["adv_eff"] = [effective_advance(c, b) for c, b in zip(df["cat_acte"], df["temps_avance_requis"])]

    return df


def mark_control_rdv(df: pd.DataFrame) -> pd.DataFrame:
    """Marque les RDV de contrôle : même patient, même acte, espacés d'au moins 90 jours."""
    df = df.copy()
    df["is_control_fixed"] = False

    key_cols = ["IPP", "cat_acte"]
    for col in ("Code_acte", "Libellé_long_acte"):
        if col in df.columns:
            key_cols.append(col)

    for _, grp in df.groupby(key_cols, dropna=False):
        if len(grp) < 2:
            continue
        grp = grp.sort_values("DateRDV")
        dates = grp["DateRDV"].tolist()
        idxs = grp.index.tolist()
        for i in range(1, len(idxs)):
            if (dates[i] - dates[i - 1]).days >= CONTROL_GAP_DAYS:
                df.loc[idxs[i], "is_control_fixed"] = True
    return df
