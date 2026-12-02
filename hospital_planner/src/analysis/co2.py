"""Distance et CO2 économisés grâce aux venues évitées (facteurs ADEME)."""
import pandas as pd

from src.config import (
    CO2_AMBULANCE_G_KM, CO2_KG_PAR_ARBRE_AN, CO2_VOITURE_G_KM, PASSAGERS_MOYENS, PROPORTION_AMBULANCE,
)


def co2_kg_aller_retour(distance_km) -> float:
    """CO2 (kg) d'un aller-retour domicile-hôpital : moitié ambulance, moitié voiture, 2 passagers."""
    if pd.isna(distance_km) or distance_km == 0:
        return 0.0
    dist_ar = distance_km * 2
    g = (dist_ar * CO2_AMBULANCE_G_KM * PROPORTION_AMBULANCE
         + dist_ar * CO2_VOITURE_G_KM * (1 - PROPORTION_AMBULANCE)) / PASSAGERS_MOYENS
    return g / 1000.0


def add_co2_and_savings(df: pd.DataFrame) -> pd.DataFrame:
    """Ajoute le CO2 par trajet et les économies par patient ; affiche le total."""
    df = df.copy()
    avant_col = "DateRDV_avant" if "DateRDV_avant" in df.columns else "DateRDV"
    avant = df[avant_col].astype(str).str[:10]

    df["co2_kg_trajet"] = df["distance"].apply(co2_kg_aller_retour).round(3)

    jours_avant = avant.groupby(df["IPP"]).nunique()
    jours_apres = df.groupby("IPP")["DateRDV_apres"].nunique()
    jours_eco = (jours_avant - jours_apres).clip(lower=0)
    dist_moy = df.groupby("IPP")["distance"].mean()

    km_eco = (jours_eco * dist_moy * 2).round(2)
    co2_eco = (jours_eco * dist_moy.apply(co2_kg_aller_retour)).round(3)

    df["jours_economises"] = df["IPP"].map(jours_eco).fillna(0).astype(int)
    # Économie répartie sur les RDV du patient, pour que la somme de la colonne donne le total
    nb_rdv = df.groupby("IPP")["IPP"].transform("count")
    df["km_economises"] = (df["IPP"].map(km_eco).fillna(0) / nb_rdv).round(3)
    df["co2_kg_economise"] = (df["IPP"].map(co2_eco).fillna(0) / nb_rdv).round(4)

    total_km = float(km_eco.sum())
    total_co2 = float(co2_eco.sum())
    print("\n🌍 CALCUL ÉCOLOGIQUE")
    print(f"► Jours de venue évités : {int(jours_eco.sum())}")
    print(f"► Distance économisée : {total_km:.1f} km")
    print(f"► CO2 économisé       : {total_co2:.2f} kg (≈ {total_co2 / CO2_KG_PAR_ARBRE_AN:.1f} arbres sur un an)")
    df.attrs["km_economises"] = total_km
    df.attrs["co2_kg_economise"] = total_co2
    return df
