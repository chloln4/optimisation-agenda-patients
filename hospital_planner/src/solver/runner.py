import pandas as pd
from ortools.sat.python import cp_model

from src.config import SOLVER_TIME_LIMIT, SOLVER_WORKERS
from src.domain.rules import hhmm


def solve_model(model, time_limit=SOLVER_TIME_LIMIT):
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit
    solver.parameters.num_search_workers = SOLVER_WORKERS
    status = solver.Solve(model)
    return status, solver


def _unchanged(df: pd.DataFrame) -> pd.DataFrame:
    """RDV conservés à l'identique."""
    df = df.copy()
    df["DateRDV_avant"] = df["DateRDV"].dt.strftime("%Y-%m-%d")
    df["HeureRDV_avant"] = [hhmm(h * 60) for h in df["HeureRDV"]]
    df["DateRDV_apres"] = df["DateRDV_avant"]
    df["HeureRDV_apres"] = df["HeureRDV_avant"]
    df["Fin_apres"] = [hhmm(h * 60 + d) for h, d in zip(df["HeureRDV"], df["dur_eff"])]
    df["Optimise"] = False
    df["Jour_decale"] = False
    df["Nb_jours_decalage"] = 0
    return df


OUTPUT_FIRST_COLUMNS = [
    "id_rdv", "IPP", "DateRDV_avant", "HeureRDV_avant", "DateRDV_apres", "HeureRDV_apres", "Fin_apres",
    "Optimise", "Jour_decale", "Nb_jours_decalage", "cat_acte", "dur_eff", "adv_eff", "Type_acte",
    "Code_acte", "Libellé_long_acte", "is_control_fixed",
]


def order_output(df: pd.DataFrame) -> pd.DataFrame:
    first = [c for c in OUTPUT_FIRST_COLUMNS if c in df.columns]
    df = df[first + [c for c in df.columns if c not in first]]
    return df.sort_values(["DateRDV_apres", "HeureRDV_apres", "IPP"]).reset_index(drop=True)


def build_unchanged_output(df: pd.DataFrame) -> pd.DataFrame:
    """Planning d'origine au format de sortie (quand rien n'est optimisé)."""
    return order_output(_unchanged(df))


def build_output_dataframe(df_opt, df_no_opt, solver, ctx):
    """Planning final : RDV optimisés (nouvelle date/heure) + RDV conservés."""
    n = len(ctx["indices"])
    new_days = [solver.Value(ctx["day_vars"][i]) for i in range(n)]
    new_starts = [solver.Value(ctx["start_vars"][i]) for i in range(n)]

    out = _unchanged(df_opt)
    out["DateRDV_apres"] = [(ctx["base_day"] + pd.Timedelta(days=d)).strftime("%Y-%m-%d") for d in new_days]
    out["HeureRDV_apres"] = [hhmm(t) for t in new_starts]
    out["Fin_apres"] = [hhmm(t + d) for t, d in zip(new_starts, ctx["durations"])]
    out["Optimise"] = True
    out["Nb_jours_decalage"] = [nd - od for nd, od in zip(new_days, ctx["orig_days"])]
    out["Jour_decale"] = out["Nb_jours_decalage"] != 0

    return order_output(pd.concat([out, _unchanged(df_no_opt)], ignore_index=True))
