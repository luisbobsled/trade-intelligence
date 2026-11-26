import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd

FREQ = "W-MON"
METRICAS = {"quantidade_kg": "Volume (kg)", "valor_total": "Faturamento (R$)"}


def weekly_series(df, metric="quantidade_kg", level=None, value=None):
    if metric not in METRICAS:
        raise ValueError(f"Métrica inválida: {metric}")
    if level and value:
        df = df[df[level] == value]
    s = df.set_index("data")[metric].resample(FREQ, label="left", closed="left").sum().asfreq(FREQ, fill_value=0.0)
    s.name = metric
    return s


def mae(y, p):
    return float(np.mean(np.abs(np.asarray(y) - np.asarray(p))))


def mape(y, p):
    y, p = np.asarray(y, float), np.asarray(p, float)
    mask = y != 0
    return float(np.mean(np.abs((y[mask] - p[mask]) / y[mask])) * 100)


def wape(y, p):
    y, p = np.asarray(y, float), np.asarray(p, float)
    return float(np.sum(np.abs(y - p)) / np.sum(np.abs(y)) * 100)


def _future_index(train, horizon):
    return pd.date_range(train.index[-1] + pd.Timedelta(weeks=1), periods=horizon, freq=FREQ)


def moving_average(train, horizon, window=8):
    return pd.Series(train.iloc[-window:].mean(), index=_future_index(train, horizon))


def seasonal_naive(train, horizon, season=52):
    idx = _future_index(train, horizon)
    vals = [train.iloc[-season + (h % season)] for h in range(horizon)]
    return pd.Series(vals, index=idx)


def holt_winters(train, horizon):
    from statsmodels.tsa.holtwinters import ExponentialSmoothing

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = ExponentialSmoothing(
            np.log1p(train.clip(lower=0)),
            trend="add",
            damped_trend=True,
            seasonal="add",
            seasonal_periods=52,
            initialization_method="estimated",
        ).fit()
        pred = np.expm1(model.forecast(horizon))
    pred.index = _future_index(train, horizon)
    return pred.clip(lower=0)


LAGS = (1, 2, 3, 4, 8, 52)


def _features(hist, when):
    v = hist.to_numpy()
    feats = {f"lag_{k}": np.log1p(v[-k]) for k in LAGS}
    feats["mm_4"] = np.log1p(v[-4:].mean())
    feats["mm_12"] = np.log1p(v[-12:].mean())
    feats["semana_ano"] = int(when.isocalendar().week)
    feats["mes"] = when.month
    return feats


def _make_regressor():
    import lightgbm as lgb

    return lgb.LGBMRegressor(
        n_estimators=400,
        learning_rate=0.03,
        num_leaves=15,
        min_child_samples=8,
        subsample=0.9,
        subsample_freq=1,
        colsample_bytree=0.9,
        random_state=42,
        verbose=-1,
    )


def lightgbm_recursive(train, horizon):
    start = max(LAGS)
    X = [_features(train.iloc[:i], train.index[i]) for i in range(start, len(train))]
    y = np.log1p(train.iloc[start:].to_numpy())
    model = _make_regressor()
    model.fit(pd.DataFrame(X), y)

    hist = train.copy()
    preds = []
    for when in _future_index(train, horizon):
        x = pd.DataFrame([_features(hist, when)])
        p = float(np.expm1(model.predict(x)[0]))
        p = max(p, 0.0)
        preds.append(p)
        hist = pd.concat([hist, pd.Series([p], index=[when])])
    return pd.Series(preds, index=_future_index(train, horizon))


def ensemble(train, horizon):
    return (moving_average(train, horizon) + holt_winters(train, horizon) + lightgbm_recursive(train, horizon)) / 3


MODELOS = {
    "Média móvel (8 sem.)": moving_average,
    "Sazonal ingênuo": seasonal_naive,
    "Holt-Winters": holt_winters,
    "LightGBM": lightgbm_recursive,
    "Ensemble": ensemble,
}
BASELINES = ("Média móvel (8 sem.)", "Sazonal ingênuo")


@dataclass
class BacktestResult:
    metricas: pd.DataFrame
    previsoes: pd.DataFrame
    melhor_modelo: str
    erros_relativos: dict


def backtest(series, horizon=12, models=None, folds=4):
    models = models or MODELOS
    if len(series) < 52 * 2 + horizon * folds:
        raise ValueError("Histórico curto demais: são necessárias pelo menos ~2 anos de dados.")
    acc: dict[str, list[dict]] = {m: [] for m in models}
    erros: dict[str, list[np.ndarray]] = {m: [] for m in models}
    prev = None
    for k in range(folds):
        fim = len(series) - k * horizon
        train, test = series.iloc[: fim - horizon], series.iloc[fim - horizon : fim]
        fold_prev = {"real": test}
        for nome, fn in models.items():
            p = fn(train, horizon).reindex(test.index)
            fold_prev[nome] = p
            acc[nome].append({"MAE": mae(test, p), "MAPE (%)": mape(test, p), "WAPE (%)": wape(test, p)})
            erros[nome].append((np.abs(p - test) / test.replace(0, np.nan)).to_numpy())
        if k == 0:
            prev = pd.DataFrame(fold_prev)
    met = pd.DataFrame([{"modelo": m, **pd.DataFrame(v).mean().to_dict()} for m, v in acc.items()])
    met = met.sort_values("WAPE (%)").reset_index(drop=True)
    return BacktestResult(
        metricas=met,
        previsoes=prev,
        melhor_modelo=met.iloc[0]["modelo"],
        erros_relativos={m: np.concatenate(e) for m, e in erros.items()},
    )


def ganho_sobre_baseline(bt):
    met = bt.metricas.set_index("modelo")["WAPE (%)"]
    base = met[[b for b in BASELINES if b in met.index]].min()
    return float((base - met.min()) / base * 100)


def forecast(series, horizon=12, model=None, bt=None):
    bt = bt or backtest(series, horizon)
    model = model or bt.melhor_modelo
    pred = MODELOS[model](series, horizon)
    erros_rel = bt.erros_relativos[model]
    q = float(np.nanquantile(erros_rel, 0.8)) if np.isfinite(erros_rel).any() else 0.2
    return pd.DataFrame(
        {"previsao": pred, "inferior": (pred * (1 - q)).clip(lower=0), "superior": pred * (1 + q)}
    ).rename_axis("semana")
