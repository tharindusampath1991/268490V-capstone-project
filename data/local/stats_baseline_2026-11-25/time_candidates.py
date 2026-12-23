"""Time one fit and one forward per candidate on the train days of one zone. Writes nothing."""
import sys
import time

import numpy as np
from statsforecast.models import MSTL, AutoARIMA, AutoETS

from epf.config import load_config
from epf.data.splits import load_train
from epf.data.validate import HOURLY, QUARTER_HOUR

ZONE = sys.argv[1]
SLOW_SECONDS = 300
config = load_config()


def make(family: str, per_day: int):
    if family == "arima":
        return AutoARIMA(season_length=per_day)
    if family == "ets":
        return AutoETS(season_length=per_day, model="AZZ")
    return MSTL(season_length=[per_day, 7 * per_day], trend_forecaster=AutoETS(model="AZN"))


def form(family: str, model) -> str:
    if family == "arima":
        p, q, P, Q, m, d, D = model.model_["arma"]
        return f"ARIMA({p},{d},{q})({P},{D},{Q})[{m}] coef {list(model.model_['coef'])}"
    if family == "ets":
        return model.model_["method"]
    return "trend " + model.trend_forecaster.model_["method"]


def run(experiment: str, table: str, per_day: int, plan: dict[str, list[int]]) -> None:
    price = load_train(config, table, ZONE)["price"].to_numpy()
    print(f"\n===== {ZONE} experiment {experiment}, {len(price)} train values, season {per_day} =====", flush=True)
    print(f"{'family':6s} {'days':>4s} {'values':>6s} {'fit s':>8s} {'forward s':>9s} {'fc min':>8s} {'fc max':>8s} {'nan':>3s}  form", flush=True)
    for family, history in plan.items():
        for days in history:
            size = days * per_day
            fit_window = price[-size - per_day:-per_day]     # ends one day before the train end
            next_window = price[-size:]                       # ends at the train end
            model = make(family, per_day)
            started = time.perf_counter()
            try:
                model.fit(fit_window)
                fit_seconds = time.perf_counter() - started
                started = time.perf_counter()
                forecast = model.forward(next_window, h=per_day)["mean"]
                forward_seconds = time.perf_counter() - started
            except Exception as error:
                print(f"{family:6s} {days:4d} {size:6d}  FAILED after {time.perf_counter() - started:.1f} s: "
                      f"{type(error).__name__}: {error}", flush=True)
                continue
            print(f"{family:6s} {days:4d} {size:6d} {fit_seconds:8.2f} {forward_seconds:9.2f} "
                  f"{np.nanmin(forecast):8.2f} {np.nanmax(forecast):8.2f} {int(np.isnan(forecast).sum()):3d}  "
                  f"{form(family, model)}", flush=True)
            if fit_seconds > SLOW_SECONDS:
                print(f"{family}: a fit took more than {SLOW_SECONDS} s, longer histories are not timed", flush=True)
                break


warm = make("ets", 24)
started = time.perf_counter()
warm.fit(load_train(config, HOURLY, ZONE)["price"].to_numpy()[-24 * 28:])
print(f"first call of the session (ets, 28 days): {time.perf_counter() - started:.2f} s", flush=True)
HISTORY = [28, 56, 91, 182, 364]
run("H", HOURLY, 24, {"ets": HISTORY, "mstl": HISTORY, "arima": HISTORY})
run("Q", QUARTER_HOUR, 96, {"mstl": [28, 56, 91, 182], "ets": [28, 56], "arima": [28, 56]})
