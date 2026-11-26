from decimal import Decimal
from functools import lru_cache

import pandas as pd
from sqlalchemy import create_engine, event, text

from . import config

TABLES = ("clientes", "produtos", "campanhas", "vendas")


@lru_cache(maxsize=4)
def get_engine(url=None):
    url = url or config.DATABASE_URL
    if url.startswith("sqlite"):
        config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    return create_engine(url, future=True)


@lru_cache(maxsize=4)
def get_readonly_engine(url=None):
    url = url or config.DATABASE_URL
    engine = create_engine(url, future=True)

    if engine.dialect.name == "sqlite":

        @event.listens_for(engine, "connect")
        def _sqlite_readonly(dbapi_conn, _):
            dbapi_conn.execute("PRAGMA query_only = ON")

    elif engine.dialect.name == "postgresql":

        @event.listens_for(engine, "begin")
        def _pg_readonly(conn):
            conn.exec_driver_sql("SET TRANSACTION READ ONLY")

    return engine


def dialect_name(url=None):
    return get_engine(url).dialect.name


def decimais_para_float(df):
    for col in df.columns:
        amostra = df[col].dropna()
        if df[col].dtype == object and len(amostra) and isinstance(amostra.iloc[0], Decimal):
            df[col] = df[col].astype(float)
    return df


def read_table(name, url=None):
    if name not in TABLES:
        raise ValueError(f"Tabela desconhecida: {name}")
    df = decimais_para_float(pd.read_sql(text(f"SELECT * FROM {name}"), get_engine(url)))
    for col in ("data", "data_cadastro", "data_inicio", "data_fim"):
        if col in df.columns:
            df[col] = pd.to_datetime(df[col])
    return df


def load_sales(url=None):
    vendas = read_table("vendas", url)
    clientes = read_table("clientes", url)
    produtos = read_table("produtos", url)
    df = vendas.merge(
        clientes[["cliente_id", "nome", "canal", "regiao", "uf", "cidade"]].rename(columns={"nome": "cliente"}),
        on="cliente_id",
        how="left",
    ).merge(
        produtos[["produto_id", "nome", "categoria"]].rename(columns={"nome": "produto"}),
        on="produto_id",
        how="left",
    )
    return df


def database_ready(url=None):
    try:
        with get_engine(url).connect() as conn:
            conn.execute(text("SELECT 1 FROM vendas LIMIT 1"))
        return True
    except Exception:
        return False
