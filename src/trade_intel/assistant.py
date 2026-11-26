import json
import re
from dataclasses import dataclass, field

import pandas as pd
from sqlalchemy import text

from . import config
from .db import decimais_para_float, dialect_name, get_readonly_engine


class UnsafeSQLError(ValueError):
    pass


SCHEMA = """
Tabelas (empresa fictícia de ingredientes alimentícios, vendas B2B):

clientes(cliente_id INT PK, nome TEXT, canal TEXT, regiao TEXT, uf TEXT, cidade TEXT, data_cadastro DATE)
  - canal ∈ {'Indústria Alimentícia','Distribuidor/Atacado','Food Service','Panificação e Confeitaria'}
  - regiao ∈ {'Sudeste','Sul','Nordeste','Centro-Oeste','Norte'}

produtos(produto_id INT PK, nome TEXT, categoria TEXT, unidade TEXT, preco_tabela_kg REAL)
  - categoria ∈ {'Aromas','Corantes Naturais','Espessantes e Estabilizantes','Realçadores de Sabor',
                 'Mixes para Panificação','Temperos e Condimentos'}

campanhas(campanha_id INT PK, nome TEXT, tipo TEXT, regiao TEXT, categoria TEXT,
          data_inicio DATE, data_fim DATE, desconto_pct REAL, investimento REAL)
  - tipo ∈ {'Degustação','Desconto Progressivo','Material de PDV','Feira/Evento'}

vendas(venda_id INT PK, data DATE, cliente_id INT FK, produto_id INT FK, quantidade_kg REAL,
       preco_unitario REAL, desconto_pct REAL, campanha_id INT FK NULL, valor_total REAL)
  - valor_total é o faturamento em R$ da linha (já com desconto)
  - os dados vão até a data MAX(vendas.data); "último mês/trimestre" é relativo a essa data, não a hoje
""".strip()


def _helpers(dialect):
    if dialect == "postgresql":
        return {
            "mes": "to_char(v.data, 'YYYY-MM')",
            "ano": "EXTRACT(YEAR FROM v.data)::int",
            "max_menos_90": "(SELECT MAX(data) FROM vendas) - INTERVAL '90 days'",
            "max_menos_180": "(SELECT MAX(data) FROM vendas) - INTERVAL '180 days'",
            "max_menos_365": "(SELECT MAX(data) FROM vendas) - INTERVAL '365 days'",
            "dias_desde": "(SELECT MAX(data) FROM vendas) - MAX(v.data)",
            "inicio_12_meses": "date_trunc('month', (SELECT MAX(data) FROM vendas)) - INTERVAL '11 months'",
        }
    return {
        "mes": "strftime('%Y-%m', v.data)",
        "ano": "CAST(strftime('%Y', v.data) AS INTEGER)",
        "max_menos_90": "date((SELECT MAX(data) FROM vendas), '-90 day')",
        "max_menos_180": "date((SELECT MAX(data) FROM vendas), '-180 day')",
        "max_menos_365": "date((SELECT MAX(data) FROM vendas), '-365 day')",
        "dias_desde": "CAST(julianday((SELECT MAX(data) FROM vendas)) - julianday(MAX(v.data)) AS INTEGER)",
        "inicio_12_meses": "date((SELECT MAX(data) FROM vendas), 'start of month', '-11 months')",
    }


