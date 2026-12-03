"""노트북들이 함께 쓰는 함수: 경로, 기간 나누기, 자료 만들기·읽기, 손실함수, DM 검정.

예측값 규칙: 예측 표의 인덱스는 '맞히려는 날짜 t'이고, 값은 t-1일 종가까지의 정보로 만든
t일 분산 예측(%², 수익률 × 100 기준)이다.
"""

import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

# 시장 선택: 노트북 첫 셀에서 os.environ["MARKET"]을 정한 뒤 import한다. 기본은 KOSPI.
# KOSPI는 처음 만든 경로를 그대로 쓰고, 다른 시장은 data/processed/<시장>/, results/<시장>/에 따로 저장한다.
MARKETS = {"kospi": "KOSPI", "ndx": "NASDAQ-100", "spx": "S&P 500"}
MARKET = os.environ.get("MARKET", "kospi")
MARKET_NAME = MARKETS[MARKET]
if MARKET == "kospi":
    PROC = ROOT / "data" / "processed"
    TABLES = ROOT / "results" / "tables"
    FIGS = ROOT / "results" / "figures"
else:
    PROC = ROOT / "data" / "processed" / MARKET
    TABLES = ROOT / "results" / MARKET / "tables"
    FIGS = ROOT / "results" / MARKET / "figures"
DATA_FILE = PROC / f"{MARKET}.csv"

# docs/plan.md "기간 나누기"
PERIODS = {
    "train": ("1997-01-01", "2021-12-31"),
    "tune": ("2022-01-01", "2024-12-31"),
    "test": ("2025-01-01", "2026-11-30"),
}
NAVER_START = "2014-09-11"  # 이 날부터 네이버, 그 전은 Yahoo (data/raw/SOURCES.md)


def period_of(dates: pd.DatetimeIndex) -> np.ndarray:
    out = np.full(len(dates), "", dtype=object)
    for name, (a, b) in PERIODS.items():
        out[(dates >= a) & (dates <= b)] = name
    return out


def build_dataset() -> tuple[pd.DataFrame, float]:
    """raw 파일에서 수익률·Parkinson 분산·배율 조정 정답값을 만든다.
    KOSPI는 Yahoo(~2014-09-10)와 네이버(2014-09-11~)를 이어 붙이고, 미국 지수는 Yahoo 하나만 쓴다(src/collect_us.py).

    반환: (자료, c). c = 학습 구간 mean(r²) / mean(Parkinson).
    """
    if MARKET == "kospi":
        y = pd.read_csv(RAW / "kospi_yahoo.csv", parse_dates=["date"])
        n = pd.read_csv(RAW / "kospi_naver.csv", parse_dates=["date"])
        y["source"], n["source"] = "yahoo", "naver"
        df = pd.concat([y[y.date < NAVER_START], n[n.date >= NAVER_START]])
    else:
        df = pd.read_csv(RAW / f"{MARKET}_yahoo.csv", parse_dates=["date"])
        df["source"] = "yahoo"
    df = df.sort_values("date").set_index("date")

    df["ret"] = 100 * np.log(df.close).diff()  # 로그 종가 수익률, %
    df["r2"] = df.ret**2
    df["pk_raw"] = (100 * np.log(df.high / df.low)) ** 2 / (4 * np.log(2))  # Parkinson, %²
    df = df.dropna(subset=["ret"])  # 첫날은 수익률이 없다
    df["period"] = period_of(df.index)

    tr = df.period == "train"
    c = df.loc[tr, "r2"].mean() / df.loc[tr, "pk_raw"].mean()
    df["pk"] = c * df.pk_raw  # 정답값: 종가 수익률 분산 수준으로 맞춘 Parkinson
    return df, c


def load_dataset() -> pd.DataFrame:
    return pd.read_csv(DATA_FILE, parse_dates=["date"], index_col="date")


# ---------------------------------------------------------------- 손실함수

def mse(actual, fc):
    return (np.asarray(actual) - np.asarray(fc)) ** 2


def qlike(actual, fc):
    """QLIKE = a/f − ln(a/f) − 1. 0 이상이고, 완벽히 맞히면 0. a > 0 이어야 한다."""
    x = np.asarray(actual) / np.asarray(fc)
    return x - np.log(x) - 1


