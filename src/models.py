"""Các mô hình dự báo: baseline, hồi quy đếm (Poisson/NB), SARIMAX-Fourier, RF/XGBoost/LightGBM.

Giao diện chung: m.fit(X_train, y_train, meta_train) ; m.predict(X, meta) -> point ;
m.predict_quantiles(X, meta, qs) -> DataFrame (nếu mô hình có phân phối dự báo), ngược lại None.
`meta` chứa issue_week, target_week, y_last, h và chuỗi lịch sử cần cho baseline.
Mọi mô hình cây dự báo trên log1p(y) và lấy expm1 khi trả về (ổn định với phân phối lệch).
"""
from __future__ import annotations
import warnings
import numpy as np, pandas as pd
from scipy import stats
import statsmodels.api as sm
from sklearn.ensemble import RandomForestRegressor
from common import SEED

warnings.filterwarnings("ignore")


class Base:
    name = "base"; has_dist = False

    def fit(self, X, y, meta): return self
    def predict(self, X, meta): raise NotImplementedError
    def predict_quantiles(self, X, meta, qs): return None


# ---------------------------------------------------------------- baselines
class Naive(Base):
    name = "naive"
    def predict(self, X, meta): return meta["y_last"].values.astype(float)


class MovingAverage(Base):
    def __init__(self, w=4): self.w = w; self.name = f"ma{w}"
    def predict(self, X, meta): return X[f"cases_ma{self.w}"].values.astype(float)


class SeasonalNaive(Base):
    """Giá trị cùng tuần ISO năm trước của TUẦN ĐÍCH (52 tuần trước tuần đích)."""
    name = "seasonal_naive"
    def fit(self, X, y, meta):
        self.hist = meta["history"]; return self
    def predict(self, X, meta):
        out = []
        for tw in meta["target_week"]:
            prev = tw - pd.Timedelta(weeks=52)
            v = self.hist.get(prev, np.nan)
            out.append(v)
        return np.array(out, dtype=float)


class SeasonalMean(Base):
    """Trung bình lịch sử của cùng tuần ISO (chỉ dùng các năm đã quan sát đầy đủ trước tuần phát)."""
    name = "seasonal_mean"
    def fit(self, X, y, meta):
        self.hist = meta["history"]; return self
    def predict(self, X, meta):
        out = []
        for iw, tw in zip(meta["issue_week"], meta["target_week"]):
            vals = [v for d, v in self.hist.items() if d <= iw and d.isocalendar()[1] == tw.isocalendar()[1]]
            out.append(np.mean(vals) if vals else np.nan)
        return np.array(out, dtype=float)


# ---------------------------------------------------------------- hồi quy đếm
class CountGLM(Base):
    """Poisson hoặc Negative Binomial (NB2, alpha ước lượng bằng MLE) với log-link; có phân phối dự báo."""
    has_dist = True

    def __init__(self, family="nb", cols=None, l2=1e-4):
        self.family = family; self.cols = cols; self.l2 = l2; self.name = "negbin" if family == "nb" else "poisson"

    def _design(self, X):
        Z = X[self.cols].astype(float)
        Z = (Z - self.mu) / self.sd
        return sm.add_constant(Z.values, has_constant="add")

    def fit(self, X, y, meta):
        """Ước lượng vững: Poisson GLM (IRLS, luôn hội tụ) làm giá trị khởi tạo; NB2 bằng MLE Newton/BFGS với kiểm tra hội tụ;
        nếu MLE không hội tụ hoặc cho hệ số suy biến (tất cả ≈ 0) thì dùng GLM-NB với alpha ước lượng theo moment từ Poisson.
        Lưu `self.fit_info` để kiểm toán (converged, method, alpha, llf)."""
        Z = X[self.cols].astype(float); self.mu = Z.mean(); self.sd = Z.std().replace(0, 1)
        A = self._design(X); yv = y.values.astype(float)
        pois = sm.GLM(yv, A, family=sm.families.Poisson()).fit()
        self.fit_info = {"method": "poisson_irls", "converged": bool(pois.converged), "alpha": 0.0, "llf": float(pois.llf)}
        if self.family != "nb":
            self.beta = pois.params; self.alpha = 0.0; self.res = pois; return self
        mu_p = pois.fittedvalues
        alpha0 = float(max(np.sum((yv - mu_p) ** 2 / mu_p - 1) / max(np.sum(mu_p), 1e-9), 1e-3))  # moment estimator (Cameron–Trivedi)
        mod = sm.NegativeBinomial(yv, A, loglike_method="nb2")
        start = np.append(pois.params, alpha0)
        best = None
        for method in ("newton", "bfgs", "nm"):
            try:
                res = mod.fit(start_params=start, method=method, disp=0, maxiter=2000)
                conv = bool(res.mle_retvals.get("converged", False)); params = np.asarray(res.params)
                ok = conv and np.all(np.isfinite(params)) and params[-1] > 0 and np.abs(params[:-1]).max() > 1e-6
                if ok and (best is None or res.llf > best.llf + 1e-6):
                    best = res; self.fit_info.update(method=f"nb2_{method}", converged=True, alpha=float(params[-1]), llf=float(res.llf))
                    break
            except Exception:  # noqa: BLE001
                continue
        if best is None:  # dự phòng: GLM NB với alpha moment (IRLS, ổn định)
            glm_nb = sm.GLM(yv, A, family=sm.families.NegativeBinomial(alpha=alpha0)).fit()
            self.beta = glm_nb.params; self.alpha = alpha0; self.res = glm_nb
            self.fit_info.update(method="glm_nb_fallback", converged=bool(glm_nb.converged), alpha=alpha0, llf=float(glm_nb.llf))
        else:
            self.res = best; self.alpha = float(best.params[-1]); self.beta = np.asarray(best.params[:-1])
        return self

    def _mu(self, X):
        eta = self._design(X) @ self.beta
        return np.exp(np.clip(eta, -20, 8))

    def predict(self, X, meta): return self._mu(X)

    def predict_quantiles(self, X, meta, qs):
        mu = self._mu(X)
        if self.family == "nb" and self.alpha > 1e-8:
            n = 1.0 / self.alpha; p = n / (n + mu)
            Q = {q: stats.nbinom.ppf(q, n, p) for q in qs}
        else:
            Q = {q: stats.poisson.ppf(q, mu) for q in qs}
        return pd.DataFrame(Q, index=X.index)