_EXEMPLOS = [
    (
        "Qual foi o faturamento por região nos últimos 12 meses?",
        """SELECT c.regiao, ROUND(SUM(v.valor_total), 2) AS faturamento
FROM vendas v JOIN clientes c ON c.cliente_id = v.cliente_id
WHERE v.data > {max_menos_365}
GROUP BY c.regiao ORDER BY faturamento DESC""",
        {"tipo": "barra", "x": "regiao", "y": "faturamento"},
    ),
    (
        "Quais os 10 clientes que mais caíram nos últimos 90 dias comparado aos 90 dias anteriores?",
        """WITH periodo AS (
  SELECT v.cliente_id,
         SUM(CASE WHEN v.data > {max_menos_90} THEN v.valor_total ELSE 0 END) AS ult_90,
         SUM(CASE WHEN v.data <= {max_menos_90} AND v.data > {max_menos_180} THEN v.valor_total ELSE 0 END) AS ant_90
  FROM vendas v GROUP BY v.cliente_id)
SELECT c.nome, c.canal, c.regiao, ROUND(p.ant_90, 2) AS ant_90, ROUND(p.ult_90, 2) AS ult_90,
       ROUND(p.ult_90 - p.ant_90, 2) AS variacao
FROM periodo p JOIN clientes c ON c.cliente_id = p.cliente_id
WHERE p.ant_90 > 0 ORDER BY variacao ASC LIMIT 10""",
        {"tipo": "barra", "x": "nome", "y": "variacao"},
    ),
    (
        "Como evoluiu o faturamento mês a mês no último ano?",
        """SELECT {mes} AS mes, ROUND(SUM(v.valor_total), 2) AS faturamento
FROM vendas v WHERE v.data >= {inicio_12_meses}
GROUP BY {mes} ORDER BY mes""",
        {"tipo": "linha", "x": "mes", "y": "faturamento"},
    ),
    (
        "Quais os produtos mais vendidos em kg na categoria Mixes para Panificação?",
        """SELECT p.nome AS produto, ROUND(SUM(v.quantidade_kg), 1) AS kg
FROM vendas v JOIN produtos p ON p.produto_id = v.produto_id
WHERE p.categoria = 'Mixes para Panificação'
GROUP BY p.nome ORDER BY kg DESC""",
        {"tipo": "barra", "x": "produto", "y": "kg"},
    ),
    (
        "Quanto cada canal representa do faturamento total?",
        """SELECT c.canal, ROUND(SUM(v.valor_total), 2) AS faturamento,
       ROUND(100.0 * SUM(v.valor_total) / (SELECT SUM(valor_total) FROM vendas), 1) AS participacao_pct
FROM vendas v JOIN clientes c ON c.cliente_id = v.cliente_id
GROUP BY c.canal ORDER BY faturamento DESC""",
        {"tipo": "barra", "x": "canal", "y": "participacao_pct"},
    ),
    (
        "Quais clientes ativos não compram há mais de 60 dias?",
        """SELECT c.nome, c.canal, c.regiao, MAX(v.data) AS ultima_compra, {dias_desde} AS dias_sem_comprar
FROM vendas v JOIN clientes c ON c.cliente_id = v.cliente_id
GROUP BY c.cliente_id, c.nome, c.canal, c.regiao
HAVING {dias_desde} BETWEEN 61 AND 365
ORDER BY dias_sem_comprar DESC""",
        {"tipo": "nenhum"},
    ),
]


def exemplos(dialect=None):
    h = _helpers(dialect or dialect_name())
    return [{"pergunta": q, "sql": sql.format(**h), "grafico": g} for q, sql, g in _EXEMPLOS]


_PROIBIDAS = re.compile(
    r"\b(insert|update|delete|drop|alter|create|replace|truncate|attach|detach|pragma|vacuum|grant|"
    r"revoke|copy|merge|call|exec|execute|lock|reindex|analyze|set|load_extension|pg_sleep|into)\b",
    re.IGNORECASE,
)


def validate_sql(sql, max_rows=None):
    max_rows = max_rows or config.MAX_ROWS
    s = re.sub(r"--[^\n]*", " ", sql)
    s = re.sub(r"/\*.*?\*/", " ", s, flags=re.DOTALL).strip().rstrip(";").strip()
    if not s:
        raise UnsafeSQLError("Consulta vazia.")
    if ";" in s:
        raise UnsafeSQLError("Apenas uma instrução SQL é permitida.")
    if not re.match(r"^(select|with)\b", s, re.IGNORECASE):
        raise UnsafeSQLError("Apenas consultas de leitura (SELECT) são permitidas.")
    sem_literais = re.sub(r"'(?:[^']|'')*'", "''", s)
    proibida = _PROIBIDAS.search(sem_literais)
    if proibida:
        raise UnsafeSQLError(f"Comando não permitido: {proibida.group(0).upper()}")
    return f"SELECT * FROM (\n{s}\n) AS resultado LIMIT {int(max_rows)}"


def run_sql(sql, url=None):
    seguro = validate_sql(sql)
    with get_readonly_engine(url).connect() as conn:
        return decimais_para_float(pd.read_sql(text(seguro), conn))


def llm_disponivel():
    if config.LLM_PROVIDER == "anthropic":
        return bool(config.ANTHROPIC_API_KEY)
    return bool(config.OPENAI_BASE_URL)


