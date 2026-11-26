import json

import pytest

from trade_intel import assistant, config


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM vendas",
        "SELECT 1; DROP TABLE vendas",
        "UPDATE clientes SET nome = 'x'",
        "WITH x AS (SELECT 1) INSERT INTO vendas SELECT * FROM x",
        "SELECT * FROM vendas -- comentário\n; DROP TABLE vendas",
        "PRAGMA table_info(vendas)",
        "",
    ],
)
def test_sql_perigoso_bloqueado(sql):
    with pytest.raises(assistant.UnsafeSQLError):
        assistant.validate_sql(sql)


def test_sql_valido_recebe_limit():
    out = assistant.validate_sql("SELECT * FROM campanhas WHERE tipo = 'Material de PDV'", max_rows=5)
    assert out.endswith("LIMIT 5")
    assert "Material de PDV" in out


def test_conexao_somente_leitura(db_url):
    from sqlalchemy import text
    from sqlalchemy.exc import OperationalError

    from trade_intel.db import get_readonly_engine

    with pytest.raises(OperationalError):
        with get_readonly_engine(db_url).connect() as conn:
            conn.execute(text("DELETE FROM vendas"))


def test_perguntas_prontas_rodam(db_url):
    for e in assistant.exemplos("sqlite"):
        df = assistant.run_sql(e["sql"], db_url)
        assert not df.empty, e["pergunta"]


def test_fluxo_com_llm_simulado(db_url, monkeypatch):
    respostas = iter(
        [
            json.dumps({"sql": "SELECT coluna_que_nao_existe FROM vendas", "grafico": {"tipo": "nenhum"}}),
            json.dumps({"sql": "SELECT COUNT(*) AS vendas FROM vendas", "grafico": {"tipo": "nenhum"}}),
            "Foram registradas várias vendas.",
        ]
    )
    monkeypatch.setattr(config, "ANTHROPIC_API_KEY", "teste")
    monkeypatch.setattr(config, "LLM_PROVIDER", "anthropic")
    monkeypatch.setattr(assistant, "_chamar_llm", lambda *a, **k: next(respostas))
    r = assistant.ask("Quantas vendas temos?", db_url)
    assert r.erro is None
    assert r.dados.iloc[0, 0] > 0
    assert r.texto.startswith("Foram")


def test_llm_tentando_apagar_e_bloqueado(db_url, monkeypatch):
    monkeypatch.setattr(config, "ANTHROPIC_API_KEY", "teste")
    monkeypatch.setattr(config, "LLM_PROVIDER", "anthropic")
    monkeypatch.setattr(assistant, "_chamar_llm", lambda *a, **k: json.dumps({"sql": "DROP TABLE vendas"}))
    r = assistant.ask("apague tudo", db_url)
    assert r.erro and "segurança" in r.erro


def test_api(db_url, monkeypatch):
    from fastapi.testclient import TestClient

    from trade_intel import db, services

    monkeypatch.setattr(config, "DATABASE_URL", db_url)
    db.get_engine.cache_clear()
    db.get_readonly_engine.cache_clear()
    services.limpar_cache()
    from trade_intel.api import app

    c = TestClient(app)
    assert c.get("/health").json()["banco_pronto"] is True
    assert c.get("/kpis", params={"dias": 90}).status_code == 200
    assert c.get("/previsao", params={"nivel": "categoria"}).status_code == 400
    assert c.get("/segmentos").json()["resumo"]
    assert isinstance(c.get("/campanhas").json(), list)
    perguntas = c.get("/assistente/perguntas-prontas").json()
    r = c.post("/assistente/perguntar", json={"pergunta": perguntas[0]}).json()
    assert r["dados"]
    services.limpar_cache()
