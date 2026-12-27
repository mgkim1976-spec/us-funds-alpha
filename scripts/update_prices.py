#!/usr/bin/env python3
"""가격 갱신 → data/prices_full.parquet (ticker, date, adjclose). 출처 Yahoo Finance, CUSIP→티커는 OpenFIGI(캐시 data/raw/figi_map.json).
  --full : 두 패널(N-PORT·13F)의 모든 CUSIP 티커를 2019-12 부터 새로 받는다(첫 구축).
  기본   : 새 분기 리밸런싱 뒤 첫 실행이면 최신 공시에서 3곳 이상이 보유한 종목(카드 후보군, 재배분 신호가 가격을 씀)을,
           그 밖의 주에는 data/card_tickers.json(compute_card_stats 가 쓰는 카드 종목) + SPY 만 다시 받는다(Actions 시간 절약).
           두 경우 모두 가격 이력이 없는 새 종목을 받되, 받아도 비어 있던 티커(data/raw/px_missing.json)는 후보군 실행 때만 다시 시도.
수정주가는 배당 때마다 과거 값이 바뀌므로 받은 티커는 이어 붙이지 않고 시계열 전체를 바꾼다(요청 수는 같다).
증분에서 받은 티커가 대상의 80% 미만이면 실패로 끝낸다(조용한 실패 방지). 전체 구축은 상장폐지 종목이 많아 경고만."""
import sys, time, json
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import falib as fa
from fetch_prices_300 import openfigi

PX = fa.DATA/"prices_full.parquet"
CT = fa.DATA/"card_tickers.json"
MISS = fa.DATA/"raw"/"px_missing.json"

def latest_holders(h, key):
    """펀드(매니저)별 가장 최근 공시만 남겨 CUSIP 별 보유 곳 수."""
    h = h[h["cusip"].str.len() == 9]
    last = h.groupby(key)["filingDate"].transform("max")
    return h[h["filingDate"] == last].groupby("cusip")[key].nunique()

def main():
    full = "--full" in sys.argv or not PX.exists()
    mf = pd.read_parquet(fa.DATA/"holdings_panel_541.parquet"); mf["filingDate"] = pd.to_datetime(mf["filingDate"])
    hf = pd.read_parquet(fa.DATA/"f13_panel.parquet"); hf["filingDate"] = pd.to_datetime(hf["filingDate"])
    allc = set(mf.loc[mf.cusip.str.len() == 9, "cusip"]) | set(hf.loc[(hf.cusip.str.len() == 9) & (hf.filingDate >= "2024-01-01"), "cusip"])
    old = pd.read_parquet(PX) if PX.exists() else pd.DataFrame(columns=["ticker", "date", "adjclose"])
    old["date"] = pd.to_datetime(old["date"])
    if full:
        cus = allc
        figi = openfigi(sorted(cus))
        tks = sorted({figi[c] for c in cus if figi.get(c)} | {"SPY"})
    else:
        hfc = fa.load_13f()   # 집중 매니저(카드 기준과 같은 필터)
        cus = set(latest_holders(mf, "fund").pipe(lambda s: s[s >= 3]).index) | set(latest_holders(hfc, "fund").pipe(lambda s: s[s >= 3]).index)
        figi = openfigi(sorted(allc))
        ct = json.loads(CT.read_text()) if CT.exists() else {}
        broad = ct.get("rebalance") != f"{fa.latest_rebalance():%Y-%m-%d}"
        miss = set() if broad or not MISS.exists() else set(json.loads(MISS.read_text()))
        new = {figi[c] for c in allc if figi.get(c)} - set(old["ticker"]) - miss   # 새 공시에 처음 나온 종목(과거 표본 공백 방지)
        core_t = {figi[c] for c in cus if figi.get(c)} if broad else set(ct["tickers"])
        print(f"{'후보군(새 리밸런싱)' if broad else '카드 종목'} {len(core_t)} · 가격 이력이 없는 새 티커 {len(new)}", flush=True)
        tks = sorted(core_t | {"SPY"} | new)
    end = pd.Timestamp.today().normalize() + pd.Timedelta(days=1)
    print(f"{'전체' if full else '증분'} 대상 티커 {len(tks)} (CUSIP {len(cus)})", flush=True)
    core = set(tks) if full else (core_t | {"SPY"})
    rows, ok, okc = [], 0, 0
    for i, tk in enumerate(tks, 1):
        got = fa.yahoo_chart(tk, "2019-12-01", end)
        ok += bool(got); okc += bool(got) and tk in core; rows += [(tk, d.normalize(), p) for d, p in got]
        if i % 200 == 0: print(f"  px {i}/{len(tks)} (받음 {ok})", flush=True)
        time.sleep(0.22)
    add = pd.DataFrame(rows, columns=["ticker", "date", "adjclose"])
    prev = set(json.loads(MISS.read_text())) if MISS.exists() else set()
    empty = sorted((prev | (set(tks) - set(old["ticker"]))) - set(add["ticker"]))   # 한 번도 못 받은 티커(상장폐지 등)
    MISS.write_text(json.dumps(empty, indent=0))
    keep = old[~old["ticker"].isin(set(add["ticker"]))]   # 받은 티커는 통째로 교체
    out = pd.concat([keep, add], ignore_index=True).sort_values(["ticker", "date"])
    out.to_parquet(PX, index=False)
    print(f"prices_full: 받은 티커 {ok}/{len(tks)} · 행 {len(old)}→{len(out)} · 마지막 날짜 {out['date'].max():%Y-%m-%d}")
    if okc < 0.8 * len(core):   # 판정은 카드 후보군 기준(상장폐지된 과거 종목은 매주 실패해도 정상)
        if full: print(f"::warning::가격을 받은 티커 {ok}/{len(tks)} (상장폐지 포함 전체 구축)"); return
        sys.exit(f"카드 후보군 가격을 받은 티커가 80% 미만({okc}/{len(core)})")

if __name__ == "__main__":
    main()