# ---------------------------------------------------------------- SARIMAX với Fourier (và khí tượng trễ ≥ h)
class SarimaxFourier(Base):
    """ARIMA(p,d,q) trên log1p(y) + hồi quy Fourier (+ exog khí tượng chỉ dùng lag ≥ 8 tuần để hợp lệ cho mọi h ≤ 8).
    Một lần fit cho mỗi mốc phát, dự báo nhiều bước. Khoảng dự báo từ phân phối dự báo trên thang log."""
    has_dist = True

    def __init__(self, order=(1, 0, 1), K=2, exog_cols=None):
        self.order = order; self.K = K; self.exog_cols = exog_cols or []
        self.name = "sarimax" if self.exog_cols else "sarima_fourier"

    def fit_series(self, y_hist: pd.Series, exog_hist: pd.DataFrame | None):
        from features import fourier
        pos = pd.Series(np.arange(len(y_hist), dtype=float), index=y_hist.index)
        F = fourier(pos, self.K, "f")
        ex = F if exog_hist is None else pd.concat([F, exog_hist.reset_index(drop=True).set_index(F.index)], axis=1)
        self.n_hist = len(y_hist); self.ex_cols = list(ex.columns)
        mod = sm.tsa.SARIMAX(np.log1p(y_hist.values), exog=ex.values, order=self.order, trend="c",
                             enforce_stationarity=False, enforce_invertibility=False)
        self.res = mod.fit(disp=0, maxiter=200)
        return self

    def forecast(self, steps: int, exog_future: pd.DataFrame | None, qs=(0.025, 0.1, 0.5, 0.9, 0.975)):
        from features import fourier
        pos = pd.Series(np.arange(self.n_hist, self.n_hist + steps, dtype=float))
        F = fourier(pos, self.K, "f")
        ex = F if exog_future is None else pd.concat([F, exog_future.reset_index(drop=True)], axis=1)
        fc = self.res.get_forecast(steps=steps, exog=ex.values)
        m = fc.predicted_mean; se = np.sqrt(fc.var_pred_mean)
        point = np.expm1(m)
        Q = {q: np.clip(np.expm1(m + stats.norm.ppf(q) * se), 0, None) for q in qs}
        return point, pd.DataFrame(Q)


