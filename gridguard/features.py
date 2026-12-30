"""Feature library shared by the batch layer (Spark mapInPandas) and the speed layer.

Both layers call `compute()` on the same input: a matrix of daily kWh, one row per
customer, WINDOW columns ending on the scoring day, NaN for a missing reading.
Keeping one implementation is what makes batch and speed scores comparable (Lambda).
"""
import warnings

import numpy as np

from .config import SERIES_DAYS, WINDOW

SHORT = [
    "mean_kwh", "drop_90d", "drop_yoy", "zero_days_30d", "max_zero_run", "cv_30d", "cv_365",
    "flat_share", "missing_ratio", "trend_60d", "min_month_ratio", "peak_ratio", "gap_district",
]
# Whole-history profile: heavy to compute, it moves slowly, so only the batch layer computes it
# (gold.features) and the speed layer reuses the latest batch values (Lambda: batch precomputes, speed adds the recent).
LONG = [
    "hist_missing", "hist_zero", "hist_mean", "hist_std", "hist_q10", "hist_q50", "hist_q90", "hist_first_valid",
    "hist_weekly_cv", "hist_weekly_min", "hist_month_cv", "hist_month_min", "hist_big_drops", "hist_yoy_ratio",
]
FEATURES = SHORT + LONG


def _longest_run(mask: np.ndarray):
    """Per row: (start, length) of the longest run of True."""
    n, w = mask.shape
    best_len = np.zeros(n, int)
    best_end = np.zeros(n, int)
    cur = np.zeros(n, int)
    for t in range(w):
        cur = np.where(mask[:, t], cur + 1, 0)
        better = cur > best_len
        best_len = np.where(better, cur, best_len)
        best_end = np.where(better, t, best_end)
    return best_end - best_len + 1, best_len


def compute(X: np.ndarray, district: np.ndarray | None = None) -> dict[str, np.ndarray]:
    X = np.asarray(X, float)
    assert X.ndim == 2 and X.shape[1] == WINDOW, X.shape
    with warnings.catch_warnings(), np.errstate(all="ignore"):
        warnings.simplefilter("ignore", RuntimeWarning)
        mean = np.nanmean(X, 1)
        m30 = np.nanmean(X[:, -30:], 1)
        m_prev90 = np.nanmean(X[:, -120:-30], 1)
        m_last90 = np.nanmean(X[:, -90:], 1)
        m_first90 = np.nanmean(X[:, :90], 1)
        months = np.nanmean(X[:, -360:].reshape(len(X), 12, 30), 2)
        t = np.arange(60) - 29.5
        last60 = X[:, -60:]
        filled = np.where(np.isnan(last60), m30[:, None], last60)
        slope = (filled * t).sum(1) / (t * t).sum()
        diffs = np.abs(np.diff(X[:, -SERIES_DAYS:], axis=1))
        flat = (diffs < 0.01 * np.maximum(mean[:, None], 0.1)) & (X[:, -SERIES_DAYS + 1:] > 0)
        f = {
            "mean_kwh": mean,
            "drop_90d": 1 - m30 / m_prev90,
            "drop_yoy": 1 - m_last90 / m_first90,
            "zero_days_30d": (X[:, -30:] == 0).sum(1).astype(float),
            "max_zero_run": _longest_run(X[:, -SERIES_DAYS:] == 0)[1].astype(float),
            "cv_30d": np.nanstd(X[:, -30:], 1) / m30,
            "cv_365": np.nanstd(X, 1) / mean,
            "flat_share": flat.mean(1),
            "missing_ratio": np.isnan(X).mean(1),
            "trend_60d": slope / np.maximum(m30, 0.1),
            "min_month_ratio": np.nanmin(months, 1) / np.nanmax(months, 1),
            "peak_ratio": np.nanmax(X, 1) / mean,
        }
        gap = np.zeros(len(X))
        if district is not None:
            for d in np.unique(district):
                idx = district == d
                med = np.nanmedian(mean[idx])
                gap[idx] = mean[idx] / med - 1 if med > 0 else 0
        f["gap_district"] = gap
    # Undefined ratios (no reading at all) are neutral, not "perfectly flat".
    for k in ("cv_30d", "cv_365", "min_month_ratio"):
        f[k] = np.where(np.isnan(f[k]), 1.0, f[k])
    for k, v in f.items():
        f[k] = np.clip(np.nan_to_num(v, nan=0.0, posinf=0.0, neginf=0.0), -5, 50)
    return f


