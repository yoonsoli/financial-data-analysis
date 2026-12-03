"""미국 지수 일별 시가·고가·저가·종가를 Yahoo Finance(yfinance)에서 받아 data/raw/에 저장한다.

실행: uv run python src/collect_us.py
KOSPI(data/raw/kospi_*.csv)는 앞 저장소에서 복사한 것이라 여기서 받지 않는다.
"""
from pathlib import Path

import pandas as pd
import yfinance as yf

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
TICKERS = {"ndx": "^NDX", "spx": "^GSPC"}  # NASDAQ-100, S&P 500
START, END = "1997-01-01", "2026-12-01"  # END는 포함하지 않는다 → 2026-11-30까지


def main():
    for code, tk in TICKERS.items():
        d = yf.download(tk, start=START, end=END, auto_adjust=False, progress=False)
        d.columns = [c[0].lower() for c in d.columns]
        d = d[["open", "high", "low", "close", "volume"]].rename_axis("date")
        d.index = d.index.date
        d.index.name = "date"
        d.to_csv(RAW / f"{code}_yahoo.csv")
        print(code, tk, len(d), d.index.min(), "~", d.index.max())


if __name__ == "__main__":
    main()