# ---------------------------------------------------------------- mô hình cây
class TreeModel(Base):
    def __init__(self, kind="lgbm", params=None, cols=None, seed=SEED):
        self.kind = kind; self.params = params or {}; self.cols = cols; self.seed = seed; self.name = kind

    def _make(self):
        p = dict(self.params)
        if self.kind == "rf":
            return RandomForestRegressor(n_estimators=p.get("n_estimators", 300), max_depth=p.get("max_depth", 6),
                                         min_samples_leaf=p.get("min_samples_leaf", 5), max_features=p.get("max_features", 0.5),
                                         random_state=self.seed, n_jobs=-1)
        if self.kind == "xgb":
            import xgboost as xgb
            return xgb.XGBRegressor(n_estimators=p.get("n_estimators", 300), learning_rate=p.get("learning_rate", 0.03),
                                    max_depth=p.get("max_depth", 3), subsample=p.get("subsample", 0.8), colsample_bytree=p.get("colsample_bytree", 0.7),
                                    min_child_weight=p.get("min_child_weight", 5), reg_lambda=p.get("reg_lambda", 5.0), reg_alpha=p.get("reg_alpha", 0.0),
                                    objective="reg:squarederror", random_state=self.seed, n_jobs=4, verbosity=0)
        if self.kind == "lgbm":
            import lightgbm as lgb
            return lgb.LGBMRegressor(n_estimators=p.get("n_estimators", 300), learning_rate=p.get("learning_rate", 0.03),
                                     num_leaves=p.get("num_leaves", 7), max_depth=p.get("max_depth", 3), min_child_samples=p.get("min_child_samples", 10),
                                     subsample=p.get("subsample", 0.8), subsample_freq=1, colsample_bytree=p.get("colsample_bytree", 0.7),
                                     reg_lambda=p.get("reg_lambda", 5.0), reg_alpha=p.get("reg_alpha", 0.0), random_state=self.seed,
                                     n_jobs=4, verbose=-1)
        raise ValueError(self.kind)

    def fit(self, X, y, meta):
        self.m = self._make(); self.m.fit(X[self.cols].astype(float).values, np.log1p(y.values.astype(float))); return self

    def predict(self, X, meta):
        return np.clip(np.expm1(self.m.predict(X[self.cols].astype(float).values)), 0, None)

    def feature_importance(self):
        imp = getattr(self.m, "feature_importances_", None)
        return None if imp is None else pd.Series(imp, index=self.cols).sort_values(ascending=False)


class MultiOutputRF(Base):
    """Random Forest đa đầu ra: một mô hình dự báo đồng thời h = 1..8 (dùng cho so sánh chiến lược)."""
    name = "rf_multioutput"
    def __init__(self, cols, params=None, seed=SEED): self.cols = cols; self.params = params or {}; self.seed = seed
    def fit(self, X, Y, meta):
        p = self.params
        self.m = RandomForestRegressor(n_estimators=p.get("n_estimators", 300), max_depth=p.get("max_depth", 6), min_samples_leaf=p.get("min_samples_leaf", 5),
                                       max_features=p.get("max_features", 0.5), random_state=self.seed, n_jobs=-1)
        self.m.fit(X[self.cols].astype(float).values, np.log1p(Y.values.astype(float))); return self
    def predict(self, X, meta): return np.clip(np.expm1(self.m.predict(X[self.cols].astype(float).values)), 0, None)


# ---------------------------------------------------------------- conformal
class ConformalLog:
    """Khoảng dự báo kiểu split-conformal thích nghi theo thời gian: lấy phân vị của sai số
    log1p(y) - log1p(ŷ) từ các dự báo NGOÀI MẪU đã có nhãn tại thời điểm phát (cửa sổ `window` sai số gần nhất).
    Không dùng sai số của tương lai. Trả về khoảng trên thang ca bệnh."""
    def __init__(self, window=104, min_n=20): self.window = window; self.min_n = min_n

    def intervals(self, point: float, past_resid: np.ndarray, levels=(0.8, 0.95)) -> dict:
        r = np.asarray(past_resid, dtype=float); r = r[~np.isnan(r)][-self.window:]
        out = {"n_resid": len(r)}
        lp = np.log1p(max(point, 0.0))
        for lv in levels:
            if len(r) < self.min_n:
                out[f"lo{int(lv*100)}"] = np.nan; out[f"hi{int(lv*100)}"] = np.nan; continue
            a = (1 - lv) / 2
            # hiệu chỉnh mẫu hữu hạn (Vovk): phân vị ceil((n+1)(1-a))/n
            n = len(r); kq_hi = min(1.0, np.ceil((n + 1) * (1 - a)) / n); kq_lo = max(0.0, 1 - kq_hi)
            out[f"lo{int(lv*100)}"] = float(np.expm1(lp + np.quantile(r, kq_lo)))
            out[f"hi{int(lv*100)}"] = float(np.expm1(lp + np.quantile(r, kq_hi)))
        return out
