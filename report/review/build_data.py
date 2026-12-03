"""검토용 HTML에 넣을 데이터를 results/·data/processed/에서 모은다.

실행: uv run python report/review/build_data.py [kospi|ndx|spx]   (기본 kospi)
출력: report/review/data.json(KOSPI), data_<시장>.json(그 밖)
대표 GARCH·대표 파운데이션 모델·앙상블 가중치·VaR 분포는 04_decisions.csv에서 읽는다.
"""
import json, os, sys
from pathlib import Path
import numpy as np, pandas as pd

MKT = sys.argv[1] if len(sys.argv) > 1 else "kospi"
os.environ["MARKET"] = MKT
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "notebooks"))
from common import load_dataset, var_from_variance, TABLES as T, PROC as P, MARKET_NAME, PERIODS  # noqa: E402

df = load_dataset()
ann = lambda v: np.sqrt(252 * v)  # 일 분산(%²) → 연율 변동성(%)

dec = pd.read_csv(T / "04_decisions.csv", index_col=0)["값"]
G, F, W, D = dec["A. 대표 GARCH"], dec["B. 대표 파운데이션 모델"], float(dec["C. 앙상블 가중치 w*(GARCH 몫)"]), dec["D. VaR 분포"]
ENS = f"앙상블(w={W})"

GBASE = {"GARCH-N": ("GARCH", "GARCH"), "GARCH-t": ("GARCH-t", "GARCH-t"), "GJR-N": ("GJR-GARCH", "GJR"), "GJR-t": ("GJR-GARCH-t", "GJR-t")}
def gwin(k):
    return k[k.find("[") + 1:-2] if "[" in k else None  # "5" / "10" / None
def gname(k):
    w = gwin(k)
    return GBASE[k.split("[")[0]][0] + (f" (최근 {w}년)" if w else "")
fshort = lambda k: k.replace("(0shot)", "")

MODELS = {"RW": ("Random Walk", "base"), "MA5": ("5일 이동평균", "base"), "MA20": ("20일 이동평균", "base"),
          "GARCH-N": ("GARCH", "fin"), G: (gname(G), "fin"),
          "Chronos-T5(0shot)": ("Chronos-T5 (1세대)", "ai"), "Chronos-Bolt(0shot)": ("Chronos-Bolt", "ai"),
          "Chronos-2(0shot)": ("Chronos-2", "ai"), "TimesFM-2.5(0shot)": ("TimesFM-2.5", "ai"),
          ENS: (f"앙상블 ({GBASE[G.split('[')[0]][1]}+{fshort(F)})", "ens")}

tune = pd.read_csv(T / "04_main_tune.csv", index_col=0)
test = pd.read_csv(T / "05_main_test.csv", index_col=0)
rob = pd.read_csv(T / "05_main_robust.csv", index_col=0)
dm = pd.read_csv(T / "05_dm_test.csv", index_col=0, header=[0, 1])
dmr = pd.read_csv(T / "05_dm_robust.csv", index_col=0, header=[0, 1])
dmt = pd.read_csv(T / "04_dm_tune.csv", index_col=0, header=[0, 1])
vt, vtu = pd.read_csv(T / "05_var_test.csv"), pd.read_csv(T / "04_var_tune.csv")
vtu = vtu[vtu["분포"] == D]
reg = pd.read_csv(T / "05_regime_test.csv", index_col=0)

def pget(tab, row, col):
    try:
        v = tab.loc[row, (col, "p")]
        return None if pd.isna(v) else float(v)
    except KeyError:
        return None

