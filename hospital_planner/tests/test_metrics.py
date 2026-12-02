import pandas as pd
from src.analysis.co2 import add_co2_and_savings


def test_co2_calculation_basics(capsys):
    # capsys permet de vérifier ce qui est "print" dans la console

    df = pd.DataFrame({
        "IPP": ["P1", "P1"],
        "DateRDV": pd.to_datetime(["2023-01-01", "2023-01-02"]),  # 2 jours avant
        "DateRDV_apres": ["2023-01-01", "2023-01-01"],  # 1 jour après (Optimisé !)
        "distance": [10.0, 10.0],  # 10km aller simple
        "Optimise": [True, True]
    })

    # On exécute la fonction
    df_result = add_co2_and_savings(df)

    # Vérification colonnes ajoutées
    assert "co2_kg_trajet" in df_result.columns

    # Vérification logique d'économie
    # Le patient P1 économise 1 jour de venue (2 avant - 1 après)
    # Distance économisée devrait être 20km (10km * 2 A/R * 1 jour)

    captured = capsys.readouterr()
    assert "Distance économisée : 20.0 km" in captured.out