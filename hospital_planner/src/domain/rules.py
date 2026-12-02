"""Règles métier : catégorie d'acte, durées et temps d'avance."""
from src.config import ADV_RULE, DUR_RULE


def _text(row, key):
    value = row.get(key, "")
    return "" if value is None or str(value).lower() == "nan" else str(value).lower()


def classify_act(row) -> str:
    """Catégorie de l'acte à partir de son libellé et de son type."""
    lib = _text(row, "Libellé_long_acte")
    typ = _text(row, "Type_acte")

    if any(w in lib for w in ["séance", "seance", "chimiothérapie", "radiothérapie"]):
        return "Seance"
    if "consultation" in lib or "consultation" in typ:
        return "Consultation"
    if any(w in lib for w in ["bloc", "chirurgie", "intervention"]):
        return "BlocOp"
    if "irm" in lib:
        if ("crâne" in lib or "crane" in lib) and "moelle" in lib:
            return "IRM_crane_moelle"
        return "IRM"
    if any(w in lib for w in ["tdm", "scanner", "scan "]):
        return "TDM"
    if "doppler" in lib:
        return "Echo_Doppler"
    if any(w in lib for w in ["echo", "échographie", "echographie"]):
        return "Echo"
    if any(w in lib for w in ["radio", "radiographie"]):
        return "Radio"
    if "imagerie" in typ:
        return "Imagerie"
    return "Autre"


def effective_duration(cat: str, base: int) -> int:
    """Durée retenue : celle de la catégorie, sinon celle du fichier (10 min minimum)."""
    return DUR_RULE.get(cat, max(int(base), 10))


def effective_advance(cat: str, base: int) -> int:
    """Temps d'avance retenu : le plus grand entre la règle de la catégorie et le fichier."""
    return max(ADV_RULE.get(cat, 0), int(base))


def calculate_advance_requis(row) -> int:
    """Temps d'arrivée avant le RDV demandé au patient (colonne temps_avance_requis).

    IRM crâne + moelle : 60 min ; autre IRM : 30 min ; tout le reste : 15 min.
    """
    secteur = _text(row, "Libellé_du_secteur")
    lib = _text(row, "Libellé_long_acte")
    if "irm" in secteur or "irm" in lib:
        if ("crâne" in lib or "crane" in lib) and "moelle" in lib:
            return 60
        return 30
    return 15


def hhmm(minutes: int) -> str:
    return f"{int(minutes) // 60:02d}:{int(minutes) % 60:02d}"
