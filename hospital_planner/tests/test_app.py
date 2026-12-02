"""Interface web : dépôt d'un CSV fictif et téléchargement du planning."""
import io
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app import app  # noqa: E402
from exemples import make_sample  # noqa: E402


def test_optimisation_depuis_le_navigateur():
    client = app.test_client()
    assert client.get("/").status_code == 200

    csv = make_sample().to_csv(index=False).encode("utf-8")
    resp = client.post("/optimiser", data={
        "fichier": (io.BytesIO(csv), "rdv.csv"),
        "depuis": "2026-01-05",
        "limite": "5",
    }, content_type="multipart/form-data")
    page = resp.get_data(as_text=True)
    assert resp.status_code == 200, page
    assert "Jours de venue évités" in page

    lien = page.split('href="/resultat/')[1].split('"')[0]
    fichier = client.get(f"/resultat/{lien}")
    assert fichier.status_code == 200
    planning = pd.read_csv(io.BytesIO(fichier.data))
    assert {"DateRDV_avant", "DateRDV_apres", "HeureRDV_apres", "Optimise"} <= set(planning.columns)


def test_fichier_refuse():
    client = app.test_client()
    resp = client.post("/optimiser", data={"fichier": (io.BytesIO(b"x"), "rdv.txt")},
                       content_type="multipart/form-data")
    assert resp.status_code == 400
