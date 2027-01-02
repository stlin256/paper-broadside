"""用 2,000 个每小时一次的数据点真跑一次 ARIMA 和 Prophet，数一数各有几个参数、要跑多久。

pip install statsmodels==0.15.0 prophet==1.6.0
python3 real_run.py

数据是自造的，日周期加年周期加随机起伏。只用来数参数和看快慢，不用来比准不准。
"""
import logging
import time
import warnings

import numpy as np
import pandas as pd
from prophet import Prophet
from statsmodels.tsa.arima.model import ARIMA

warnings.filterwarnings("ignore")
logging.disable(logging.CRITICAL)

n = 2000
hour = np.arange(n)
noise = np.cumsum(np.random.default_rng(0).normal(0, 0.2, n))
y = 15 + 8 * np.sin(2 * np.pi * hour / 24) + 5 * np.sin(2 * np.pi * hour / 8766) + noise

for order in ((1, 1, 1), (5, 1, 5), (10, 1, 10)):
    start = time.time()
    fitted = ARIMA(y, order=order).fit()
    print(f"ARIMA{order}  参数 {len(fitted.params)} 个，训练 {time.time() - start:.2f} 秒")

frame = pd.DataFrame({"ds": pd.date_range("2020-01-01", periods=n, freq="h"), "y": y})
start = time.time()
model = Prophet().fit(frame)
count = sum(np.asarray(model.params[k][0]).size for k in ("k", "m", "delta", "beta", "sigma_obs"))
print(f"Prophet 默认设置  参数 {count} 个，训练 {time.time() - start:.2f} 秒")
