#!/bin/bash
# 주간 갱신(GitHub Actions weekly.yml 과 로컬 공용). 한 줄씩 —— 중간 실패는 set -e 로 즉시 멈춘다(&& 사슬 금지: 실패가 숨는다).
#   ① 팩터 ② N-PORT 증분(541 펀드, SEC 초당 2건 이하) ③ 13F 새 벌크 창 ④ 13D 피드 ⑤ 가격(평소 카드 종목, 새 분기 첫 실행은 후보군 전체) ⑥ 카드 통계 ⑦ 대시보드
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-python3}
echo "=== $(date -u +%FT%TZ) 주간 갱신 시작"
"$PY" scripts/update_factors.py
"$PY" scripts/update_filings.py mf
"$PY" scripts/f13_collect.py --incremental
"$PY" scripts/sc13d_monitor.py
"$PY" scripts/update_prices.py
"$PY" scripts/compute_card_stats.py
"$PY" scripts/dashboard_data.py
"$PY" scripts/readme_status.py
echo "=== $(date -u +%FT%TZ) 완료"
