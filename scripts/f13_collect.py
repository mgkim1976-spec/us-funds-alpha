import os
#!/usr/bin/env python3
"""13F 대규모 수집: 액티브 매니저(집중도 10-200종목, 패시브 거인 제외) 보유 → f13_panel.parquet.
캘린더분기 동기·전부 주식. value/total=비중. 2021Q4~최신 공개 창. 분기 zip 받아 2-pass 필터 후 삭제."""
import urllib.request, urllib.error, zipfile, io, csv, os, time
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parent.parent
UA = os.environ.get("SEC_USER_AGENT", "us_funds_alpha research your-email@example.com")
B = "https://www.sec.gov/files/structureddata/data/form-13f-data-sets"
LIST = "https://www.sec.gov/data-research/sec-markets-data/form-13f-data-sets"

def _windows(start="2021-10-01"):
    """SEC 13F 데이터셋 목록 페이지의 zip 링크 → [(이름, 경로)], 다루는 기간 시작일 순.
    이름 형식이 섞여 있다(~2023: '2021q4' 분기, 2024~: '01jan2024-29feb2024' 같은 창, 경로도 2026-06~ 이전) —— 이름을 지어내지 않고 목록을 읽는다."""
    import re as _re, datetime as _dt
    html = urllib.request.urlopen(urllib.request.Request(LIST, headers={"User-Agent": UA}), timeout=60).read().decode("utf-8", "replace")
    out = {}
    for path in set(_re.findall(r'href="(/files/[^"]+/form-13f-data-sets/([^"/]+)_form13f\.zip)"', html)):
        href, name = path
        m = _re.match(r"(\d{4})q([1-4])$", name)
        if m: st = _dt.date(int(m.group(1)), 3*int(m.group(2)) - 2, 1)
        else:
            m = _re.match(r"(\d{2})([a-z]{3})(\d{4})-", name)
            if not m: continue
            st = _dt.datetime.strptime(f"{m.group(1)}{m.group(2)}{m.group(3)}", "%d%b%Y").date()
        if st >= _dt.date.fromisoformat(start): out[name] = (st, "https://www.sec.gov" + href)
    if not out: raise SystemExit("13F 목록 페이지에서 zip 링크를 못 찾음(페이지 구조 변경?)")
    return [(n, u) for n, (st, u) in sorted(out.items(), key=lambda kv: kv[1][0])]

GIANTS = ["VANGUARD","BLACKROCK","STATE STREET","GEODE","DIMENSIONAL","NORTHERN TRUST","CHARLES SCHWAB",
          "BANK OF AMERICA","JPMORGAN","MORGAN STANLEY","WELLS FARGO","UBS","DEUTSCHE","CREDIT SUISSE",
          "GOLDMAN SACHS","CITADEL ADVISORS","SUSQUEHANNA","TWO SIGMA","RENAISSANCE","MILLENNIUM","CITIGROUP",
          "TORONTO","ROYAL BANK","BANK OF NEW YORK","MELLON","INVESCO","T. ROWE","TEACHERS","CALIFORNIA PUBLIC"]
MINH, MAXH = 10, 200    # 집중 액티브

def dl(win, url):
    tmp = ROOT/"data"/"raw"/"f13"/f"_t_{win}.zip"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=300) as r, open(tmp, 'wb') as f:
        while (b := r.read(1 << 20)): f.write(b)
    time.sleep(0.6)
    return tmp

STATE = ROOT/"data"/"f13_windows.json"   # 처리한 창 목록(작은 파일, 커밋)

