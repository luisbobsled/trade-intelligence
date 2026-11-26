import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

SEGMENTOS = {
    "Campeões": (
        "Base sólida: compram muito, com frequência e de forma estável.",
        "Proteger a conta: visita do KAM, prioridade em lançamentos e co-desenvolvimento de produtos.",
    ),
    "Em crescimento": (
        "Clientes novos ou acelerando as compras nos últimos 90 dias.",
        "Cross-sell de categorias que ainda não compram e degustação de lançamentos.",
    ),
    "Em risco": (
        "Já foram bons clientes, mas a compra está caindo ou atrasada.",
        "Contato comercial imediato, entender o motivo e oferecer condição especial de recompra.",
    ),
    "Inativos": (
        "Não compram há muito tempo.",
        "Campanha de reativação de baixo custo (e-mail/WhatsApp) e pesquisa de motivo de perda.",
    ),
}
ORDEM = list(SEGMENTOS)


def rfm_table(df, ref_date=None):
    ref = (ref_date or df["data"].max()) + pd.Timedelta(days=1)
    ult12 = df[df["data"] > ref - pd.Timedelta(days=365)]
    rec = df.groupby("cliente_id")["data"].max().rename("ultima_compra")

    agg = ult12.groupby("cliente_id").agg(frequencia=("data", "nunique"), valor=("valor_total", "sum"))
    t90 = df[df["data"] > ref - pd.Timedelta(days=90)].groupby("cliente_id")["valor_total"].sum()
    t180 = (
        df[(df["data"] <= ref - pd.Timedelta(days=90)) & (df["data"] > ref - pd.Timedelta(days=180))]
        .groupby("cliente_id")["valor_total"]
        .sum()
    )

    info = df.groupby("cliente_id")[["cliente", "canal", "regiao", "uf", "cidade"]].first()
    out = info.join(rec).join(agg).fillna({"frequencia": 0, "valor": 0.0})
    out["recencia_dias"] = (ref - out["ultima_compra"]).dt.days
    v90 = t90.reindex(out.index).fillna(0)
    v180 = t180.reindex(out.index).fillna(0)
    out["tendencia_pct"] = np.where(v180 > 0, (v90 - v180) / v180 * 100, np.where(v90 > 0, 100.0, -100.0))
    out["tendencia_pct"] = out["tendencia_pct"].clip(-100, 300)
    return out.reset_index()


def _features(rfm):
    X = np.column_stack(
        [
            np.log1p(rfm["recencia_dias"]),
            np.log1p(rfm["frequencia"]),
            np.log1p(rfm["valor"]),
            rfm["tendencia_pct"].clip(-100, 100) / 100,
        ]
    )
    return StandardScaler().fit_transform(X)


def _nomear_clusters(rfm, labels):
    c = (
        rfm.assign(cluster=labels)
        .groupby("cluster")
        .agg(
            rec=("recencia_dias", "median"),
            freq=("frequencia", "median"),
            val=("valor", "median"),
            tend=("tendencia_pct", "median"),
        )
    )
    nomes: dict[int, str] = {}
    restantes = list(c.index)

    inativo = c.loc[restantes, "rec"].idxmax()
    nomes[inativo] = "Inativos"
    restantes.remove(inativo)

    risco = c.loc[restantes, "tend"].idxmin()
    nomes[risco] = "Em risco"
    restantes.remove(risco)

    crescimento = c.loc[restantes, "tend"].idxmax()
    nomes[crescimento] = "Em crescimento"
    restantes.remove(crescimento)

    for r in restantes:
        nomes[r] = "Campeões"
    return nomes


def segment(df, k=4, seed=42):
    rfm = rfm_table(df)
    X = _features(rfm)
    km = KMeans(n_clusters=k, n_init=20, random_state=seed)
    labels = km.fit_predict(X)
    nomes = _nomear_clusters(rfm, labels)
    rfm["segmento"] = pd.Categorical([nomes[label] for label in labels], categories=ORDEM, ordered=True)
    rfm["acao_recomendada"] = rfm["segmento"].map({s: a for s, (_, a) in SEGMENTOS.items()}).astype(str)

    intervalo = (
        df.sort_values("data")
        .groupby("cliente_id")["data"]
        .apply(lambda d: d.drop_duplicates().diff().dt.days.quantile(0.9))
    )
    rfm["intervalo_p90_dias"] = rfm["cliente_id"].map(intervalo).fillna(np.inf)
    rfm["alerta_churn"] = (rfm["recencia_dias"] > 1.5 * rfm["intervalo_p90_dias"]) & (rfm["recencia_dias"] < 365)

    info = {
        "silhueta": float(silhouette_score(X, labels)),
        "k": k,
        "inercia_por_k": {
            kk: float(KMeans(n_clusters=kk, n_init=10, random_state=seed).fit(X).inertia_) for kk in range(2, 9)
        },
    }
    return rfm, info


def resumo_segmentos(rfm):
    res = rfm.groupby("segmento", observed=True).agg(
        clientes=("cliente_id", "count"),
        faturamento_12m=("valor", "sum"),
        recencia_mediana=("recencia_dias", "median"),
        pedidos_medianos=("frequencia", "median"),
        tendencia_mediana=("tendencia_pct", "median"),
    )
    res["participacao_pct"] = res["faturamento_12m"] / res["faturamento_12m"].sum() * 100
    res["descricao"] = [SEGMENTOS[s][0] for s in res.index]
    res["acao_recomendada"] = [SEGMENTOS[s][1] for s in res.index]
    return res.reset_index()
