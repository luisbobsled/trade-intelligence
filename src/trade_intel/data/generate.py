import argparse
from dataclasses import dataclass

import numpy as np
import pandas as pd

START = pd.Timestamp("2023-01-02")
END = pd.Timestamp("2026-10-31")

REGIOES = {
    "Sudeste": (
        0.45,
        {
            "SP": ["São Paulo", "Campinas", "Marília", "Ribeirão Preto", "Bauru"],
            "MG": ["Belo Horizonte", "Uberlândia", "Juiz de Fora"],
            "RJ": ["Rio de Janeiro", "Niterói"],
        },
    ),
    "Sul": (
        0.20,
        {
            "PR": ["Curitiba", "Londrina", "Maringá"],
            "SC": ["Joinville", "Florianópolis"],
            "RS": ["Porto Alegre", "Caxias do Sul"],
        },
    ),
    "Nordeste": (0.17, {"BA": ["Salvador", "Feira de Santana"], "PE": ["Recife", "Caruaru"], "CE": ["Fortaleza"]}),
    "Centro-Oeste": (0.12, {"GO": ["Goiânia", "Anápolis"], "DF": ["Brasília"], "MT": ["Cuiabá"]}),
    "Norte": (0.06, {"PA": ["Belém"], "AM": ["Manaus"]}),
}

CANAIS = {
    "Indústria Alimentícia": (0.25, 9.0, 0.35, 0.12, ["Aromas", "Corantes Naturais", "Espessantes e Estabilizantes"]),
    "Distribuidor/Atacado": (
        0.20,
        6.0,
        0.45,
        0.15,
        ["Realçadores de Sabor", "Temperos e Condimentos", "Mixes para Panificação"],
    ),
    "Food Service": (
        0.25,
        2.2,
        0.55,
        0.05,
        ["Temperos e Condimentos", "Realçadores de Sabor", "Espessantes e Estabilizantes"],
    ),
    "Panificação e Confeitaria": (0.30, 1.4, 0.60, 0.00, ["Mixes para Panificação", "Aromas", "Corantes Naturais"]),
}

CATEGORIAS = {
    "Aromas": (
        (80, 180),
        [
            "Aroma de Baunilha",
            "Aroma de Morango",
            "Aroma de Chocolate",
            "Aroma de Laranja",
            "Aroma de Coco",
            "Aroma de Panetone",
            "Aroma de Manteiga",
        ],
    ),
    "Corantes Naturais": (
        (60, 150),
        [
            "Corante Urucum",
            "Corante Cúrcuma",
            "Corante Carmim",
            "Corante Beterraba",
            "Corante Caramelo",
            "Corante Spirulina",
        ],
    ),
    "Espessantes e Estabilizantes": (
        (30, 70),
        [
            "Goma Xantana",
            "Carragena",
            "Pectina Cítrica",
            "Amido Modificado",
            "Estabilizante para Sorvete",
            "Gelatina em Pó",
            "CMC",
        ],
    ),
    "Realçadores de Sabor": (
        (25, 60),
        [
            "Glutamato Monossódico",
            "Extrato de Levedura",
            "Realçador Umami",
            "Caldo Base Carne",
            "Caldo Base Frango",
            "Caldo Base Legumes",
        ],
    ),
    "Mixes para Panificação": (
        (12, 30),
        [
            "Mix Pão Francês",
            "Mix Pão de Queijo",
            "Mix Bolo Chocolate",
            "Mix Bolo Baunilha",
            "Mix Panetone",
            "Mix Brioche",
            "Melhorador de Farinha",
        ],
    ),
    "Temperos e Condimentos": (
        (20, 50),
        [
            "Tempero Completo",
            "Páprica Defumada",
            "Lemon Pepper",
            "Chimichurri",
            "Alho Desidratado",
            "Cebola Desidratada",
            "Ervas Finas",
        ],
    ),
}

SAZONALIDADE = {
    "Aromas": [0.80, 0.85, 1.00, 1.05, 0.95, 0.95, 0.95, 1.00, 1.15, 1.30, 1.30, 1.05],
    "Corantes Naturais": [0.85, 1.10, 1.30, 1.25, 0.90, 0.90, 0.90, 0.95, 1.00, 1.15, 1.10, 0.95],
    "Espessantes e Estabilizantes": [1.25, 1.20, 1.05, 0.90, 0.80, 0.75, 0.75, 0.85, 0.95, 1.10, 1.25, 1.30],
    "Realçadores de Sabor": [0.95, 0.90, 1.00, 1.00, 1.05, 1.05, 1.05, 1.00, 1.00, 1.00, 1.00, 1.05],
    "Mixes para Panificação": [0.80, 0.80, 0.95, 1.00, 1.15, 1.30, 1.25, 1.00, 1.20, 1.35, 1.30, 0.90],
    "Temperos e Condimentos": [0.95, 0.90, 1.00, 1.00, 1.00, 1.05, 1.05, 1.00, 1.00, 1.00, 1.05, 1.15],
}

