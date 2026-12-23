"""Checks of forward on train days: same window as fit, shifted windows, season 96. Writes nothing."""
import numpy as np
from statsforecast.models import MSTL, AutoARIMA, AutoETS

from epf.config import load_config
from epf.data.splits import load_train
from epf.data.validate import HOURLY, QUARTER_HOUR

config = load_config()
price = load_train(config, HOURLY, "DE_LU")["price"].to_numpy()
size = 56 * 24
window = price[-size - 48:-48]
models = {
    "ets AZA": AutoETS(season_length=24, model="AZA"),
    "mstl": MSTL(season_length=[24, 168], trend_forecaster=AutoETS(model="AZN")),
    "arima small": AutoARIMA(season_length=24, max_p=2, max_q=2, max_P=1, max_Q=1),
}
print("1. forward on the fit window against predict, and forward on later windows (largest absolute difference)")
print(f"{'model':12s} {'fwd=predict':>12s} {'refit=fit':>10s} {'+24 h vs +25 h, shifted back':>30s} {'+24 h same start':>17s}")
for name, model in models.items():
    model.fit(window)
    predicted = model.predict(h=24)["mean"]
    same = model.forward(window, h=24)["mean"]
    again = type(model)(**{k: v for k, v in model.__dict__.items() if k in ("season_length", "model", "max_p", "max_q", "max_P", "max_Q", "trend_forecaster")})
    again.fit(window)
    refit = again.predict(h=24)["mean"]
    # Window moved by one day (24 steps) and by 25 steps. Both end at the same last price when
    # the 25-step window is compared one position later, so only the start phase differs.
    day_later = model.forward(price[-size - 24:-24], h=24)["mean"]            # start + 24, end + 24
    longer = model.forward(price[-size - 25:-24], h=24)["mean"]               # start + 23, end + 24
    grown = model.forward(price[-size - 48:-24], h=24)["mean"]                # same start, end + 24
    print(f"{name:12s} {np.abs(same - predicted).max():12.2e} {np.abs(refit - predicted).max():10.2e} "
          f"{np.abs(day_later - longer).max():30.4f} {np.abs(day_later - grown).max():17.4f}")

print("\n2. ETS with a season of 96 on the 15-minute prices, 28 train days")
quarter = load_train(config, QUARTER_HOUR, "DE_LU")["price"].to_numpy()[-28 * 96:]
for form in ("ANA", "AZA", "AZZ"):
    try:
        model = AutoETS(season_length=96, model=form).fit(quarter)
        forecast = model.predict(h=96)["mean"]
        print(f"{form}: {model.model_['method']}, forecast min {forecast.min():.2f} max {forecast.max():.2f}, "
              f"distinct values {len(np.unique(np.round(forecast, 6)))}")
    except Exception as error:
        print(f"{form}: FAILED {type(error).__name__}: {error}")