def loss_table(fc: pd.DataFrame, df: pd.DataFrame, targets=("pk", "r2")) -> pd.DataFrame:
    """fc의 각 열(모형)에 대해 정답값별 평균 MSE·QLIKE. fc와 df는 날짜로 맞춘다."""
    rows = {}
    for col in fc.columns:
        f = fc[col].dropna()
        row = {"n": len(f)}
        for t in targets:
            a = df.loc[f.index, t]
            ok = a > 0  # r²가 정확히 0인 날은 QLIKE를 못 구한다
            row[f"QLIKE_{t}"] = qlike(a[ok], f[ok]).mean()
            row[f"MSE_{t}"] = mse(a, f).mean()
        rows[col] = row
    return pd.DataFrame(rows).T


# ---------------------------------------------------------------- Diebold-Mariano

def dm_test(loss_a, loss_b, h: int = 1) -> tuple[float, float]:
    """Diebold-Mariano 검정 (Harvey-Leybourne-Newbold 소표본 보정, Newey-West 분산).

    d = loss_a − loss_b. 통계량이 음수면 a의 손실이 더 작다(a가 낫다).
    변동성 손실은 자기상관이 강해서 h-1 대신 T^(1/3) 시차까지 Newey-West로 잡는다.
    반환: (통계량, 양측 p값). p값은 t(T-1) 분포 기준.
    """
    d = np.asarray(loss_a) - np.asarray(loss_b)
    d = d[~np.isnan(d)]
    T = len(d)
    lags = max(h - 1, int(np.floor(T ** (1 / 3))))
    dc = d - d.mean()
    gamma = [dc @ dc / T] + [dc[k:] @ dc[:-k] / T for k in range(1, lags + 1)]
    lrv = gamma[0] + 2 * sum((1 - k / (lags + 1)) * gamma[k] for k in range(1, lags + 1))
    stat = d.mean() / np.sqrt(lrv / T)
    stat *= np.sqrt((T + 1 - 2 * h + h * (h - 1) / T) / T)  # HLN 보정
    p = 2 * stats.t.sf(abs(stat), df=T - 1)
    return float(stat), float(p)


def dm_table(fc: pd.DataFrame, df: pd.DataFrame, ref: str, target: str = "pk", loss=qlike) -> pd.DataFrame:
    """각 모형 vs 기준(ref) DM 검정. 음수 통계량 = 그 모형이 기준보다 낫다."""
    common = fc.dropna().index
    a = df.loc[common, target]
    ok = a > 0
    la = {c: loss(a[ok], fc.loc[common, c][ok]) for c in fc.columns}
    rows = {}
    for c in fc.columns:
        if c == ref:
            continue
        s, p = dm_test(la[c], la[ref])
        rows[c] = {"DM": s, "p": p, "loss_diff": float(np.mean(la[c] - la[ref]))}
    return pd.DataFrame(rows).T


# ---------------------------------------------------------------- GARCH

def garch_fixed(ret: pd.Series, fit_end, dates, fit_start=None, **spec) -> tuple[pd.Series, object]:
    """고정 모수 방식 (주 결과, 2026-12-02 결정).

    fit_start~fit_end의 수익률로 모수를 한 번 추정해 고정하고(fit_start=None이면 1997년부터), 그 식에 매일 어제까지의 수익률을 넣어
    dates의 각 날 분산을 1일 앞 예측한다. 제로샷 파운데이션 모델(가중치 고정 + 입력만 갱신)과 같은 조건이다.
    반환: (예측, 추정 결과)
    """
    from arch import arch_model

    dates = pd.DatetimeIndex(dates)
    assert dates[0] > pd.Timestamp(fit_end), "예측일은 추정 끝 이후여야 한다"
    fit = arch_model(ret.loc[fit_start:fit_end], mean="Constant", **spec).fit(disp="off")
    res = arch_model(ret.loc[: dates[-1]], mean="Constant", **spec).fix(fit.params.values)
    origin = ret.index[ret.index.get_indexer(dates) - 1]  # t의 예측은 t-1일 종가 기준
    f = res.forecast(horizon=1, start=origin[0], reindex=False).variance["h.1"]
    f = f.loc[origin]
    f.index = dates
    return f.rename("garch"), fit