models = []
for k, (name, fam) in MODELS.items():
    vr = lambda t, p: t[(t["모형"] == k) & (t["p"] == p)].iloc[0]
    m = {"key": k, "name": name, "fam": fam,
         "tune": float(tune.loc[k, "QLIKE_pk"]), "test": float(test.loc[k, "QLIKE_pk"]), "robust": float(rob.loc[k, "QLIKE_pk"]),
         "tune_bias": float(tune.loc[k, "예측평균/pk평균"]), "test_bias": float(test.loc[k, "예측평균/pk평균"]),
         "test_mse": float(test.loc[k, "MSE_pk"]), "test_qr2": float(test.loc[k, "QLIKE_r2"]),
         "p_rw": pget(dm, k, "pk vs RW"), "p_ma5": pget(dm, k, "pk vs MA5"), "p_g": pget(dm, k, f"pk vs {G}"), "p_f": pget(dm, k, f"pk vs {F}"),
         "r2_p_ma5": pget(dm, k, "r2 vs MA5"), "r2_p_g": pget(dm, k, f"r2 vs {G}"),
         "rob_p_ma5": pget(dmr, k, "pk vs MA5"), "rob_p_g": pget(dmr, k, f"pk vs {G}"),
         "tune_p_rw": pget(dmt, k, "pk vs RW"), "tune_p_ma5": pget(dmt, k, "pk vs MA5"), "tune_p_g": pget(dmt, k, f"pk vs {G}"), "tune_p_f": pget(dmt, k, f"pk vs {F}"),
         "var99_test": float(vr(vt, 0.01)["초과 비율"]), "var99_test_p": float(vr(vt, 0.01)["Kupiec p"]),
         "var95_test": float(vr(vt, 0.05)["초과 비율"]), "var95_test_p": float(vr(vt, 0.05)["Kupiec p"]),
         "var99_tune": float(vr(vtu, 0.01)["초과 비율"]), "var99_tune_p": float(vr(vtu, 0.01)["Kupiec p"]),
         "var95_tune": float(vr(vtu, 0.05)["초과 비율"]), "var95_tune_p": float(vr(vtu, 0.05)["Kupiec p"]),
         "tick99_test": float(vr(vt, 0.01)["분위수 손실"]),
         "q_calm": float(reg.loc[k, "평상시"]), "q_crisis": float(reg.loc[k, "위기"]), "q_event": float(reg.loc[k, "사건 구간"])}
    m.update({"p_gjr": m["p_g"], "p_c2": m["p_f"], "tune_p_gjr": m["tune_p_g"], "tune_p_c2": m["tune_p_f"]})  # KOSPI 페이지용 옛 이름
    models.append(m)

# 1997~2026 변동성: 20거래일 평균 → 연율(%), 5일마다 하나
roll = ann(df.pk.rolling(20).mean()).dropna()
vol = [{"d": d.strftime("%Y-%m-%d"), "v": round(float(v), 2)} for d, v in roll.iloc[::5].items()]
close = [{"d": d.strftime("%Y-%m-%d"), "v": round(float(v), 1)} for d, v in df.close.iloc[::5].items()]

# 최종 검증·조정 구간: 20일 평균으로 본 실제 vs 예측(연율 %). 열 이름 = 모형 키
fm = pd.read_csv(P / "forecasts_main_test.csv", parse_dates=["date"], index_col="date")
tidx = fm.index
sm = lambda s: ann(s.rolling(20, min_periods=20).mean())
def lines(idx, fc):
    t = pd.DataFrame({"actual": sm(df.loc[idx, "pk"]), **{k: sm(fc[k]) for k in fc.columns}}).dropna()
    return [{"d": d.strftime("%Y-%m-%d"), **{k: round(float(v), 2) for k, v in r.items()}} for d, r in t.iterrows()]
testline = lines(tidx, fm[[k for k in MODELS]])
fg = pd.read_csv(P / "forecasts_garch_tune.csv", parse_dates=["date"], index_col="date")
ff = pd.read_csv(P / "forecasts_fm_tune.csv", parse_dates=["date"], index_col="date")
fb = pd.read_csv(P / "forecasts_baseline.csv", parse_dates=["date"], index_col="date")
uidx = fg.index
tu = fb.loc[uidx].join(fg).join(ff)
tu[ENS] = W * tu[G] + (1 - W) * tu[F]
tuneline = lines(uidx, tu[[k for k in MODELS]])

# 사건 구간: 최종 검증 구간 최대 하락일 앞뒤 20거래일. 수익률과 99% VaR(04에서 고른 분포, ν = 1997~2024 GJR-t)
from arch import arch_model  # noqa: E402
nu = float(arch_model(df.loc[:tidx[0] - pd.Timedelta(days=1), "ret"], mean="Constant", vol="GARCH", p=1, o=1, q=1, dist="t").fit(disp="off").params["nu"])
ev_day = df.loc[tidx, "ret"].idxmin()
i = tidx.get_loc(ev_day); ev = tidx[max(i - 20, 0):i + 21]
EVK = list(dict.fromkeys([G, F, ENS, "MA5", "Chronos-Bolt(0shot)", "TimesFM-2.5(0shot)", "Chronos-2(0shot)", "GARCH-N"]))
event = [{"d": d.strftime("%Y-%m-%d"), "ret": round(float(df.loc[d, "ret"]), 2),
          **{k: round(float(var_from_variance(fm.loc[d, k], 0.01, D, nu)), 2) for k in EVK}} for d in ev]

if MKT == "kospi":  # KOSPI 페이지용 옛 이름
    for r in testline + tuneline:
        r.update(gjr=r[G], bolt=r["Chronos-Bolt(0shot)"], garch=r["GARCH-N"])
    for r in event:
        r.update(gjr=r[G], c2=r[F], bolt=r["Chronos-Bolt(0shot)"])