def history(H: np.ndarray) -> dict[str, np.ndarray]:
    """Profile over the whole history (columns = every day since the first SGCC day, NaN if missing)."""
    H = np.asarray(H, np.float32)
    n, w = H.shape
    with warnings.catch_warnings(), np.errstate(all="ignore"):
        warnings.simplefilter("ignore", RuntimeWarning)
        mean = np.nanmean(H, 1)
        q10, q50, q90 = np.nanpercentile(H, [10, 50, 90], axis=1)
        weeks = np.nan_to_num(H[:, -364:]).reshape(n, 52, 7).sum(2)
        m = (w // 30) * 30
        months = np.nanmean(H[:, -m:].reshape(n, -1, 30), 2)
        years = [np.nanmean(H[:, max(0, w - (k + 1) * 365):w - k * 365], 1) for k in range(max(1, w // 365))]
        f = {
            "hist_missing": np.isnan(H).mean(1),
            "hist_zero": (H == 0).mean(1),
            "hist_mean": mean,
            "hist_std": np.nanstd(H, 1),
            "hist_q10": q10, "hist_q50": q50, "hist_q90": q90,
            "hist_first_valid": np.argmax(~np.isnan(H), 1).astype(float),
            "hist_weekly_cv": weeks.std(1) / (weeks.mean(1) + 1e-6),
            "hist_weekly_min": weeks.min(1) / (weeks.max(1) + 1e-6),
            "hist_month_cv": np.nanstd(months, 1) / (np.nanmean(months, 1) + 1e-6),
            "hist_month_min": np.nanmin(months, 1) / (np.nanmax(months, 1) + 1e-6),
            "hist_big_drops": (np.diff(np.nan_to_num(H), axis=1) < -0.5 * mean[:, None]).sum(1).astype(float),
            "hist_yoy_ratio": years[0] / (years[-1] + 1e-6),
        }
    for k in ("hist_month_min", "hist_yoy_ratio"):  # undefined without readings: neutral
        f[k] = np.where(np.isnan(f[k]) | (years[-1] <= 0) if k == "hist_yoy_ratio" else np.isnan(f[k]), 1.0, f[k])
    return {k: np.clip(np.nan_to_num(np.asarray(v, float), nan=0.0, posinf=0.0, neginf=0.0), -5, 2000) for k, v in f.items()}


def anomalies(S: np.ndarray):
    """Locate the most suspicious segment in each row of the last SERIES_DAYS days.

    Returns arrays kind, start, duration, magnitude, the exact span the customer's
    file draws: a silent meter ("muet"), a run of zeros, a flat stretch, or a drop
    (abrupt "rupture" or gradual "chute").
    """
    S = np.asarray(S, float)[:, -SERIES_DAYS:]
    n, w = S.shape
    kind = np.full(n, "chute", dtype=object)
    start = np.zeros(n, int)
    dur = np.zeros(n, int)
    mag = np.zeros(n)
    with warnings.catch_warnings(), np.errstate(all="ignore"):
        warnings.simplefilter("ignore", RuntimeWarning)
        overall = np.nanmean(S, 1)
        # Best drop point: mean of the 60 days before vs everything after.
        v = np.nan_to_num(S)
        c = ~np.isnan(S)
        cs = np.concatenate([np.zeros((n, 1)), v.cumsum(1)], 1)
        cc = np.concatenate([np.zeros((n, 1)), c.cumsum(1)], 1)
        best_drop = np.full(n, -np.inf)
        best_t = np.zeros(n, int)
        for t in range(20, w - 7):
            a = max(0, t - 60)
            before = (cs[:, t] - cs[:, a]) / np.maximum(cc[:, t] - cc[:, a], 1)
            after = (cs[:, w] - cs[:, t]) / np.maximum(cc[:, w] - cc[:, t], 1)
            drop = 1 - after / np.maximum(before, 1e-6)
            better = drop > best_drop
            best_drop = np.where(better, drop, best_drop)
            best_t = np.where(better, t, best_t)
        week_after = np.array([np.nanmean(S[i, best_t[i]:best_t[i] + 7]) for i in range(n)])
        before_mean = np.array([np.nanmean(S[i, max(0, best_t[i] - 60):best_t[i]]) for i in range(n)])
        zs, zl = _longest_run(S == 0)
        roll_cv = np.full((n, w), np.inf)
        for t in range(13, w):
            win = S[:, t - 13:t + 1]
            roll_cv[:, t] = np.nanstd(win, 1) / np.maximum(np.nanmean(win, 1), 1e-6)
        fs, fl = _longest_run((roll_cv < 0.03) & (S > 0))
        lo_mean = np.full(n, np.inf)
        lo_t = np.zeros(n, int)
        for t in range(0, w - 21):
            m = np.nanmean(S[:, t:t + 21], 1)
            better = m < lo_mean
            lo_mean = np.where(better, m, lo_mean)
            lo_t = np.where(better, t, lo_t)

    ns, nl = _longest_run(np.isnan(S))
    for i in range(n):
        if nl[i] >= 30 and nl[i] >= zl[i]:  # silent meter: no reading at all for a month or more
            kind[i], start[i], dur[i], mag[i] = "muet", ns[i], nl[i], 1.0
        elif zl[i] >= 5:
            kind[i], start[i], dur[i], mag[i] = "zeros", zs[i], zl[i], 1.0
        elif fl[i] >= 14:
            s0 = max(0, fs[i] - 13)
            kind[i], start[i], dur[i] = "plate", s0, fl[i] + 13
            mag[i] = 1 - np.nanmean(S[i, s0:s0 + dur[i]]) / max(overall[i], 1e-6)
        elif best_drop[i] >= 0.25:
            abrupt = week_after[i] < before_mean[i] * (1 - 0.7 * best_drop[i])
            kind[i] = "rupture" if abrupt else "chute"
            start[i], dur[i], mag[i] = best_t[i], w - best_t[i], best_drop[i]
        else:
            start[i], dur[i] = lo_t[i], 21
            mag[i] = 1 - lo_mean[i] / max(overall[i], 1e-6)
    dur = np.minimum(dur, w - start)
    mag = np.clip(np.nan_to_num(mag), 0, 1)
    return kind, start, dur, mag


def _pct(x):
    return f"{round(abs(x) * 100)} %"


# (feature, how suspicious a value is in 0..1, French label for the inspector)
_REASONS = [
    ("zero_days_30d", lambda v: min(1, v / 15), lambda v: f"{int(v)} jours à zéro sur les 30 derniers"),
    ("max_zero_run", lambda v: min(1, v / 20), lambda v: f"{int(v)} jours consécutifs à zéro"),
    ("drop_90d", lambda v: np.clip(v / 0.7, 0, 1), lambda v: f"Chute de {_pct(v)} par rapport aux 90 jours précédents"),
    ("drop_yoy", lambda v: np.clip(v / 0.7, 0, 1), lambda v: f"Baisse de {_pct(v)} par rapport à l'an dernier"),
    ("cv_30d", lambda v: np.clip((0.15 - v) / 0.15, 0, 1), lambda v: f"Consommation anormalement constante (variation {_pct(v)})"),
    ("flat_share", lambda v: np.clip(v / 0.4, 0, 1), lambda v: f"{_pct(v)} des jours à consommation identique"),
    ("gap_district", lambda v: np.clip(-v / 0.7, 0, 1), lambda v: f"Consomme {_pct(v)} de moins que la médiane du quartier"),
    ("trend_60d", lambda v: np.clip(-v / 0.02, 0, 1), lambda v: "Tendance baissière sur 60 jours"),
    ("min_month_ratio", lambda v: np.clip((0.6 - v) / 0.6, 0, 1), lambda v: f"Mois le plus bas à {_pct(v)} du mois le plus haut"),
    ("missing_ratio", lambda v: np.clip(v / 0.3, 0, 1), lambda v: f"{_pct(v)} de relevés manquants"),
    ("cv_365", lambda v: np.clip((v - 0.8) / 1.5, 0, 1), lambda v: "Consommation très irrégulière sur un an"),
    ("peak_ratio", lambda v: np.clip((v - 4) / 10, 0, 1), lambda v: "Pics de consommation isolés"),
    ("hist_missing", lambda v: np.clip(v / 0.3, 0, 1), lambda v: f"{_pct(v)} de relevés manquants depuis le début du contrat"),
    ("hist_zero", lambda v: np.clip(v / 0.2, 0, 1), lambda v: f"{_pct(v)} de jours à zéro depuis le début du contrat"),
    ("hist_month_min", lambda v: np.clip((0.4 - v) / 0.4, 0, 1), lambda v: f"Mois le plus bas de l'historique à {_pct(v)} du plus haut"),
    ("hist_big_drops", lambda v: np.clip(v / 40, 0, 1), lambda v: f"{int(v)} chutes brutales d'un jour à l'autre"),
    ("hist_yoy_ratio", lambda v: np.clip((1 - v) / 0.6, 0, 1), lambda v: f"Consommation annuelle en baisse de {_pct(1 - v)}"),
    ("hist_weekly_min", lambda v: np.clip((0.3 - v) / 0.3, 0, 1), lambda v: "Semaines quasi vides dans l'année"),
]


def reasons(row: dict, importance: dict[str, float], score: float, k: int = 3):
    """Top-k readable reasons. Contribution = model importance x how abnormal the value is,
    rescaled so the bars add up to the score. They explain a score, they prove nothing."""
    contrib = []
    for name, badness, label in _REASONS:
        c = importance.get(name, 0.0) * float(badness(row[name]))
        if c > 0:
            contrib.append((c, label(row[name])))
    contrib.sort(reverse=True)
    top = contrib[:k] or [(1.0, "Profil de consommation atypique")]
    total = sum(c for c, _ in top)
    return [{"label": lbl, "weight": round(score * c / total, 2)} for c, lbl in top]


if __name__ == "__main__":  # self-check on synthetic rows
    rng = np.random.default_rng(0)
    base = 8 + rng.normal(0, 1, (4, WINDOW))
    base[1, -12:] = 0  # zeros
    base[2, -70:] *= 0.3  # abrupt drop
    base[3, -40:] = 5.0  # flat
    base[0, 5] = np.nan
    f = compute(base, np.array([0, 0, 0, 0]))
    assert f["zero_days_30d"][1] == 12 and f["max_zero_run"][1] == 12
    assert f["drop_90d"][2] > 0.5 and f["cv_30d"][3] < 0.01
    k, s, d, m = anomalies(base)
    assert (k[1], s[1], d[1]) == ("zeros", SERIES_DAYS - 12, 12), (k[1], s[1], d[1])
    assert k[2] == "rupture" and abs(s[2] - (SERIES_DAYS - 70)) <= 2, (k[2], s[2])
    assert k[3] == "plate", k[3]
    silent = base.copy()
    silent[0, -45:] = np.nan
    assert anomalies(silent)[0][0] == "muet"
    h = history(np.concatenate([np.full((4, 30), np.nan), base], 1))
    assert abs(h["hist_missing"][0] - 31 / (WINDOW + 30)) < 1e-6 and h["hist_first_valid"][1] == 30
    f.update(h)
    r = reasons({n: f[n][1] for n in FEATURES}, {n: 1 / len(FEATURES) for n in FEATURES}, 0.9)
    assert any("zéro" in x["label"] for x in r) and abs(sum(x["weight"] for x in r) - 0.9) < 0.02
    print("features ok", r)
