"""Enchaînement complet : fichier de RDV -> planning optimisé + indicateurs."""
import os
import time
from dataclasses import dataclass, field
from datetime import datetime

import pandas as pd
from ortools.sat.python import cp_model

from src.analysis.co2 import add_co2_and_savings
from src.analysis.metrics import print_metrics
from src.config import CACHE_VILLES_FILE, SOLVER_TIME_LIMIT
from src.domain.selection import select_candidates, split_valid_patients
from src.infrastructure.data_pipeline import mark_control_rdv, prepare_dataframe
from src.infrastructure.geocoding import process_raw_data
from src.infrastructure.io_utils import read_csv_smart
from src.solver.builder import build_model
from src.solver.runner import build_output_dataframe, build_unchanged_output, solve_model


def log_step(message, level="INFO"):
    prefix = {"INFO": "ℹ️ ", "SUCCESS": "✅ ", "WARNING": "⚠️ ", "ERROR": "❌ "}
    print(f"[{datetime.now():%H:%M:%S}] {prefix.get(level, '')}{message}", flush=True)


@dataclass
class Result:
    planning: pd.DataFrame
    status: str                      # "optimal", "realisable", "rien_a_optimiser", "echec"
    metrics: dict = field(default_factory=dict)
    excluded: list = field(default_factory=list)


def is_complete(df: pd.DataFrame) -> bool:
    """Le fichier contient-il déjà distance, temps d'avance et identifiant ?"""
    return {"distance", "temps_avance_requis", "id_rdv"} <= set(df.columns)


def load_input(path, complete_path=None, use_network=True, cache_file=CACHE_VILLES_FILE) -> pd.DataFrame:
    """Lit un fichier complet, ou prépare un fichier brut (géocodage des communes)."""
    df = read_csv_smart(path)
    if is_complete(df):
        log_step(f"Fichier complet : {len(df):,} RDV.", "SUCCESS")
        return df
    log_step("Fichier brut : calcul des temps d'avance et des distances...", "INFO")
    if not use_network:
        complete_path = None  # distances incomplètes : on ne garde pas ce fichier
    elif complete_path is None:
        complete_path = os.path.splitext(path)[0] + "_complet.csv"
    return process_raw_data(path, complete_path, use_network=use_network, cache_file=cache_file)


def optimize(df: pd.DataFrame, reference_date=None, time_limit=SOLVER_TIME_LIMIT) -> Result:
    """Optimise les RDV à partir de reference_date (aujourd'hui par défaut)."""
    start = time.time()
    today = pd.Timestamp(reference_date or pd.Timestamp.today()).normalize()

    df = prepare_dataframe(df)
    nb_before = len(df)
    df = df[df["DateRDV"] >= today].copy()
    log_step(f"RDV à partir du {today.date()} : {len(df)} (sur {nb_before}).", "INFO")
    if df.empty:
        log_step("Aucun RDV à venir à cette date : rien à optimiser.", "WARNING")
        return Result(build_unchanged_output(df), "rien_a_optimiser")

    df = mark_control_rdv(df)
    log_step(f"RDV de contrôle (à ne pas déplacer) : {int(df['is_control_fixed'].sum())}", "INFO")

    candidates = select_candidates(df)
    valid, excluded = split_valid_patients(df, candidates)
    log_step(f"Patients candidats : {len(candidates)}, retenus : {len(valid)}, exclus : {len(excluded)}", "INFO")

    if not valid:
        log_step("Aucun patient dont les RDV peuvent être regroupés.", "WARNING")
        planning = build_unchanged_output(df)
        return Result(planning, "rien_a_optimiser", print_metrics(planning), excluded)

    df_opt = df[df["IPP"].isin(valid)]
    df_no_opt = df[~df["IPP"].isin(valid)]
    model, ctx = build_model(df_opt, today)
    log_step(f"Modèle : {ctx['nb_patients']} patients, {len(df_opt)} RDV, {ctx['nb_uf']} UF. "
             f"Résolution (max {time_limit} s)...", "INFO")

    status, solver = solve_model(model, time_limit)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        log_step(f"Pas de solution ({solver.StatusName(status)}) : planning d'origine conservé.", "ERROR")
        planning = build_unchanged_output(df)
        return Result(planning, "echec", print_metrics(planning), excluded)

    status_txt = "optimal" if status == cp_model.OPTIMAL else "realisable"
    log_step(f"Solution {status_txt} en {time.time() - start:.1f} s.", "SUCCESS")
    planning = build_output_dataframe(df_opt, df_no_opt, solver, ctx)
    metrics = print_metrics(planning)
    planning = add_co2_and_savings(planning)
    metrics["km_economises"] = planning.attrs.get("km_economises", 0.0)
    metrics["co2_kg_economise"] = planning.attrs.get("co2_kg_economise", 0.0)
    return Result(planning, status_txt, metrics, excluded)