TIPOS_CAMPANHA = {
    "Degustação": (1.22, 0.05, 0.0, (15_000, 45_000)),
    "Desconto Progressivo": (1.35, 0.06, 8.0, (20_000, 60_000)),
    "Material de PDV": (1.08, 0.04, 0.0, (10_000, 30_000)),
    "Feira/Evento": (1.15, 0.06, 0.0, (40_000, 120_000)),
}

PREFIXOS = {
    "Indústria Alimentícia": ["Indústria", "Alimentos", "Frigorífico", "Laticínios", "Massas", "Sorvetes"],
    "Distribuidor/Atacado": ["Distribuidora", "Atacadista", "Comercial", "Distrib."],
    "Food Service": ["Restaurante", "Buffet", "Cozinha Industrial", "Rede de Lanchonetes"],
    "Panificação e Confeitaria": ["Panificadora", "Padaria", "Confeitaria", "Doceria"],
}
NOMES = [
    "Bom Sabor",
    "Estrela",
    "Ouro Fino",
    "São Jorge",
    "Família",
    "Nova Era",
    "Real",
    "Santa Clara",
    "Pioneira",
    "Do Vale",
    "Primavera",
    "Tradição",
    "Imperial",
    "Central",
    "Paulista",
    "Serrana",
    "Aurora",
    "Delícia",
    "Mineira",
    "Gaúcha",
    "Nordestina",
    "Boa Vista",
    "Horizonte",
    "Bela Vista",
]


@dataclass
class Dataset:
    clientes: pd.DataFrame
    produtos: pd.DataFrame
    campanhas: pd.DataFrame
    vendas: pd.DataFrame

    def as_dict(self):
        return {
            "clientes": self.clientes,
            "produtos": self.produtos,
            "campanhas": self.campanhas,
            "vendas": self.vendas,
        }


def _gerar_produtos(rng):
    linhas = []
    pid = 1
    for cat, ((pmin, pmax), nomes) in CATEGORIAS.items():
        for nome in nomes:
            linhas.append(
                {
                    "produto_id": pid,
                    "nome": nome,
                    "categoria": cat,
                    "unidade": "kg",
                    "preco_tabela_kg": round(float(rng.uniform(pmin, pmax)), 2),
                }
            )
            pid += 1
    return pd.DataFrame(linhas)


def _gerar_clientes(rng, n):
    regioes = list(REGIOES)
    pesos_reg = np.array([REGIOES[r][0] for r in regioes])
    canais = list(CANAIS)
    pesos_can = np.array([CANAIS[c][0] for c in canais])
    total_dias = (END - START).days

    linhas, usados = [], set()
    for cid in range(1, n + 1):
        regiao = rng.choice(regioes, p=pesos_reg / pesos_reg.sum())
        uf = rng.choice(list(REGIOES[regiao][1]))
        cidade = rng.choice(REGIOES[regiao][1][uf])
        canal = rng.choice(canais, p=pesos_can / pesos_can.sum())
        while True:
            nome = f"{rng.choice(PREFIXOS[canal])} {rng.choice(NOMES)}"
            if nome not in usados:
                break
            nome = f"{nome} {cidade}"
            if nome not in usados:
                break
        usados.add(nome)
        if rng.random() < 0.70:
            cadastro = START - pd.Timedelta(days=int(rng.integers(30, 1500)))
        else:
            cadastro = START + pd.Timedelta(days=int(rng.integers(0, int(total_dias * 0.85))))
        linhas.append(
            {
                "cliente_id": cid,
                "nome": nome,
                "canal": canal,
                "regiao": regiao,
                "uf": uf,
                "cidade": cidade,
                "data_cadastro": cadastro.normalize(),
            }
        )
    return pd.DataFrame(linhas)