def _chamar_llm(system, user, max_tokens=1200):
    if config.LLM_PROVIDER == "anthropic":
        import anthropic

        client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
        msg = client.messages.create(
            model=config.LLM_MODEL, max_tokens=max_tokens, system=system, messages=[{"role": "user", "content": user}]
        )
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")

    import httpx

    headers = {"Authorization": f"Bearer {config.OPENAI_API_KEY}"} if config.OPENAI_API_KEY else {}
    r = httpx.post(
        f"{config.OPENAI_BASE_URL.rstrip('/')}/chat/completions",
        headers=headers,
        timeout=120,
        json={
            "model": config.LLM_MODEL,
            "max_tokens": max_tokens,
            "temperature": 0,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        },
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def _extrair_json(resposta):
    m = re.search(r"\{.*\}", resposta, re.DOTALL)
    if not m:
        raise ValueError("O modelo não devolveu JSON.")
    return json.loads(m.group(0))


def _prompt_sql(dialect):
    ex = "\n\n".join(
        f"Pergunta: {e['pergunta']}\n" + json.dumps({"sql": e["sql"], "grafico": e["grafico"]}, ensure_ascii=False)
        for e in exemplos(dialect)[:4]
    )
    nome_dialeto = "PostgreSQL" if dialect == "postgresql" else "SQLite"
    return f"""Você é um analista de dados de trade marketing. Converta a pergunta do usuário em UMA consulta SQL
de leitura para {nome_dialeto}.

{SCHEMA}

Regras:
- Use apenas SELECT/WITH. Nunca altere dados.
- Use aliases legíveis em português (ex.: faturamento, kg, cliente).
- Arredonde valores monetários com ROUND(...,2).
- Se a pergunta não puder ser respondida com essas tabelas, devolva "sql": null e explique em "erro".
- Responda SOMENTE com um JSON: {{"sql": "...", "grafico": {{"tipo": "barra|linha|nenhum", "x": "coluna", "y": "coluna"}}}}

Exemplos:

{ex}"""


_PROMPT_RESUMO = """Você é um analista de trade marketing explicando dados para um gerente comercial.
Responda em português do Brasil, de forma curta e direta (2 a 5 frases), citando os números principais
(formate R$ com separador de milhar). Se fizer sentido, termine com UMA sugestão de ação prática.
Não invente dados que não estão no resultado."""


@dataclass
class Resposta:
    pergunta: str
    sql: str | None = None
    dados: pd.DataFrame = field(default_factory=pd.DataFrame)
    texto: str = ""
    grafico: dict = field(default_factory=lambda: {"tipo": "nenhum"})
    erro: str | None = None
    modo: str = "llm"


def _resumo_local(df):
    if df.empty:
        return "A consulta não retornou resultados."
    return f"A consulta retornou {len(df)} linha(s). Veja a tabela e o gráfico abaixo."


def ask(pergunta, url=None):
    dialect = dialect_name(url)

    pronto = next((e for e in exemplos(dialect) if e["pergunta"].strip().lower() == pergunta.strip().lower()), None)
    if pronto and not llm_disponivel():
        df = run_sql(pronto["sql"], url)
        return Resposta(pergunta, pronto["sql"], df, _resumo_local(df), pronto["grafico"], modo="demonstração")
    if not llm_disponivel():
        return Resposta(
            pergunta,
            erro="Assistente sem LLM configurado. Defina ANTHROPIC_API_KEY (ou use Ollama) "
            "no arquivo .env, ou escolha uma das perguntas prontas.",
            modo="demonstração",
        )

    system = _prompt_sql(dialect)
    tentativa_user = f"Pergunta: {pergunta}"
    sql, grafico, df, ultimo_erro = None, {"tipo": "nenhum"}, pd.DataFrame(), None
    for _ in range(2):
        try:
            plano = _extrair_json(_chamar_llm(system, tentativa_user))
            if not plano.get("sql"):
                return Resposta(pergunta, erro=plano.get("erro") or "Não consegui responder com os dados disponíveis.")
            sql = plano["sql"]
            grafico = plano.get("grafico") or {"tipo": "nenhum"}
            df = run_sql(sql, url)
            ultimo_erro = None
            break
        except UnsafeSQLError as e:
            return Resposta(pergunta, sql=sql, erro=f"Consulta bloqueada por segurança: {e}")
        except Exception as e:
            ultimo_erro = str(e).splitlines()[0][:400]
            tentativa_user = (
                f"Pergunta: {pergunta}\n\nSua consulta anterior falhou.\nSQL: {sql}\n"
                f"Erro: {ultimo_erro}\nCorrija e responda só com o JSON."
            )
    if ultimo_erro:
        return Resposta(pergunta, sql=sql, erro=f"Não consegui montar uma consulta válida: {ultimo_erro}")

    amostra = df.head(30).to_csv(index=False)
    try:
        texto = _chamar_llm(
            _PROMPT_RESUMO, f"Pergunta: {pergunta}\n\nResultado ({len(df)} linhas, CSV):\n{amostra}", max_tokens=500
        ).strip()
    except Exception:
        texto = _resumo_local(df)
    return Resposta(pergunta, sql, df, texto, grafico)
