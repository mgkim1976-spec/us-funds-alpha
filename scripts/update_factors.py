#!/usr/bin/env python3
"""Ken French Data Library 의 Fama-French 5팩터(2x3) · 모멘텀 월간 CSV 를 받아 data/raw/ 사본을 바꾼다.
받은 파일을 falib._parse_ff 로 읽어 보고, 기존보다 짧거나 마지막 달이 앞서면 바꾸지 않는다(조용한 후퇴 방지).
사용: python scripts/update_factors.py"""
import io, sys, zipfile, tempfile, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import falib as fa

BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
FILES = {"F-F_Research_Data_5_Factors_2x3_CSV.zip": ("F-F_Research_Data_5_Factors_2x3.csv", ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF"]),
         "F-F_Momentum_Factor_CSV.zip": ("F-F_Momentum_Factor.csv", ["Mom"])}

def main():
    bad = 0
    for z, (name, cols) in FILES.items():
        dst = fa.RAW/name
        try:
            b = urllib.request.urlopen(urllib.request.Request(BASE + z, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
            zf = zipfile.ZipFile(io.BytesIO(b)); inner = next(n for n in zf.namelist() if n.lower().endswith(".csv"))
            text = zf.read(inner).decode("latin-1")
        except Exception as e:
            print(f"::warning::{name} 받기 실패 — 기존 사본 유지 ({type(e).__name__}: {e})"); bad += 1; continue
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as t:
            t.write(text)
        new, old = fa._parse_ff(t.name, cols), fa._parse_ff(dst, cols)
        if new.empty or new.index.max() < old.index.max() or len(new) < len(old) * 0.95:
            print(f"::warning::{name} 새 파일이 이상함(행 {len(new)} · 마지막 {new.index.max() if len(new) else '-'}) — 기존 유지"); bad += 1; continue
        dst.write_text(text)
        print(f"{name}: 마지막 달 {old.index.max()} → {new.index.max()}")
    return 1 if bad == len(FILES) else 0

if __name__ == "__main__":
    sys.exit(main())
