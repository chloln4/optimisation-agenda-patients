"""Paramètres métier et chemins du planificateur.

Les valeurs reprennent celles de l'algorithme final (test-opti/test copy.py, décembre 2025).
"""
import os

# ==================== CHEMINS ====================
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")

RAW_FILE = os.path.join(DATA_DIR, "data_brut.csv")              # export brut de l'hôpital
INPUT_FILE = os.path.join(DATA_DIR, "hospital_complete.csv")    # brut + distance + temps d'avance
OUTPUT_FILE = os.path.join(DATA_DIR, "planning_optimise.csv")
FALLBACK_FILE = os.path.join(DATA_DIR, "planning_non_optimise.csv")
CACHE_VILLES_FILE = os.path.join(DATA_DIR, "cache_villes.csv")  # coordonnées déjà géocodées

# ==================== DURÉES ET TEMPS D'AVANCE (minutes) ====================
DUR_RULE = {
    "IRM": 30,
    "IRM_crane_moelle": 60,
    "TDM": 20,
    "Radio": 15,
    "Echo": 20,
    "Echo_Doppler": 30,
    "Consultation": 20,
    "Seance": 60,
    "Imagerie": 30,
    "BlocOp": 120,
    "Autre": 20,
}

ADV_RULE = {
    "IRM": 30,
    "IRM_crane_moelle": 30,
    "TDM": 15,
    "Radio": 15,
    "Echo": 15,
    "Echo_Doppler": 15,
    "Consultation": 15,
    "Seance": 0,
    "Imagerie": 15,
    "BlocOp": 30,
    "Autre": 0,
}

IMAG_TYPES = {"IRM", "IRM_crane_moelle", "TDM", "Radio", "Echo", "Echo_Doppler", "Imagerie"}

# ==================== JOURNÉE ====================
DAY_START = 8 * 60        # 08h00
DAY_END = 18 * 60         # 18h00
MORNING_LIMIT = 12 * 60   # 12h00 : imagerie le matin, consultation l'après-midi en HDJ

# ==================== SÉLECTION DES PATIENTS ====================
MIN_RDV_PATIENT = 2
MAX_RDV_PATIENT = 8
MIN_JOURS_PATIENT = 2
MAX_PATIENTS = 200             # patients au plus fort potentiel (nb RDV x nb jours)
MAX_ECART_REGROUPEMENT_JOURS = 90  # RDV d'un patient étalés sur plus de 90 jours : pas de regroupement
CONTROL_GAP_DAYS = 90          # même acte espacé d'au moins 90 jours = contrôle programmé
RECURRENCE_GAP_DAYS = 6        # même libellé répété à 6 jours ou plus = suivi, patient exclu
SEANCE_AVANT_IMAGERIE_JOURS = 180

# ==================== SOLVEUR ====================
SOLVER_TIME_LIMIT = 60         # secondes
SOLVER_WORKERS = 4
MAX_DECALAGE_JOURS = 90        # au-delà, pénalité très forte
PENALITE_DEPASSEMENT = 100000

# Poids de l'objectif
W_SPAN_MINUTES = 5       # compacité de la journée du patient
W_SPAN_DAYS = 50000      # étalement sur plusieurs jours
W_GAP = 50               # attente entre deux RDV (par minute)
W_DEV_NORMAL = 100       # par jour de décalage d'un RDV normal
W_DEV_CONTROL = 1000     # par jour de décalage d'un RDV de contrôle

# ==================== GÉOGRAPHIE ====================
# Point de référence : l'hôpital
REF_COORDS = (48.44776, -4.2351754)

# Villes mal reconnues par le géocodeur (repris de R/data_process.R)
MANUAL_COORDS = {
    "PLOUBERT": (48.6167, -3.4667),
    "LANNEUFRET": (48.498, -4.2),
    "LHOPITAL CAMFROUT": (48.328, -4.239),
    "LANDERNEAU CEDEX": (48.452, -4.252),
    "LANDIVISIAU CEDEX": (48.5167, -4.0667),
    "LAMPAUL GUIMILLIAU": (48.493, -4.039),
    "PLOUGASTE-DAOULAS": (48.3667, -4.3667),
    "POUGUERNEAU": (48.6, -4.5),
    "B-2920 KAMTHOUT BELGIQUE": (51.38298, 4.47518),
    "LANARVILLY": (48.551, -4.388),
    "PLOUMANACH": (48.8311, -3.4869),
}

# ==================== CO2 (ADEME, Base Carbone) ====================
CO2_AMBULANCE_G_KM = 250
CO2_VOITURE_G_KM = 120
PROPORTION_AMBULANCE = 0.5
PASSAGERS_MOYENS = 2
CO2_KG_PAR_ARBRE_AN = 25
