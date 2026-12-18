# v7: equal-recall gate supplement (reviewer request, IEEEBC27 #271)

Same harness and protocol as v6 (stable stage → predictions frozen with a hash → race stage).
Arms: G8 (budget-law equal-recall gate at 10% revocation), G20 and F, run in one session for paired cost.
No churn run. 11,520 stable and 11,520 race trials.

Run (Docker must be running; Anaconda Python 3.12 with numpy):

    python3 run_stable.py && python3 predict.py && python3 run_race.py && python3 analyze.py && python3 verify.py

Outputs in data/: design.json, stable.jsonl, predictions.json, race_design.json, race.jsonl, summary.json, verification.json.
Run on 2026-12-17; predictions frozen 2026-12-17T20:57:48Z; verifier status: passed.
