"""Bout en bout sur des RDV fictifs : préparation, optimisation, contraintes du planning."""
import pandas as pd
import pytest

from exemples import make_sample
from src.config import IMAG_TYPES
from src.infrastructure.geocoding import process_raw_data
from src.pipeline import optimize


def to_min(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("pipeline")
    raw = tmp / "brut.csv"
    make_sample().to_csv(raw, index=False)
    df = process_raw_data(str(raw), None, use_network=False, cache_file=str(tmp / "cache.csv"))
    return optimize(df, reference_date="2026-01-05", time_limit=5)


def test_solution_trouvee(result):
    assert result.status in ("optimal", "realisable")
    assert result.metrics["visites_evitees"] > 0
    assert len(result.planning) == len(make_sample())


def test_rdv_regroupes_le_meme_jour(result):
    opt = result.planning[result.planning["Optimise"]]
    assert not opt.empty
    assert (opt.groupby("IPP")["DateRDV_apres"].nunique() == 1).all()


def test_horaires_dans_la_journee(result):
    opt = result.planning[result.planning["Optimise"]]
    assert opt["HeureRDV_apres"].map(to_min).min() >= 8 * 60
    assert opt["Fin_apres"].map(to_min).max() <= 18 * 60


def test_aucun_chevauchement_patient_ni_uf(result):
    opt = result.planning[result.planning["Optimise"]].copy()
    opt["arrivee"] = opt["HeureRDV_apres"].map(to_min) - opt["adv_eff"]
    opt["fin"] = opt["Fin_apres"].map(to_min)
    for key in ("IPP", "UF_réalisatrice"):
        for _, grp in opt.groupby([key, "DateRDV_apres"]):
            grp = grp.sort_values("arrivee")
            assert (grp["arrivee"].iloc[1:].values >= grp["fin"].iloc[:-1].values).all()


def test_imagerie_avant_consultation(result):
    opt = result.planning[result.planning["Optimise"]]
    for _, grp in opt.groupby("IPP"):
        im = grp[grp["cat_acte"].isin(IMAG_TYPES)]
        co = grp[grp["cat_acte"] == "Consultation"]
        if len(im) and len(co):
            assert co["HeureRDV_apres"].map(to_min).min() >= im["Fin_apres"].map(to_min).max()


def test_cas_a_ne_pas_toucher(result):
    p = result.planning.set_index("IPP")
    # RDV espacés de 5 mois : pas de regroupement
    assert not p.loc[720000, "Optimise"].any()
    # Suivi hebdomadaire : exclu
    assert not p.loc[730000, "Optimise"].any()
    assert 730000 in [ipp for ipp, _ in result.excluded]


def test_co2_calcule(result):
    assert result.metrics["km_economises"] > 0
    assert result.metrics["co2_kg_economise"] > 0


def test_aucun_rdv_a_venir():
    df = make_sample()
    df["id_rdv"] = range(len(df))
    df["temps_avance_requis"] = 15
    df["distance"] = 10.0
    r = optimize(df, reference_date="2030-01-01")
    assert r.status == "rien_a_optimiser"
