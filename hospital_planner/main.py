"""Planificateur : regroupe les RDV d'un même patient pour limiter ses allers-retours.

Exemples :
    python hospital_planner/main.py
    python hospital_planner/main.py --entree data/data_brut.csv --depuis 2025-12-15
    python hospital_planner/main.py --entree exemples/rdv_exemple.csv --depuis 2026-01-05 --sans-geocodage
"""
import argparse
import os
import sys

# Permet « python hospital_planner/main.py » depuis n'importe quel dossier
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Affichage correct des accents et emojis dans la console Windows
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8")

from src.config import INPUT_FILE, OUTPUT_FILE, RAW_FILE, SOLVER_TIME_LIMIT  # noqa: E402
from src.pipeline import load_input, log_step, optimize  # noqa: E402


def default_input():
    return INPUT_FILE if os.path.exists(INPUT_FILE) else RAW_FILE


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Optimisation de l'agenda des patients (OR-Tools CP-SAT).")
    p.add_argument("--entree", default=None,
                   help="CSV des RDV, brut ou déjà complété (défaut : data/hospital_complete.csv, "
                        "sinon data/data_brut.csv)")
    p.add_argument("--sortie", default=OUTPUT_FILE, help="CSV du planning optimisé (défaut : %(default)s)")
    p.add_argument("--depuis", default=None,
                   help="Date à partir de laquelle les RDV sont optimisés, AAAA-MM-JJ (défaut : aujourd'hui)")
    p.add_argument("--limite-temps", type=int, default=SOLVER_TIME_LIMIT,
                   help="Temps maximal de résolution en secondes (défaut : %(default)s)")
    p.add_argument("--sans-geocodage", action="store_true",
                   help="Ne pas interroger ArcGIS (distances inconnues à 0, pas de calcul CO2 fiable)")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    entree = args.entree or default_input()
    if not os.path.exists(entree):
        log_step(f"Fichier introuvable : {entree}", "ERROR")
        return 1

    print("\n" + "=" * 60)
    print("   🏥 HOSPITAL PLANNER - Optimisation de l'agenda patients")
    print("=" * 60 + "\n")

    complete_path = INPUT_FILE if os.path.abspath(entree) == os.path.abspath(RAW_FILE) else None
    try:
        df = load_input(entree, complete_path=complete_path, use_network=not args.sans_geocodage)
        result = optimize(df, reference_date=args.depuis, time_limit=args.limite_temps)
    except ValueError as e:
        log_step(str(e), "ERROR")
        return 1

    os.makedirs(os.path.dirname(os.path.abspath(args.sortie)), exist_ok=True)
    result.planning.to_csv(args.sortie, index=False)
    log_step(f"Planning enregistré : {args.sortie} ({len(result.planning)} RDV)", "SUCCESS")
    return 0 if result.status != "echec" else 2


if __name__ == "__main__":
    sys.exit(main())
