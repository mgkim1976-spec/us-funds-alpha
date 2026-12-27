#!/usr/bin/env python3
"""README 의 '공개 뒤 기록' 블록(<!-- POST:START --> ~ <!-- POST:END -->)을 dashboard/card_stats.json · data.json 에서 다시 쓴다.
숫자는 손으로 적지 않는다. 블록 밖 본문은 건드리지 않는다."""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
cs = json.loads((ROOT/"dashboard"/"card_stats.json").read_text())
dd = json.loads((ROOT/"dashboard"/"data.json").read_text())
NAMES = [("comb", "결합 앙상블(MF+HF)"), ("mf_ens", "뮤추얼펀드 앙상블"), ("hf_ens", "헤지펀드 앙상블"),
         ("mf_mhw", "MF Mean Holding Weight"), ("mf_lnp", "MF Large New Positions"), ("mf_bi", "MF Best-Ideas"),
         ("mf_dbr", "MF ΔBreadth"), ("hf_bi", "HF Best-Ideas"), ("dbr_ls", "ΔBreadth 롱−숏(시장중립)")]
spy = cs["_spy_post"]
L = ["<!-- POST:START (scripts/readme_status.py 가 생성 — 손으로 고치지 말 것) -->",
     f"### 공개 뒤 기록 — {cs['_post_start']} 이후, 같은 규칙 그대로(표본 밖)", "",
     f"연구 검증창({cs['_study']})의 규칙을 바꾸지 않고 매 분기 다시 돌린 결과다. 기준일 {dd['generated']} · 현재 리밸런싱 {dd['rebal']}. "
     f"같은 기간 S&P 500(SPY) {spy:+.1f}%. 기간이 짧아 알파·t 는 아직 내지 않는다(월 12개 미만).", "",
     "검증창 알파 · t 는 이 표를 만들 때의 Ken French 팩터(2026-05 까지 반영)로 다시 계산한 값이다. 본문의 수치는 첫 공개 때 "
     "팩터가 2026-03 까지만 있어 회귀가 2026-03 에서 끝난 값이라 이 표보다 높다(같은 창을 2026-03 까지로 자르면 본문 값이 거의 재현된다).", "",
     "| 카드(Top 30, 랭크 가중) | 검증창 알파 · t | 공개 뒤 누적 | S&P 500 대비 |", "|---|---|---|---|"]
for k, nm in NAMES:
    c = cs.get(k)
    if not c: continue
    ex = c["post"] if k == "dbr_ls" else round(c["post"] - spy, 1)
    L.append(f"| {nm} | {c['alpha']} · {c['t']} | {c['post']:+.1f}% | {ex:+.1f}%p{' (롱−숏 자체)' if k == 'dbr_ls' else ''} |")
L += ["", "<!-- POST:END -->"]
md = (ROOT/"README.md").read_text()
new, n = re.subn(r"<!-- POST:START.*?<!-- POST:END -->", "\n".join(L), md, flags=re.S)
if n != 1: sys.exit("README 에 POST 블록 표지가 없다")
(ROOT/"README.md").write_text(new)
print(f"README 공개 뒤 기록 갱신: {cs['_post_start']}~ · SPY {spy:+.1f}%")
