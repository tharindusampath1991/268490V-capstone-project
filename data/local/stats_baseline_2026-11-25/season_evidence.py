"""Season lengths on the train days: gaps, ADF, autocorrelation, MSTL strength. Writes nothing."""
import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.seasonal import MSTL
from statsmodels.tsa.stattools import acf, adfuller

from epf.config import load_config, ordered_zones
from epf.data.splits import load_train
from epf.data.validate import HOURLY, QUARTER_HOUR

warnings.simplefilter("ignore")
config = load_config()
zones = [zone.key for zone in ordered_zones(config)]
# experiment, table, steps per day, lags to print, window of recent train days for H
SETUPS = {"H": (HOURLY, 24, [12, 23, 24, 25, 48, 144, 167, 168, 169, 192, 336]),
          "Q": (QUARTER_HOUR, 96, [48, 95, 96, 97, 192, 576, 671, 672, 673, 768, 1344])}
RECENT_DAYS = 364


def strength(part: np.ndarray, resid: np.ndarray) -> float:
    return max(0.0, 1 - resid.var() / (part + resid).var())


def top_peaks(values: np.ndarray, count: int) -> list[int]:
    """Lags that are local maxima of the autocorrelation, highest first."""
    lags = [lag for lag in range(2, len(values) - 1)
            if values[lag] > values[lag - 1] and values[lag] > values[lag + 1]]
    return sorted(lags, key=lambda lag: -values[lag])[:count]


for experiment, (table, per_day, lags) in SETUPS.items():
    day, week = per_day, 7 * per_day
    print(f"\n===== experiment {experiment}: train days, season lengths {day} and {week} =====")
    series = {zone: load_train(config, table, zone)["price"] for zone in zones}
    first = next(iter(series.values()))
    step = first.index[1] - first.index[0]
    print(f"train period {first.index[0]} to {first.index[-1]} UTC, step {step}")
    print(f"{'zone':6s} {'rows':>6s} {'empty':>5s} {'gaps':>4s} {'<=0':>6s} {'min':>9s} {'max':>9s}")
    for zone, price in series.items():
        gaps = int((price.index.to_series().diff().dropna() != step).sum())
        print(f"{zone:6s} {len(price):6d} {int(price.isna().sum()):5d} {gaps:4d} "
              f"{int((price <= 0).sum()):6d} {price.min():9.2f} {price.max():9.2f}")

    for label, cut in (("all train days", None), (f"last {RECENT_DAYS} train days", RECENT_DAYS * per_day)):
        if cut is not None and cut >= len(first):
            print(f"\n{label}: skipped, the train set of experiment {experiment} is shorter")
            continue
        print(f"\nautocorrelation, {label}")
        print(f"{'zone':6s} " + " ".join(f"{lag:>6d}" for lag in lags) + "   five highest local peaks (lag)")
        for zone, price in series.items():
            values = acf((price if cut is None else price.iloc[-cut:]).to_numpy(), nlags=2 * week + 10, fft=True)
            print(f"{zone:6s} " + " ".join(f"{values[lag]:6.3f}" for lag in lags)
                  + f"   {top_peaks(values, 5)}")

    window = min(RECENT_DAYS * per_day, len(first))
    print(f"\nMSTL with periods {day} and {week}, and ADF with {week} lags, last {window // per_day} train days")
    print(f"{'zone':6s} {'strength ' + str(day):>12s} {'strength ' + str(week):>13s} {'trend':>6s} {'ADF stat':>9s} {'p':>7s}")
    for zone, price in series.items():
        recent = price.iloc[-window:].to_numpy()
        fit = MSTL(recent, periods=(day, week)).fit()
        seasonal = np.asarray(fit.seasonal)
        resid = np.asarray(fit.resid)
        stat, p_value = adfuller(recent, maxlag=week, autolag=None)[:2]
        print(f"{zone:6s} {strength(seasonal[:, 0], resid):12.3f} {strength(seasonal[:, 1], resid):13.3f} "
              f"{strength(np.asarray(fit.trend), resid):6.3f} {stat:9.2f} {p_value:7.4f}")
