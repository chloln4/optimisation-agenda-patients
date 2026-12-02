# tests/test_geocoding.py
import pandas as pd
import numpy as np
from unittest.mock import MagicMock, patch
from src.infrastructure.geocoding import process_raw_data


# On patch ArcGIS car c'est le nouveau géocodeur utilisé
@patch('src.infrastructure.geocoding.ArcGIS')
def test_process_raw_data_mocked(mock_arcgis, tmp_path):
    # 1. Préparation du Mock
    mock_geolocator = MagicMock()
    mock_arcgis.return_value = mock_geolocator

    # Simulation réponse ArcGIS
    mock_location = MagicMock()
    mock_location.latitude = 48.8566
    mock_location.longitude = 2.3522
    mock_geolocator.geocode.return_value = mock_location

    # 2. Création CSV Brut (avec colonnes nécessaires pour les règles métier)
    df_raw = pd.DataFrame({
        "Ville": ["Paris", ""],
        "DateRDV": ["01/01/2023", "01/01/2023"],
        "HeureRDV": ["08:00", "09:00"],
        # Colonnes requises pour calculate_advance_requis :
        "Libellé_du_secteur": ["IRM", "Consultation"],
        "Libellé_long_acte": ["IRM Genou", "CS Suivi"],
        "Type_acte": ["Img", "Med"]
    })

    input_file = tmp_path / "raw.csv"
    output_file = tmp_path / "complete.csv"
    df_raw.to_csv(input_file, index=False)

    # 3. Exécution
    process_raw_data(str(input_file), str(output_file), cache_file=str(tmp_path / "cache.csv"))

    # 4. Vérifications
    assert output_file.exists()
    df_result = pd.read_csv(output_file)

    # A. Vérification Géocodage
    paris_row = df_result[df_result["Ville"] == "Paris"].iloc[0]
    assert "distance" in df_result.columns
    assert paris_row["distance"] > 0

    # B. Vérification Nouvelle Règle (Temps Avance)
    # Paris -> IRM Genou -> Doit être 30
    assert "temps_avance_requis" in df_result.columns
    assert paris_row["temps_avance_requis"] == 30

def test_requete_avec_code_postal():
    from src.infrastructure.geocoding import build_query
    # Le code postal distingue les homonymes (Saint-Sauveur du Finistère)
    assert build_query("SAINT SAUVEUR", 29400) == "SAINT SAUVEUR 29400, France"
    assert build_query("BOURG", 1000.0) == "BOURG 01000, France"
    # Pays étranger (code 99xxx) : pas de « France »
    assert build_query("Allemagne", "99DEU") == "Allemagne"
    assert build_query("BREST", None) == "BREST, France"
