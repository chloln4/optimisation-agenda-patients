# tests/test_rules.py
import pytest
from src.domain.rules import classify_act, effective_duration, calculate_advance_requis
from src.config import DUR_RULE


def test_classify_act_irm():
    row = {"Libellé_long_acte": "IRM du genou", "Type_acte": "Radio"}
    assert classify_act(row) == "IRM"


def test_classify_act_scanner():
    row = {"Libellé_long_acte": "Scanner thoracique", "Type_acte": "Imagerie"}
    assert classify_act(row) == "TDM"


def test_classify_act_seance():
    row = {"Libellé_long_acte": "Séance de chimiothérapie", "Type_acte": "Soins"}
    assert classify_act(row) == "Seance"


def test_effective_duration():
    assert effective_duration("IRM", 10) == DUR_RULE["IRM"]
    assert effective_duration("Inconnu", 45) == 45


# --- NOUVEAUX TESTS POUR LE CALCUL D'AVANCE ---

def test_advance_irm_standard():
    # Cas IRM classique -> 30 min
    row = {
        "Libellé_du_secteur": "Secteur IRM 1",
        "Libellé_long_acte": "IRM du genou",
        "Type_acte": "Img"
    }
    assert calculate_advance_requis(row) == 30


def test_advance_irm_crane_moelle():
    # Cas IRM Crâne + Moelle -> 60 min
    row = {
        "Libellé_du_secteur": "Secteur IRM",
        "Libellé_long_acte": "Exploration IRM crâne et moelle épinière",
        "Type_acte": "Img"
    }
    assert calculate_advance_requis(row) == 60


def test_advance_autre():
    # Cas Scanner ou Consult -> 15 min par défaut
    row_tdm = {
        "Libellé_du_secteur": "Scanner",
        "Libellé_long_acte": "TDM Thorax",
        "Type_acte": "Img"
    }
    assert calculate_advance_requis(row_tdm) == 15

    row_consult = {
        "Libellé_du_secteur": "Consultation",
        "Libellé_long_acte": "CS Anesthesie",
        "Type_acte": "Medecin"
    }
    assert calculate_advance_requis(row_consult) == 15