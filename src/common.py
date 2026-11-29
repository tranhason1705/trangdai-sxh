"""Tiện ích chung: cấu hình, đường dẫn, seed, nạp bảng tuần."""
from __future__ import annotations
import logging, random, sys
from pathlib import Path
import numpy as np, pandas as pd, yaml

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "configs/config.yaml").read_text(encoding="utf-8"))
PROC = ROOT / "data/processed"; RES = ROOT / "results"; MODELS = ROOT / "models"
for d in (RES / "metrics", RES / "forecasts", RES / "figures", MODELS, ROOT / "logs"):
    d.mkdir(parents=True, exist_ok=True)
SEED = int(CFG["seed"])
HORIZONS = list(CFG["forecast"]["horizons"])


def set_seed(seed: int = SEED) -> None:
    random.seed(seed); np.random.seed(seed)


def get_logger(name: str) -> logging.Logger:
    log = logging.getLogger(name)
    if not log.handlers:
        log.setLevel(logging.INFO)
        fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        for h in (logging.StreamHandler(sys.stdout), logging.FileHandler(ROOT / "logs" / f"{name}.log", encoding="utf-8")):
            h.setFormatter(fmt); log.addHandler(h)
    return log


def load_master() -> pd.DataFrame:
    df = pd.read_csv(PROC / "weekly_master.csv", parse_dates=["week_start"])
    df = df.sort_values("week_start").reset_index(drop=True)
    assert (df.week_start.diff().dropna() == pd.Timedelta(days=7)).all(), "chuỗi tuần không liên tục"
    # Tuần chưa hoàn chỉnh (thiếu ngày) không được dùng làm nhãn hay đặc trưng -> NaN (phát hiện bởi audit_leakage test 3)
    for c in ("weekly_cases_raw", "weekly_cases_deduplicated", "weekly_severe"):
        df.loc[~df.week_complete.astype(bool), c] = np.nan
    return df


def week_start_of(d) -> pd.Timestamp:
    d = pd.Timestamp(d).normalize(); return d - pd.Timedelta(days=d.weekday())
