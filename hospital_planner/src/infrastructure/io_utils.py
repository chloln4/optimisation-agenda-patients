import os

import pandas as pd


def remove_output_if_exists(path):
    if os.path.exists(path):
        os.remove(path)
        print(f"Ancien fichier {path} supprimé.")


def read_csv_smart(path):
    """Lit un CSV avec détection auto du séparateur (virgule ou point-virgule)."""
    try:
        df = pd.read_csv(path, sep=None, engine="python", encoding="utf-8-sig")
    except Exception:
        df = pd.read_csv(path, sep=",", encoding="utf-8-sig")
    # Nettoyage des en-têtes (BOM, espaces insécables)
    df.columns = [str(c).strip().replace("﻿", "").replace("​", "") for c in df.columns]
    return df
