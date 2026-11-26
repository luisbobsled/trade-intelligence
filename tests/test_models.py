import numpy as np
import pandas as pd
import pytest

from trade_intel import campaigns, forecasting, segmentation
from trade_intel.db import read_table


def test_metricas():
    y, p = np.array([100, 200]), np.array([110, 180])
    assert forecasting.mae(y, p) == 15
    assert forecasting.wape(y, p) == pytest.approx(10.0)
    assert forecasting.mape(y, p) == pytest.approx(10.0)


def test_serie_semanal_sem_buracos(vendas):
    s = forecasting.weekly_series(vendas)
    assert s.index.freqstr.startswith("W-MON")
    assert s.notna().all()
    assert s.sum() == pytest.approx(vendas["quantidade_kg"].sum())


def test_backtest_e_previsao(vendas):
    s = forecasting.weekly_series(vendas)
    bt = forecasting.backtest(s, horizon=8, folds=2)
    assert set(bt.metricas["modelo"]) == set(forecasting.MODELOS)
    assert bt.melhor_modelo == bt.metricas.iloc[0]["modelo"]
    fc = forecasting.forecast(s, 8, bt=bt)
    assert len(fc) == 8
    assert (fc["inferior"] <= fc["previsao"]).all() and (fc["previsao"] <= fc["superior"]).all()
    assert fc.index[0] > s.index[-1]


def test_lightgbm_nao_usa_futuro():
    idx = pd.date_range("2020-01-06", periods=170, freq="W-MON")
    s = pd.Series(np.r_[np.full(160, 100.0), np.full(10, 10_000.0)], index=idx)
    p = forecasting.lightgbm_recursive(s.iloc[:160], 5)
    assert p.max() < 1_000


def test_segmentacao(vendas):
    rfm, info = segmentation.segment(vendas)
    assert set(rfm["segmento"].astype(str)) <= set(segmentation.SEGMENTOS)
    assert rfm["cliente_id"].is_unique
    assert -1 <= info["silhueta"] <= 1
    inativos = rfm[rfm["segmento"] == "Inativos"]
    if len(inativos):
        assert inativos["recencia_dias"].median() > rfm["recencia_dias"].median()


def test_campanhas(vendas, db_url):
    av = campaigns.avaliar_campanhas(vendas, read_table("campanhas", db_url))
    assert len(av) == len(read_table("campanhas", db_url))
    validos = av["p_valor"].dropna()
    assert validos.between(0, 1).all()
    assert av["veredito"].notna().all()