def _gerar_campanhas(rng, n):
    regioes = list(REGIOES)
    categorias = list(CATEGORIAS)
    tipos = list(TIPOS_CAMPANHA)
    semanas = pd.date_range(START + pd.Timedelta(weeks=10), END - pd.Timedelta(weeks=8), freq="W-MON")
    inicios = np.sort(rng.choice(semanas, size=n, replace=False))
    linhas = []
    for i, ini in enumerate(inicios, start=1):
        ini = pd.Timestamp(ini)
        tipo = rng.choice(tipos)
        regiao = rng.choice(regioes, p=[0.35, 0.25, 0.2, 0.12, 0.08])
        categoria = rng.choice(categorias)
        dur = int(rng.integers(3, 7))
        mu, sd, desc, (imin, imax) = TIPOS_CAMPANHA[tipo]
        uplift = max(0.95, rng.normal(mu, sd))
        if rng.random() < 0.15:
            uplift = rng.uniform(0.97, 1.03)
        linhas.append(
            {
                "campanha_id": i,
                "nome": f"{tipo} {categoria} {regiao} {ini.strftime('%m/%Y')}",
                "tipo": tipo,
                "regiao": regiao,
                "categoria": categoria,
                "data_inicio": ini,
                "data_fim": ini + pd.Timedelta(weeks=dur) - pd.Timedelta(days=1),
                "desconto_pct": desc,
                "investimento": round(float(rng.uniform(imin, imax)), -2),
                "uplift_real": uplift,
            }
        )
    return pd.DataFrame(linhas)


def generate(seed=42, n_clientes=600, n_campanhas=28, keep_truth=False):
    rng = np.random.default_rng(seed)
    produtos = _gerar_produtos(rng)
    clientes = _gerar_clientes(rng, n_clientes)
    campanhas = _gerar_campanhas(rng, n_campanhas)

    semanas = pd.date_range(START, END, freq="W-MON")
    n_sem = len(semanas)
    meses = semanas.month.to_numpy() - 1
    anos_desde_inicio = ((semanas - START).days / 365.25).to_numpy()
    categorias = list(CATEGORIAS)
    cat_idx = {c: i for i, c in enumerate(categorias)}
    saz = np.array([SAZONALIDADE[c] for c in categorias])[:, meses]
    saz = saz * np.where(np.isin(meses, [0, 1]), 0.95, 1.0)

    uplift = {r: np.ones((len(categorias), n_sem)) for r in REGIOES}
    camp_id = {r: np.zeros((len(categorias), n_sem), dtype=int) for r in REGIOES}
    camp_desc = {r: np.zeros((len(categorias), n_sem)) for r in REGIOES}
    for c in campanhas.itertuples():
        ativo = (semanas >= c.data_inicio) & (semanas <= c.data_fim)
        ci = cat_idx[c.categoria]
        uplift[c.regiao][ci, ativo] *= c.uplift_real
        camp_id[c.regiao][ci, ativo] = c.campanha_id
        camp_desc[c.regiao][ci, ativo] = c.desconto_pct

    prod_por_cat = {c: produtos.loc[produtos.categoria == c, "produto_id"].to_numpy() for c in categorias}
    preco_tabela = produtos.set_index("produto_id")["preco_tabela_kg"]
    inflacao = 1.045**anos_desde_inicio

    partes = []
    for cli in clientes.itertuples():
        _, escala, freq, desc_canal, favoritas = CANAIS[cli.canal]
        escala = escala * rng.lognormal(0, 0.5)
        freq = float(np.clip(freq * rng.lognormal(0, 0.3), 0.08, 0.95))

        n_prod = int(rng.integers(3, 11))
        cats = [c if rng.random() < 0.75 else rng.choice(categorias) for c in rng.choice(favoritas, size=n_prod)]
        carteira = np.unique([rng.choice(prod_por_cat[c]) for c in cats])
        pesos_prod = rng.dirichlet(np.ones(len(carteira)) * 1.5)
        cat_carteira = produtos.set_index("produto_id").loc[carteira, "categoria"].map(cat_idx).to_numpy()

        tendencia = np.exp(rng.normal(0.04, 0.12) * anos_desde_inicio)
        freq_vec = np.full(n_sem, freq)
        perfil = rng.random()
        ativo = semanas >= cli.data_cadastro
        if perfil < 0.12:
            corte = int(rng.integers(int(n_sem * 0.3), n_sem - 6))
            ativo = ativo & (np.arange(n_sem) < corte)
        elif perfil < 0.24:
            ini_queda = int(rng.integers(n_sem - 40, n_sem - 12))
            fator = np.ones(n_sem)
            fator[ini_queda:] = np.linspace(1.0, 0.35, n_sem - ini_queda)
            tendencia = tendencia * fator
            freq_vec[ini_queda:] *= np.linspace(1.0, 0.4, n_sem - ini_queda)

        compra = (rng.random(n_sem) < freq_vec) & ativo
        idx_sem = np.flatnonzero(compra)
        if idx_sem.size == 0:
            continue
        n_itens = rng.integers(1, min(4, len(carteira)) + 1, size=idx_sem.size)
        sem_linha = np.repeat(idx_sem, n_itens)
        pos = rng.choice(len(carteira), size=sem_linha.size, p=pesos_prod)
        prod = carteira[pos]
        ci = cat_carteira[pos]

        up = uplift[cli.regiao][ci, sem_linha]
        qtd = escala * 25 * saz[ci, sem_linha] * tendencia[sem_linha] * up * rng.lognormal(0, 0.25, size=sem_linha.size)
        qtd = np.maximum(1.0, np.round(qtd, 1))
        preco = (
            preco_tabela.loc[prod].to_numpy()
            * inflacao[sem_linha]
            * (1 - desc_canal)
            * rng.normal(1, 0.02, size=sem_linha.size)
        )
        dia = semanas[sem_linha] + pd.to_timedelta(rng.integers(0, 5, size=sem_linha.size), unit="D")
        desc = camp_desc[cli.regiao][ci, sem_linha]
        cid = camp_id[cli.regiao][ci, sem_linha]

        partes.append(
            pd.DataFrame(
                {
                    "data": dia,
                    "cliente_id": cli.cliente_id,
                    "produto_id": prod,
                    "quantidade_kg": qtd,
                    "preco_unitario": np.round(preco, 2),
                    "desconto_pct": desc,
                    "campanha_id": np.where(cid > 0, cid, np.nan),
                }
            )
        )

    vendas = pd.concat(partes, ignore_index=True)
    vendas = vendas[vendas["data"] <= END].sort_values(["data", "cliente_id"]).reset_index(drop=True)
    vendas["valor_total"] = np.round(
        vendas["quantidade_kg"] * vendas["preco_unitario"] * (1 - vendas["desconto_pct"] / 100), 2
    )
    vendas["campanha_id"] = vendas["campanha_id"].astype("Int64")
    vendas.insert(0, "venda_id", np.arange(1, len(vendas) + 1))

    return Dataset(
        clientes=clientes,
        produtos=produtos,
        campanhas=campanhas if keep_truth else campanhas.drop(columns="uplift_real"),
        vendas=vendas,
    )