# 국면 비교 (연율 변동성 %). G의 추정 창 평균과 G가 믿는 장기 수준
gp = pd.read_csv(T / "05_garch_params_fit2024.csv", index_col=0).loc[G]
pers = gp["alpha[1]"] + (gp["gamma[1]"] / 2 if pd.notna(gp.get("gamma[1]")) else 0) + gp["beta[1]"]
est_from = {None: "1997", "10": "2015", "5": "2020"}[gwin(G)]
regime = {
    "train": round(float(ann(df.loc[df.period == "train", "pk"].mean())), 1),
    "tune": round(float(ann(df.loc[df.period == "tune", "pk"].mean())), 1),
    "est": round(float(ann(df.loc[est_from:"2024", "pk"].mean())), 1), "est_label": f"{est_from}~2024",
    "test": round(float(ann(df.loc[df.period == "test", "pk"].mean())), 1),
    "robust": round(float(ann(df.loc[tidx[tidx >= "2025-10-21"], "pk"].mean())), 1),
    "g_lr": round(float(np.sqrt(252 * gp["omega"] / (1 - pers))), 1), "g_halflife": round(float(np.log(0.5) / np.log(pers)), 1), "g_pers": round(float(pers), 3),
    "close_test_start": round(float(df.loc[tidx[0], "close"])), "close_test_end": round(float(df.loc[tidx[-1], "close"])),
    "close_tune_start": round(float(df.loc[uidx[0], "close"])),
}
regime.update({"est5y": regime["est"], "gjr_lr": regime["g_lr"], "gjr_halflife": regime["g_halflife"],
               "kospi_test_start": regime["close_test_start"], "kospi_test_end": regime["close_test_end"]})  # KOSPI 페이지용 옛 이름

# 연도별 평균 변동성(시장 비교용)
yearly = {str(y): round(float(ann(s.mean())), 1) for y, s in df.pk.groupby(df.index.year)}

# GARCH 부록: 조정 vs 최종 순위
g_tune = pd.read_csv(T / "02_garch_tune.csv", index_col=0)
g_test = pd.read_csv(T / "05_appendix_garch_test.csv", index_col=0)
garch_apx = [{"key": c, "tune": float(g_tune.loc[c, "QLIKE_pk"]), "test": float(g_test.loc[c, "QLIKE_pk"])} for c in g_test.index]

# GJR 비대칭 (학습 구간)
gpr = pd.read_csv(T / "02_garch_train_params.csv")
def par(m, k, col="추정치"): return float(gpr[(gpr["모형"] == m) & (gpr["모수"] == k)][col].iloc[0])
asym = {m: {"alpha": par(m, "alpha[1]"), "gamma": par(m, "gamma[1]"), "gamma_p": par(m, "gamma[1]", "p"),
            "ratio": (par(m, "alpha[1]") + par(m, "gamma[1]")) / par(m, "alpha[1]")} for m in ["GJR-N", "GJR-t"]}

# 파운데이션 모델 선택 설정
sel = pd.read_csv(T / "03_fm_zeroshot_selected.csv", index_col=0)
fm_sel = [{"model": r.model, "input": r.input, "context": int(r.context), "point": r.point, "tune": float(r.QLIKE_pk)} for r in sel.itertuples()]

# 계산 배율 c (학습 구간 mean(r²)/mean(PK))
tr = df.period == "train"
c = float(df.loc[tr, "r2"].mean() / df.loc[tr, "pk_raw"].mean())

out = {"market": MKT, "market_name": MARKET_NAME, "models": models, "vol": vol, "close": close, "testline": testline, "tuneline": tuneline,
       "event": event, "event_day": ev_day.strftime("%Y-%m-%d"), "event_ret": round(float(df.loc[ev_day, "ret"]), 2),
       "event_prev_ret": round(float(df.ret.iloc[df.index.get_loc(ev_day) - 1]), 2),
       "roles": {"G": G, "F": F, "ENS": ENS, "W": W, "D": D},
       "regime": regime, "yearly": yearly, "garch_apx": garch_apx, "asym": asym, "fm_sel": fm_sel, "nu": round(nu, 2),
       "n": {"all": int(len(df)), "train": int(tr.sum()), "tune": int((df.period == "tune").sum()), "test": int((df.period == "test").sum()),
             "robust": int((tidx >= "2025-10-21").sum()), "crisis": None},
       "first_day": df.index[0].strftime("%Y-%m-%d"), "c": round(c, 3)}
name = "data.json" if MKT == "kospi" else f"data_{MKT}.json"
(Path(__file__).parent / name).write_text(json.dumps(out, ensure_ascii=False))
print(MKT, "models", len(models), "testline", len(testline), "event", len(event), out["event_day"], out["roles"]); print(regime)
