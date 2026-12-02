"""Modèle CP-SAT : regroupe sur une même journée les RDV de chaque patient retenu.

Reprend le modèle de l'algorithme final (test-opti/test copy.py) :
- tous les RDV d'un patient le même jour, sans chevauchement (temps d'avance compris) ;
- imagerie avant consultation et avant séance (en HDJ : imagerie le matin, consultation l'après-midi) ;
- une UF réalisatrice ne traite qu'un RDV à la fois ;
- objectif : peu de décalage (surtout pour les contrôles), journées compactes, peu d'attente.
"""
from typing import Dict, List

import pandas as pd
from ortools.sat.python import cp_model

from src.config import (
    DAY_END, DAY_START, IMAG_TYPES, MAX_DECALAGE_JOURS, MORNING_LIMIT, PENALITE_DEPASSEMENT,
    W_DEV_CONTROL, W_DEV_NORMAL, W_GAP, W_SPAN_DAYS, W_SPAN_MINUTES,
)

MINUTES_PER_DAY = 1440


def build_model(df_to_optimize: pd.DataFrame, date_limite: pd.Timestamp):
    """Construit le modèle. Renvoie (modèle, contexte nécessaire à l'extraction)."""
    model = cp_model.CpModel()

    indices = list(df_to_optimize.index)
    n = len(indices)
    base_day = df_to_optimize["DateRDV"].min().normalize()
    max_date = df_to_optimize["DateRDV"].max().normalize()

    orig_days = [(d.normalize() - base_day).days for d in df_to_optimize["DateRDV"]]
    min_day = max(0, (pd.Timestamp(date_limite).normalize() - base_day).days)
    max_day = (max_date - base_day).days
    max_dev = max(max_day - min_day, max(orig_days) - min_day, 0)

    durations = [int(x) for x in df_to_optimize["dur_eff"]]
    advances = [int(x) for x in df_to_optimize["adv_eff"]]
    cats = list(df_to_optimize["cat_acte"])
    controls = [bool(x) for x in df_to_optimize["is_control_fixed"]]

    groups: Dict[str, List[int]] = {}
    for pos, ipp in enumerate(df_to_optimize["IPP"]):
        groups.setdefault(ipp, []).append(pos)

    # Le jour de regroupement d'un patient est cherché entre son premier et son dernier RDV :
    # en sortir ne ferait qu'augmenter les décalages, et l'espace de recherche est bien plus petit.
    patient_range = {}
    for ipp, pos_list in groups.items():
        days = [orig_days[p] for p in pos_list]
        lo = max(min_day, min(days))
        patient_range[ipp] = (lo, max(lo, max(days)))
    ipps = list(df_to_optimize["IPP"])

    obj = []

    # ---------- Variables : jour, arrivée, début, fin ----------
    day_vars, start_vars, end_vars = [], [], []
    abs_start, abs_end, intervals = [], [], []
    horizon = (max_day + 1) * MINUTES_PER_DAY

    for pos in range(n):
        lo, hi = patient_range[ipps[pos]]
        d = model.NewIntVar(lo, hi, f"d{pos}")
        day_vars.append(d)

        # Décalage par rapport à la date d'origine
        dev = model.NewIntVar(0, max_dev, f"dev{pos}")
        model.Add(dev >= d - orig_days[pos])
        model.Add(dev >= orig_days[pos] - d)
        excess = model.NewIntVar(0, max_dev, f"excess{pos}")
        model.Add(excess >= dev - MAX_DECALAGE_JOURS)
        obj.append(PENALITE_DEPASSEMENT * excess)
        obj.append((W_DEV_CONTROL if controls[pos] else W_DEV_NORMAL) * dev)

        # Le patient arrive « temps d'avance » minutes avant le début de l'acte
        arr = model.NewIntVar(DAY_START - advances[pos], DAY_END - durations[pos] - advances[pos], f"arr{pos}")
        s = model.NewIntVar(DAY_START, DAY_END - durations[pos], f"s{pos}")
        e = model.NewIntVar(DAY_START, DAY_END, f"e{pos}")
        model.Add(s == arr + advances[pos])
        model.Add(e == s + durations[pos])
        start_vars.append(s)
        end_vars.append(e)

        a_arr = model.NewIntVar(-MINUTES_PER_DAY, horizon, f"aarr{pos}")
        a_s = model.NewIntVar(0, horizon, f"as{pos}")
        a_e = model.NewIntVar(0, horizon, f"ae{pos}")
        model.Add(a_arr == d * MINUTES_PER_DAY + arr)
        model.Add(a_s == d * MINUTES_PER_DAY + s)
        model.Add(a_e == d * MINUTES_PER_DAY + e)
        abs_start.append(a_s)
        abs_end.append(a_e)
        intervals.append(model.NewIntervalVar(a_arr, advances[pos] + durations[pos], a_e, f"iv{pos}"))

    # ---------- Contraintes par patient ----------
    day_range = DAY_END - DAY_START
    for ipp, pos_list in groups.items():
        p_cats = [cats[p] for p in pos_list]
        is_hdj = "Seance" in p_cats or len(set(p_cats)) >= 3

        if len(pos_list) > 1:
            model.AddNoOverlap([intervals[p] for p in pos_list])

            # Tous les RDV du patient le même jour
            for a, b in zip(pos_list, pos_list[1:]):
                model.Add(day_vars[a] == day_vars[b])

            # Attente entre deux RDV (pénalité douce)
            for i, pi in enumerate(pos_list):
                for pj in pos_list[i + 1:]:
                    before = model.NewBoolVar(f"order_{pi}_{pj}")
                    model.Add(start_vars[pi] < start_vars[pj]).OnlyEnforceIf(before)
                    model.Add(start_vars[pi] >= start_vars[pj]).OnlyEnforceIf(before.Not())
                    gap = model.NewIntVar(0, day_range, f"gap_{pi}_{pj}")
                    model.Add(gap == start_vars[pj] - end_vars[pi]).OnlyEnforceIf(before)
                    model.Add(gap == start_vars[pi] - end_vars[pj]).OnlyEnforceIf(before.Not())
                    obj.append(W_GAP * gap)

            # Étalement en jours et en minutes
            first_day = model.NewIntVar(min_day, max_day, f"fd_{pos_list[0]}")
            last_day = model.NewIntVar(min_day, max_day, f"ld_{pos_list[0]}")
            model.AddMinEquality(first_day, [day_vars[p] for p in pos_list])
            model.AddMaxEquality(last_day, [day_vars[p] for p in pos_list])
            obj.append(W_SPAN_DAYS * (last_day - first_day))

            first_min = model.NewIntVar(0, horizon, f"fm_{pos_list[0]}")
            last_min = model.NewIntVar(0, horizon, f"lm_{pos_list[0]}")
            model.AddMinEquality(first_min, [abs_start[p] for p in pos_list])
            model.AddMaxEquality(last_min, [abs_end[p] for p in pos_list])
            obj.append(W_SPAN_MINUTES * (last_min - first_min))

        # Ordre médical
        im_pos = [p for p in pos_list if cats[p] in IMAG_TYPES]
        co_pos = [p for p in pos_list if cats[p] == "Consultation"]
        se_pos = [p for p in pos_list if cats[p] == "Seance"]
        for pi in im_pos:
            for pc in co_pos:
                if is_hdj:
                    model.Add(end_vars[pi] <= MORNING_LIMIT)
                    model.Add(start_vars[pc] >= MORNING_LIMIT)
                else:
                    model.Add(abs_start[pc] >= abs_end[pi])
            for ps in se_pos:
                model.Add(abs_start[ps] >= abs_end[pi])

    # ---------- Capacité : une UF réalisatrice traite un RDV à la fois ----------
    groups_by_uf: Dict[str, List[int]] = {}
    for pos, uf in enumerate(df_to_optimize["UF_réalisatrice"]):
        uf = str(uf).strip()
        if uf and uf.lower() not in ("nan", "none"):
            groups_by_uf.setdefault(uf, []).append(pos)
    nb_uf = 0
    for pos_list in groups_by_uf.values():
        if len(pos_list) >= 2:
            model.AddNoOverlap([intervals[p] for p in pos_list])
            nb_uf += 1

    model.Minimize(sum(obj))

    ctx = {
        "indices": indices,
        "base_day": base_day,
        "orig_days": orig_days,
        "durations": durations,
        "day_vars": day_vars,
        "start_vars": start_vars,
        "nb_patients": len(groups),
        "nb_uf": nb_uf,
    }
    return model, ctx