def save(dataset, url=None):
    from sqlalchemy import Numeric, text

    from ..db import get_engine

    decimais = {
        "valor_total": Numeric(14, 2),
        "preco_unitario": Numeric(12, 2),
        "preco_tabela_kg": Numeric(12, 2),
        "investimento": Numeric(14, 2),
        "quantidade_kg": Numeric(12, 1),
        "desconto_pct": Numeric(5, 2),
    }

    engine = get_engine(url)
    with engine.begin() as conn:
        for tabela in ("vendas", "campanhas", "produtos", "clientes"):
            conn.execute(text(f"DROP TABLE IF EXISTS {tabela}"))
    for nome, df in dataset.as_dict().items():
        df = df.copy()
        for col in df.columns:
            if pd.api.types.is_datetime64_any_dtype(df[col]):
                df[col] = df[col].dt.date
        df.to_sql(
            nome,
            engine,
            index=False,
            if_exists="replace",
            chunksize=20_000,
            dtype={c: t for c, t in decimais.items() if c in df.columns},
        )
    with engine.begin() as conn:
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_vendas_data ON vendas (data)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_vendas_cliente ON vendas (cliente_id)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_vendas_produto ON vendas (produto_id)"))


def main():
    parser = argparse.ArgumentParser(description="Gera os dados sintéticos e grava no banco.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--clientes", type=int, default=600)
    parser.add_argument("--csv", action="store_true", help="também exporta CSVs para data/raw/")
    args = parser.parse_args()

    from .. import config

    ds = generate(seed=args.seed, n_clientes=args.clientes)
    save(ds)
    if args.csv:
        raw = config.DATA_DIR / "raw"
        raw.mkdir(parents=True, exist_ok=True)
        for nome, df in ds.as_dict().items():
            df.to_csv(raw / f"{nome}.csv", index=False)
    print(
        f"{len(ds.vendas):,} vendas | {len(ds.clientes)} clientes | {len(ds.produtos)} produtos | "
        f"{len(ds.campanhas)} campanhas → {config.DATABASE_URL}"
    )


if __name__ == "__main__":
    main()