def main():
    """기본: 전 창 재수집. --incremental: 패널이 있으면 STATE 에 없는 창만 받아 덧붙임(주간 Actions)."""
    import sys, json
    (ROOT/"data"/"raw"/"f13").mkdir(parents=True, exist_ok=True)
    panel = ROOT/"data"/"f13_panel.parquet"
    inc = "--incremental" in sys.argv and panel.exists() and STATE.exists()
    done = set(json.loads(STATE.read_text())) if inc else set()
    WINDOWS = _windows()
    todo = [(w, u) for w, u in WINDOWS if w not in done]
    print(f"13F 창 {len(WINDOWS)}({WINDOWS[0][0]} ~ {WINDOWS[-1][0]}) · 처리 대상 {len(todo)} ({'증분' if inc else '전체'})", flush=True)
    if inc and not todo:
        print("새 창 없음 — 패널 유지"); return
    rows = []; got = []; failed = []
    for win, url in todo:
        zp = dl(win, url)
        try:
            z = zipfile.ZipFile(zp)
            # 2025-06~08 처럼 표가 하위 폴더에 든 파일이 있어 파일 이름(basename)으로 찾는다
            T = {os.path.basename(n): n for n in z.namelist()}
            if not all(k in T for k in ("SUBMISSION.tsv", "INFOTABLE.tsv", "COVERPAGE.tsv")):
                print(f"  ! {win} 테이블 없음 {sorted(T)[:6]}", flush=True); z.close(); os.remove(zp)
                failed.append(win); continue
            sub = {}
            with z.open(T["SUBMISSION.tsv"]) as f:
                for r in csv.DictReader(io.TextIOWrapper(f, 'utf-8'), delimiter='\t'):
                    if r.get("SUBMISSIONTYPE", "").startswith("13F-HR"):
                        sub[r["ACCESSION_NUMBER"]] = (r.get("CIK"), r.get("FILING_DATE"), r.get("PERIODOFREPORT"))
            mgr = {}
            with z.open(T["COVERPAGE.tsv"]) as f:
                for r in csv.DictReader(io.TextIOWrapper(f, 'utf-8'), delimiter='\t'):
                    mgr[r["ACCESSION_NUMBER"]] = r.get("FILINGMANAGER_NAME", "")
            cnt = {}; tot = {}
            with z.open(T["INFOTABLE.tsv"]) as f:
                tw = io.TextIOWrapper(f, 'utf-8'); hdr = tw.readline().rstrip("\n").split("\t")
                iA, iV = hdr.index("ACCESSION_NUMBER"), hdr.index("VALUE")
                for line in tw:
                    p = line.rstrip("\n").split("\t"); a = p[iA]
                    cnt[a] = cnt.get(a, 0)+1
                    try: tot[a] = tot.get(a, 0.0)+float(p[iV])
                    except: pass
            active = {a for a in sub if MINH <= cnt.get(a, 0) <= MAXH
                      and not any(g in mgr.get(a, "").upper() for g in GIANTS) and tot.get(a, 0) > 0}
            with z.open(T["INFOTABLE.tsv"]) as f:
                tw = io.TextIOWrapper(f, 'utf-8'); hdr = tw.readline().rstrip("\n").split("\t")
                iA, iC, iV, iS = (hdr.index(x) for x in ["ACCESSION_NUMBER", "CUSIP", "VALUE", "SSHPRNAMT"])
                for line in tw:
                    p = line.rstrip("\n").split("\t"); a = p[iA]
                    if a not in active: continue
                    cik, fil, per = sub[a]
                    try: v = float(p[iV])
                    except: continue
                    rows.append((cik, per, fil, p[iC].strip().upper(), v, v/tot[a], p[iS]))
            print(f"  {win}: 제출 {len(sub)} → 액티브 {len(active)} | 누적행 {len(rows)}", flush=True)
            got.append(win)
            z.close(); os.remove(zp)
        except Exception as e:
            print(f"  ! {win} 파싱 실패 {e}", flush=True); failed.append(win)
            try: os.remove(zp)
            except: pass
    if failed:  # 빠진 창을 정상으로 넘기지 않는다 — 패널·STATE 저장 없이 실패
        sys.exit(f"13F 창 처리 실패 {failed} — 패널을 저장하지 않음")
    df = pd.DataFrame(rows, columns=["manager", "reportDate", "filingDate", "cusip", "valUSD", "pctVal", "shares"])
    df["pctVal"] = df["pctVal"]*100
    df["filingDate"] = pd.to_datetime(df["filingDate"], errors='coerce')
    df["reportDate"] = pd.to_datetime(df["reportDate"], errors='coerce')
    if inc:
        df = pd.concat([pd.read_parquet(panel), df], ignore_index=True).drop_duplicates(["manager", "filingDate", "cusip", "valUSD"])
    df.to_parquet(panel, index=False)
    STATE.write_text(json.dumps(sorted(done | set(got)), indent=0))
    print(f"\n저장 f13_panel.parquet {df.shape} | 매니저 {df['manager'].nunique()} | 분기 {df['reportDate'].nunique()}")

if __name__ == "__main__":
    main()
