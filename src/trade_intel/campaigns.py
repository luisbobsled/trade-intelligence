import numpy as np
import pandas as pd

SEMANAS_ANTES = 12
MARGEM_BRUTA = 0.35
NIVEL_SIGNIFICANCIA = 0.10


def _pivot_semanal(vendas):
    return (
        vendas.assign(semana=vendas["data"].dt.to_period("W-SUN").dt.start_time)
        .pivot_table(
            index="semana", columns=["categoria", "regiao"], values="valor_total", aggfunc="sum", fill_value=0.0
        )
        .asfreq("W-MON", fill_value=0.0)
    )


def _did(trat, ctrl, ini, dur):
    pre = slice(ini - SEMANAS_ANTES, ini)
    dur_s = slice(ini, ini + dur)
    t_pre, t_dur = trat[pre].mean(), trat[dur_s].mean()
    k_pre, k_dur = ctrl[pre].mean(), ctrl[dur_s].mean()
    if min(t_pre, k_pre, k_dur) <= 0:
        return np.nan
    return (t_dur / t_pre) / (k_dur / k_pre) - 1


def avaliar_campanhas(vendas, campanhas, margem=MARGEM_BRUTA):
    piv = _pivot_semanal(vendas)
    semanas = piv.index
    regioes = sorted(vendas["regiao"].unique())

    def idx(data):
        return int(semanas.searchsorted(data.to_period("W-SUN").start_time))

    ocupado = {}
    for c in campanhas.itertuples():
        m = ocupado.setdefault((c.categoria, c.regiao), np.zeros(len(semanas), bool))
        m[max(0, idx(c.data_inicio) - SEMANAS_ANTES) : idx(c.data_fim) + 1] = True

    linhas = []
    for c in campanhas.itertuples():
        ini = idx(c.data_inicio)
        dur = idx(c.data_fim) - ini + 1
        concorrentes = campanhas[
            (campanhas["categoria"] == c.categoria)
            & (campanhas["campanha_id"] != c.campanha_id)
            & (campanhas["data_inicio"] <= c.data_fim)
            & (campanhas["data_fim"] >= c.data_inicio - pd.Timedelta(weeks=SEMANAS_ANTES))
        ]
        controles = [r for r in regioes if r != c.regiao and r not in set(concorrentes["regiao"])]
        trat = piv[(c.categoria, c.regiao)].to_numpy() if (c.categoria, c.regiao) in piv else np.zeros(len(semanas))
        ctrl = sum(piv[(c.categoria, r)].to_numpy() for r in controles if (c.categoria, r) in piv)

        uplift = _did(trat, ctrl, ini, dur) if ini >= SEMANAS_ANTES and ini + dur <= len(semanas) else np.nan

        livre = ~ocupado.get((c.categoria, c.regiao), np.zeros(len(semanas), bool))
        placebos = [
            _did(trat, ctrl, s, dur)
            for s in range(SEMANAS_ANTES, len(semanas) - dur)
            if livre[s - SEMANAS_ANTES : s + dur].all()
        ]
        placebos = np.array([p for p in placebos if np.isfinite(p)])
        p_valor = float(np.mean(placebos >= uplift)) if placebos.size >= 20 and np.isfinite(uplift) else np.nan

        semanas_camp = ((c.data_fim - c.data_inicio).days + 1) / 7
        t_dur = trat[ini : ini + dur].mean()
        incremental = (t_dur - t_dur / (1 + uplift)) * semanas_camp if np.isfinite(uplift) else np.nan
        roi = (incremental * margem - c.investimento) / c.investimento if np.isfinite(incremental) else np.nan

        linhas.append(
            {
                "campanha_id": c.campanha_id,
                "nome": c.nome,
                "tipo": c.tipo,
                "regiao": c.regiao,
                "categoria": c.categoria,
                "data_inicio": c.data_inicio,
                "data_fim": c.data_fim,
                "investimento": c.investimento,
                "uplift_%": uplift * 100,
                "p_valor": p_valor,
                "placebos": int(placebos.size),
                "receita_incremental": incremental,
                "roi_%": roi * 100,
            }
        )

    out = pd.DataFrame(linhas)
    significativo = out["p_valor"] < NIVEL_SIGNIFICANCIA
    out["significativo"] = significativo
    out["veredito"] = np.select(
        [out["uplift_%"].isna() | out["p_valor"].isna(), ~significativo, out["roi_%"] >= 0],
        ["— Dados insuficientes", "Inconclusivo (dentro do ruído)", "Funcionou e se pagou"],
        default="Funcionou, mas não se pagou",
    )
    return out.sort_values("data_inicio", ascending=False).reset_index(drop=True)


def resumo_por_tipo(avaliacao, margem=MARGEM_BRUTA):
    return (
        avaliacao.groupby("tipo")
        .agg(
            campanhas=("campanha_id", "count"),
            significativas=("significativo", "sum"),
            uplift_medio_pct=("uplift_%", "median"),
            investimento_total=("investimento", "sum"),
            receita_incremental=("receita_incremental", "sum"),
        )
        .assign(
            roi_pct=lambda d: (
                (d["receita_incremental"] * margem - d["investimento_total"]) / d["investimento_total"] * 100
            )
        )
        .sort_values("roi_pct", ascending=False)
        .reset_index()
    )
