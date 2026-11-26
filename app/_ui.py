import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from trade_intel import db, services
from trade_intel.data.generate import generate, save

PALETA = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
TEXTO, TEXTO_2, GRADE = "#191919", "#666666", "#ececec"

COR_SEGMENTO = {"Campeões": PALETA[0], "Em crescimento": PALETA[2], "Em risco": PALETA[1], "Inativos": "#9c9c9c"}

pio.templates["trade"] = go.layout.Template(
    layout=dict(
        colorway=PALETA,
        font=dict(family="Inter, system-ui, sans-serif", color=TEXTO, size=13),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(showgrid=False, linecolor=GRADE, tickfont=dict(color=TEXTO_2), automargin=True),
        yaxis=dict(gridcolor=GRADE, zeroline=False, tickfont=dict(color=TEXTO_2), automargin=True),
        title=dict(x=0, xanchor="left", font=dict(size=16)),
        hovermode="x unified",
        margin=dict(l=60, r=20, t=50, b=10),
        legend=dict(orientation="h", yanchor="top", y=-0.12, x=0, title=None),
        bargap=0.25,
    )
)
pio.templates.default = "trade"


def configurar_pagina(titulo):
    st.set_page_config(page_title=f"{titulo} · Trade Intelligence", layout="wide")
    st.markdown(
        """
        <style>
          [data-testid="stMetricValue"] { font-size: 1.6rem; }
          .block-container { padding-top: 2rem; }
          .nota { color: #666; font-size: 0.9rem; }
        </style>""",
        unsafe_allow_html=True,
    )
    garantir_banco()


def garantir_banco():
    if not db.database_ready():
        with st.spinner("Primeiro acesso: gerando a base de dados sintética (leva alguns segundos)..."):
            save(generate())
            services.limpar_cache()


def brl(valor, casas=0):
    if valor is None or pd.isna(valor):
        return "—"
    s = f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"


def num(valor, casas=0):
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def compacto(valor, prefixo="R$ "):
    for lim, suf in ((1e9, " bi"), (1e6, " mi"), (1e3, " mil")):
        if abs(valor) >= lim:
            return f"{prefixo}{num(valor / lim, 1)}{suf}"
    return f"{prefixo}{num(valor)}"


def delta(v):
    return None if v is None else f"{v:+.1f}%".replace(".", ",")


def rodape():
    st.divider()
    st.caption(
        "Dados 100% sintéticos de uma empresa fictícia (Ingrevia Ingredientes) · "
        "Projeto de portfólio · [Código no GitHub](https://github.com/luisbobsled/trade-intelligence)"
    )
