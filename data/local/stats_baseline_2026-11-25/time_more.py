"""Second timing round on train days: forced additive season for ETS, faster ARIMA searches. Writes nothing."""
import time

import numpy as np
from statsforecast.models import AutoARIMA, AutoETS

from epf.config import load_config
from epf.data.splits import load_train
from epf.data.validate import HOURLY

config = load_config()
PER_DAY = 24
prices = {zone: load_train(config, HOURLY, zone)["price"].to_numpy() for zone in ("DE_LU", "FR", "SE_1")}


def timed(label: str, zone: str, days: int, model) -> float:
    price = prices[zone]
    size = days * PER_DAY
    started = time.perf_counter()
    try:
        model.fit(price[-size - PER_DAY:-PER_DAY])
        fit_seconds = time.perf_counter() - started
        started = time.perf_counter()
        forecast = model.forward(price[-size:], h=PER_DAY)["mean"]
        forward_seconds = time.perf_counter() - started
    except Exception as error:
        print(f"{label:28s} {zone:6s} {days:4d}  FAILED after {time.perf_counter() - started:.1f} s: "
              f"{type(error).__name__}: {error}", flush=True)
        return 0.0
    fitted = model.model_
    if "arma" in fitted:
        p, q, P, Q, m, d, D = fitted["arma"]
        form = f"ARIMA({p},{d},{q})({P},{D},{Q})[{m}]"
    else:
        form = f"{fitted['method']} aicc {fitted['aicc']:.0f}"
    print(f"{label:28s} {zone:6s} {days:4d} {fit_seconds:8.2f} {forward_seconds:8.2f} "
          f"{np.nanmin(forecast):8.2f} {np.nanmax(forecast):8.2f} {int(np.isnan(forecast).sum()):3d}  {form}",
          flush=True)
    return fit_seconds


print(f"{'setting':28s} {'zone':6s} {'days':>4s} {'fit s':>8s} {'fwd s':>8s} {'fc min':>8s} {'fc max':>8s} {'nan':>3s}  form", flush=True)
for form in ("ANN", "ANA", "AZA", "AZZ"):
    for days in (28, 56, 91, 182, 364):
        timed(f"ets {form}", "DE_LU", days, AutoETS(season_length=PER_DAY, model=form))
for zone in ("FR", "SE_1"):
    timed("ets AZZ", zone, 56, AutoETS(season_length=PER_DAY, model="AZZ"))
    timed("ets AZA", zone, 56, AutoETS(season_length=PER_DAY, model="AZA"))

for zone in ("FR", "SE_1"):
    timed("arima default", zone, 28, AutoARIMA(season_length=PER_DAY))
SEARCHES = {
    "arima approximation": dict(approximation=True),
    "arima small": dict(max_p=2, max_q=2, max_P=1, max_Q=1),
    "arima small approximation": dict(max_p=2, max_q=2, max_P=1, max_Q=1, approximation=True),
}
for label, arguments in SEARCHES.items():
    for days in (28, 56, 91):
        if timed(label, "DE_LU", days, AutoARIMA(season_length=PER_DAY, **arguments)) > 300:
            print(f"{label}: a fit took more than 300 s, longer histories are not timed", flush=True)
            break
