import plotly.express as px
import streamlit as st
from _ui import configurar_pagina, rodape

from trade_intel import assistant

configurar_pagina("Assistente")
st.title("Assistente comercial")
st.markdown("Pergunte em português. O assistente gera o SQL, consulta o banco (somente leitura) e explica o resultado.")

if not assistant.llm_disponivel():
    st.warning(
        "**Modo demonstração**: nenhum LLM configurado. As perguntas prontas abaixo funcionam normalmente. "
        "Para perguntas livres, defina `ANTHROPIC_API_KEY` no `.env` (ou use Ollama, veja o README)."
    )

if "historico" not in st.session_state:
    st.session_state.historico = []

st.markdown("**Perguntas prontas:**")
ex = assistant.exemplos()
cols = st.columns(3)
clicada = None
for i, e in enumerate(ex):
    if cols[i % 3].button(e["pergunta"], key=f"ex{i}", width="stretch"):
        clicada = e["pergunta"]


def mostrar(r):
    with st.chat_message("user"):
        st.write(r.pergunta)
    with st.chat_message("assistant"):
        if r.erro:
            st.error(r.erro)
            if r.sql:
                st.code(r.sql, language="sql")
            return
        st.write(r.texto)
        g = r.grafico or {}
        if g.get("tipo") in ("barra", "linha") and g.get("x") in r.dados and g.get("y") in r.dados and len(r.dados) > 1:
            if g["tipo"] == "barra":
                d = r.dados.iloc[::-1]
                fig = px.bar(d, x=g["y"], y=g["x"], orientation="h")
                fig.update_traces(marker_color="#257de0")
                altura = max(260, 34 * len(d) + 80)
            else:
                fig = px.line(r.dados, x=g["x"], y=g["y"])
                fig.update_traces(line_width=2)
                altura = 340
            fig.update_layout(height=altura, hovermode="closest", yaxis_title=None)
            st.plotly_chart(fig, width="stretch", theme=None)
        st.dataframe(r.dados, hide_index=True, width="stretch")
        with st.expander("Ver SQL gerado"):
            st.code(r.sql, language="sql")
        st.caption(f"Modo: {r.modo} · {len(r.dados)} linha(s)")


for r in st.session_state.historico:
    mostrar(r)

pergunta = st.chat_input("Ex.: Quais clientes do Sul mais compraram Aromas em 2026?") or clicada
if pergunta:
    with st.spinner("Consultando..."):
        resp = assistant.ask(pergunta)
    st.session_state.historico.append(resp)
    mostrar(resp)

rodape()