def garch_walk_forward(ret: pd.Series, dates, **spec) -> pd.Series:
    """매일 재추정 방식 (비교용). dates의 각 날 t에 대해 t-1일까지의 수익률 전부(1997년부터 늘어나는 창)로 모형을 다시 맞추고
    t일 분산을 1일 앞 예측한다. spec은 arch_model 인자(vol, p, o, q, dist 등).
    직전 날 추정치를 시작값으로 써서 빠르게 맞춘다.
    """
    from arch import arch_model

    out, prev = {}, None
    pos = ret.index.get_indexer(pd.DatetimeIndex(dates))
    assert (pos > 0).all(), "예측일은 수익률 자료 안에 있어야 한다"
    for t, i in zip(dates, pos):
        hist = ret.iloc[:i]  # t-1일까지
        assert hist.index[-1] < t
        m = arch_model(hist, mean="Constant", **spec)
        res = m.fit(disp="off", starting_values=prev)
        if res.convergence_flag != 0:  # 시작값 때문에 실패하면 기본 시작값으로 다시
            res = m.fit(disp="off")
        prev = res.params.values
        out[t] = res.forecast(horizon=1, reindex=False).variance.iloc[-1, 0]
    return pd.Series(out, name="garch")


# ---------------------------------------------------------------- VaR

def var_from_variance(var_fc, p: float, dist: str = "normal", nu: float | None = None):
    """1일 VaR(%, 양수 = 손실 크기). 분산 예측 σ²와 표준화 분포의 p 분위수로 만든다. 평균 수익률은 0으로 둔다.
    dist="t"면 분산이 1이 되도록 표준화한 Student-t(자유도 nu)를 쓴다.
    """
    if dist == "normal":
        q = stats.norm.ppf(p)
    else:
        q = stats.t.ppf(p, nu) * np.sqrt((nu - 2) / nu)
    return -np.sqrt(np.asarray(var_fc)) * q


def _bern_ll(x, n, pi):
    from scipy.special import xlogy
    return xlogy(n - x, 1 - pi) + xlogy(x, pi)


def kupiec(hits, p: float) -> tuple[int, float, float]:
    """Kupiec(1995) 무조건부 적중률 검정. 반환: (초과 횟수, 초과 비율, p값). H0: 초과 비율 = p."""
    h = np.asarray(hits, dtype=int)
    T, x = len(h), int(h.sum())
    lr = -2 * (_bern_ll(x, T, p) - _bern_ll(x, T, x / T))
    return x, x / T, float(stats.chi2.sf(lr, 1))


def christoffersen(hits) -> float:
    """Christoffersen(1998) 독립성 검정 p값. H0: 오늘 초과 여부가 어제 초과 여부와 무관(초과가 몰려 나오지 않음)."""
    h = np.asarray(hits, dtype=int)
    a, b = h[:-1], h[1:]
    n00, n01 = int(((a == 0) & (b == 0)).sum()), int(((a == 0) & (b == 1)).sum())
    n10, n11 = int(((a == 1) & (b == 0)).sum()), int(((a == 1) & (b == 1)).sum())
    pi = (n01 + n11) / len(b)
    pi0 = n01 / max(n00 + n01, 1)
    pi1 = n11 / max(n10 + n11, 1)
    ll0 = _bern_ll(n01 + n11, len(b), pi)
    ll1 = _bern_ll(n01, n00 + n01, pi0) + _bern_ll(n11, n10 + n11, pi1)
    return float(stats.chi2.sf(-2 * (ll0 - ll1), 1))


# ---------------------------------------------------------------- 그림

def setup_plot():
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    # 글꼴 캐시에 한글 글꼴이 없을 수 있어 시스템 글꼴에서 직접 등록한다
    for f in font_manager.findSystemFonts():
        if any(k in f for k in ["Nanum", "AppleGothic", "AppleSDGothic", "malgun"]):
            try:
                font_manager.fontManager.addfont(f)
            except Exception:
                pass
    have = {f.name for f in font_manager.fontManager.ttflist}
    for name in ["NanumGothic", "NanumBarunGothic", "AppleGothic", "Apple SD Gothic Neo", "Malgun Gothic"]:
        if name in have:
            plt.rcParams["font.family"] = [name, "DejaVu Sans"]  # 한글 글꼴에 없는 기호는 DejaVu로
            break
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = 110


def logy(ax):
    """y축 로그 눈금을 0.1, 1, 10처럼 표시 (한글 글꼴에 수학 기호 '−'가 없어 10⁻¹ 표기가 깨진다)."""
    from matplotlib.ticker import FuncFormatter, NullFormatter

    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_minor_formatter(NullFormatter())
