import json
from typing import Literal

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from . import __version__, assistant, db, forecasting, services

app = FastAPI(
    title="Trade Intelligence API",
    version=__version__,
    description="Inteligência comercial para trade marketing: KPIs, previsão de demanda, "
    "segmentação de clientes, avaliação de campanhas e assistente em linguagem natural.",
)


def _records(df: pd.DataFrame, casas: int = 2) -> list[dict]:
    df = df.copy()
    num = df.select_dtypes("number").columns
    df[num] = df[num].round(casas)
    return json.loads(df.to_json(orient="records", date_format="iso", force_ascii=False))


@app.get("/health", tags=["infra"])
def health() -> dict:
    return {
        "status": "ok",
        "banco_pronto": db.database_ready(),
        "llm_configurado": assistant.llm_disponivel(),
        "versao": __version__,
    }


@app.get("/kpis", tags=["vendas"])
def kpis(dias: int = Query(365, ge=7, le=730, description="Tamanho do período em dias")) -> dict:
    return services.kpis(services.vendas(), dias)


@app.get("/previsao", tags=["previsão"])
def previsao(
    metrica: Literal["quantidade_kg", "valor_total"] = "quantidade_kg",
    nivel: Literal["categoria", "regiao", "canal"] | None = None,
    valor: str | None = None,
    horizonte: int = Query(12, ge=4, le=26),
) -> dict:
    if (nivel is None) != (valor is None):
        raise HTTPException(400, "Informe 'nivel' e 'valor' juntos (ex.: nivel=categoria&valor=Aromas).")
    if nivel and valor not in set(services.vendas()[nivel].unique()):
        raise HTTPException(404, f"Valor '{valor}' não encontrado em {nivel}.")
    _, bt, fc = services.previsao(metrica, nivel, valor, horizonte)
    return {
        "modelo_escolhido": bt.melhor_modelo,
        "ganho_sobre_baseline_pct": round(forecasting.ganho_sobre_baseline(bt), 1),
        "backtest": _records(bt.metricas),
        "previsao": _records(fc.reset_index(), 1),
    }


@app.get("/segmentos", tags=["clientes"])
def segmentos() -> dict:
    rfm, info = services.segmentos()
    from .segmentation import resumo_segmentos

    return {"silhueta": round(info["silhueta"], 3), "resumo": _records(resumo_segmentos(rfm), 1)}


@app.get("/clientes/alertas", tags=["clientes"])
def alertas_churn(limite: int = Query(50, ge=1, le=500)) -> list[dict]:
    rfm, _ = services.segmentos()
    cols = ["cliente_id", "cliente", "canal", "regiao", "segmento", "recencia_dias", "valor", "acao_recomendada"]
    df = rfm[rfm["alerta_churn"]].sort_values("valor", ascending=False)[cols].head(limite)
    return _records(df.assign(segmento=df["segmento"].astype(str)))


@app.get("/campanhas", tags=["campanhas"])
def campanhas() -> list[dict]:
    return _records(services.avaliacao_campanhas())


class Pergunta(BaseModel):
    pergunta: str = Field(
        ..., min_length=3, max_length=500, examples=["Quais os 10 clientes que mais caíram nos últimos 90 dias?"]
    )


@app.get("/assistente/perguntas-prontas", tags=["assistente"])
def perguntas_prontas() -> list[str]:
    return [e["pergunta"] for e in assistant.exemplos()]


@app.post("/assistente/perguntar", tags=["assistente"])
def perguntar(p: Pergunta) -> dict:
    r = assistant.ask(p.pergunta)
    return {
        "pergunta": r.pergunta,
        "resposta": r.texto,
        "sql": r.sql,
        "erro": r.erro,
        "modo": r.modo,
        "grafico": r.grafico,
        "dados": _records(r.dados),
    }
