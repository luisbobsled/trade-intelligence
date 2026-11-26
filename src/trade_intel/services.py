from functools import lru_cache

import pandas as pd

from . import campaigns, db, forecasting, segmentation


@lru_cache(maxsize=1)
def vendas():
    return db.load_sales()


@lru_cache(maxsize=1)
def tabela_campanhas():
    return db.read_table("campanhas")


def limpar_cache():
    for fn in (vendas, tabela_campanhas, segmentos, avaliacao_campanhas, previsao):
        fn.cache_clear()


def kpis(df, dias=365):
    fim = df["data"].max()
    ini = fim - pd.Timedelta(days=dias)
    ini_ant = ini - pd.Timedelta(days=dias)
    atual = df[df["data"] > ini]
    anterior = df[(df["data"] > ini_ant) & (df["data"] <= ini)]

    def calc(d):
        pedidos = d.groupby(["cliente_id", "data"]).ngroups
        return {
            "faturamento": float(d["valor_total"].sum()),
            "volume_kg": float(d["quantidade_kg"].sum()),
            "clientes_ativos": int(d["cliente_id"].nunique()),
            "pedidos": int(pedidos),
            "ticket_medio": float(d["valor_total"].sum() / pedidos) if pedidos else 0.0,
        }

    a, b = calc(atual), calc(anterior)
    variacao = {k: ((a[k] - b[k]) / b[k] * 100 if b[k] else None) for k in a}
    return {
        "periodo": {
            "inicio": (ini + pd.Timedelta(days=1)).date().isoformat(),
            "fim": fim.date().isoformat(),
            "dias": dias,
        },
        "atual": a,
        "anterior": b,
        "variacao_pct": variacao,
    }


@lru_cache(maxsize=1)
def segmentos():
    return segmentation.segment(vendas())


@lru_cache(maxsize=1)
def avaliacao_campanhas():
    return campaigns.avaliar_campanhas(vendas(), tabela_campanhas())


@lru_cache(maxsize=64)
def previsao(metrica="quantidade_kg", nivel=None, valor=None, horizonte=12):
    serie = forecasting.weekly_series(vendas(), metrica, nivel, valor)
    bt = forecasting.backtest(serie, horizonte)
    fc = forecasting.forecast(serie, horizonte, bt=bt)
    return serie, bt, fc
