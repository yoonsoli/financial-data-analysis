"""검토용 HTML을 만든다. 실행: uv run python report/review/build_html.py

- KOSPI: data.json + page.html / page_simple.html → report/kospi_volatility_review*.html (자세한 버전, 쉬운 버전)
- NASDAQ-100·S&P 500: data_<시장>.json + page_market.html + story_<시장>.json(결과를 보고 쓴 해석 문구)
  → report/<시장>_volatility_review.html. 세 시장 비교 표(MARKETS)도 함께 넣는다.
data*.json은 build_data.py가 results/·data/processed/에서 만든다.
"""
import json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).parent
US = ["ndx", "spx"]
for m in ["kospi", *US]:
    subprocess.run([sys.executable, str(HERE / "build_data.py"), m], check=True)
css, js = (HERE / "style.css").read_text(), (HERE / "charts.js").read_text()
dfile = lambda m: HERE / ("data.json" if m == "kospi" else f"data_{m}.json")


def summary(m):
    d = json.loads(dfile(m).read_text())
    M = sorted(d["models"], key=lambda x: x["test"])
    rank = {x["key"]: i + 1 for i, x in enumerate(M)}
    G = d["roles"]["G"]
    return {"market": m, "name": d["market_name"], "roles": d["roles"], "rank": rank, "label": {x["key"]: x["name"] for x in d["models"]},
            "tune": d["regime"]["tune"], "test": d["regime"]["test"], "best": M[0]["name"], "grank": f"{rank[G]}위 / {len(M)}"}


MARKETS = [summary(m) for m in ["kospi", *US]]


def write(page, outname, title, data, extra=""):
    page_css, page_html, page_js = (HERE / page).read_text().split("<!--SPLIT-->")
    html = f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>{css}
{page_css}</style></head><body>{page_html}
<script>const DATA = {data};{extra}</script>
<script>{js}</script>
<script>{page_js}</script>
</body></html>
"""
    out = HERE.parent / outname
    out.write_text(html)
    print("wrote", out, f"{len(html) / 1024:.0f} KB")


kdata = dfile("kospi").read_text()
write("page.html", "kospi_volatility_review.html", "KOSPI 변동성 예측: 금융 전용 모형 vs 범용 AI (팀 검토용)", kdata)
write("page_simple.html", "kospi_volatility_review_simple.html", "주식시장의 내일 위험, AI가 더 잘 맞힐까? (쉬운 버전)", kdata)
for m in US:
    story = HERE / f"story_{m}.json"
    if not story.exists():
        print("건너뜀(해석 문구 없음):", story.name)
        continue
    d = json.loads(dfile(m).read_text())
    write("page_market.html", f"{m}_volatility_review.html", f"{d['market_name']} 변동성 예측: 금융 전용 모형 vs 범용 AI (팀 검토용)", dfile(m).read_text(),
          f"\nconst STORY = {story.read_text()};\nconst MARKETS = {json.dumps(MARKETS, ensure_ascii=False)};")
