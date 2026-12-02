"""Préparation du fichier brut : temps d'avance, distance domicile-hôpital, identifiant de RDV.

Seuls les noms de communes sont envoyés au géocodeur ArcGIS, jamais de données patient.
Les coordonnées obtenues sont mises en cache dans data/cache_villes.csv.
"""
import os
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import pandas as pd
from geopy.geocoders import ArcGIS
from haversine import Unit, haversine

from src.config import CACHE_VILLES_FILE, MANUAL_COORDS, REF_COORDS
from src.domain.rules import calculate_advance_requis
from src.infrastructure.io_utils import read_csv_smart

MAX_WORKERS = 10


def build_query(city, postal_code=None):
    """Requête de géocodage : le code postal lève l'ambiguïté des homonymes (Saint-Sauveur...)."""
    cp = str(postal_code or "").strip().split(".")[0]
    if cp.startswith("99") or "BELGIQUE" in city:  # 99xxx : code INSEE d'un pays étranger
        return city
    if len(cp) == 4:  # code postal lu comme un nombre (01000 -> 1000)
        cp = "0" + cp
    return f"{city} {cp}, France" if len(cp) == 5 and cp.isdigit() else f"{city}, France"


def get_coords_for_city(geolocator, city, postal_code=None):
    """Récupère (ville, latitude, longitude) ; NaN si la ville est introuvable."""
    if city in MANUAL_COORDS:
        return city, MANUAL_COORDS[city][0], MANUAL_COORDS[city][1]
    try:
        location = geolocator.geocode(build_query(city, postal_code), timeout=10)
        if location:
            return city, location.latitude, location.longitude
    except Exception as e:
        print(f"⚠️ Erreur de géocodage sur {city}: {e}")
    return city, np.nan, np.nan


def geocode_cities(cities, cache_file=CACHE_VILLES_FILE, use_network=True, postal_codes=None) -> pd.DataFrame:
    """Coordonnées des villes : manuelles, puis cache, puis ArcGIS (si use_network)."""
    df_villes = pd.DataFrame({"Ville": list(cities)})
    if cache_file and os.path.exists(cache_file):
        df_cache = pd.read_csv(cache_file).drop_duplicates("Ville")
        df_villes = df_villes.merge(df_cache[["Ville", "latitude", "longitude"]], on="Ville", how="left")
    else:
        df_villes["latitude"] = np.nan
        df_villes["longitude"] = np.nan

    for city, (lat, lon) in MANUAL_COORDS.items():
        mask = df_villes["Ville"] == city
        df_villes.loc[mask, ["latitude", "longitude"]] = [lat, lon]

    cities_todo = df_villes.loc[df_villes["latitude"].isna(), "Ville"].tolist()
    if cities_todo and use_network:
        print(f"   -> Géocodage de {len(cities_todo)} communes via ArcGIS ({MAX_WORKERS} threads)...")
        geolocator = ArcGIS(user_agent="hospital_planner_opti")
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            postal_codes = postal_codes or {}
            futures = [executor.submit(get_coords_for_city, geolocator, c, postal_codes.get(c))
                       for c in cities_todo]
            for count, future in enumerate(as_completed(futures), start=1):
                city, lat, lon = future.result()
                df_villes.loc[df_villes["Ville"] == city, ["latitude", "longitude"]] = [lat, lon]
                if count % 50 == 0:
                    print(f"      ... {count}/{len(cities_todo)} communes traitées")
        if cache_file:
            os.makedirs(os.path.dirname(cache_file), exist_ok=True)
            df_villes.dropna(subset=["latitude"]).to_csv(cache_file, index=False)
            print("   -> Cache des communes mis à jour.")
    elif cities_todo:
        print(f"   -> {len(cities_todo)} communes sans coordonnées (géocodage désactivé) : distance 0.")

    return df_villes


def process_raw_data(input_path, output_path, use_network=True, cache_file=CACHE_VILLES_FILE):
    """Fichier brut -> fichier complet (temps_avance_requis, distance, id_rdv).

    output_path=None : rien n'est enregistré (utile sans géocodage, pour ne pas réutiliser
    plus tard un fichier dont les distances sont à 0).
    """
    print(f"🌍 Préparation de {input_path}...")
    df = read_csv_smart(input_path)

    # 1. Temps d'avance (s'il n'est pas déjà fourni)
    if "temps_avance_requis" not in df.columns:
        df["temps_avance_requis"] = df.apply(calculate_advance_requis, axis=1)

    # 2. Distance domicile -> hôpital
    if "Ville" in df.columns:
        df["Ville"] = df["Ville"].fillna("").astype(str).str.strip()
        cities = [c for c in df["Ville"].unique() if c]
        postal_codes = {}
        if "CodePostal" in df.columns:
            # code postal le plus fréquent pour chaque commune
            postal_codes = (df[df["Ville"] != ""].groupby("Ville")["CodePostal"]
                            .agg(lambda s: s.mode().iloc[0] if not s.mode().empty else None).to_dict())
        df_villes = geocode_cities(cities, cache_file=cache_file, use_network=use_network,
                                   postal_codes=postal_codes)

        def calc_dist(row):
            if pd.isna(row["latitude"]):
                return 0.0
            return round(haversine((row["latitude"], row["longitude"]), REF_COORDS, unit=Unit.KILOMETERS), 2)

        df_villes["distance"] = df_villes.apply(calc_dist, axis=1) if len(df_villes) else []
        df = df.merge(df_villes[["Ville", "distance"]], on="Ville", how="left")
        df["distance"] = df["distance"].fillna(0.0)
    else:
        print("   -> Pas de colonne Ville : distance fixée à 0 (pas de calcul CO2).")
        df["distance"] = 0.0

    # 3. Identifiant de RDV
    if "id_rdv" not in df.columns:
        df = df.reset_index(drop=True)
        df.insert(0, "id_rdv", df.index + 1)

    if output_path:
        df.to_csv(output_path, index=False)
        print(f"✅ Fichier '{output_path}' généré (colonnes ajoutées : temps_avance_requis, distance, id_rdv).")
    return df
