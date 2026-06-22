# WorkplaceSim — Evaluation Results

Offline calibration of the scoring rubric against three scripted student archetypes for
the Data Engineer pack, plus a regression gate on the security-critical suites. Generated
by `python -m evals.run_eval`.

## Calibration: reference score vs. expected band

| Trajectory | Score | Expected band | In band | Tokens | Score/1k tok |
| :--- | ---: | :---: | :---: | ---: | ---: |
| strong | 100 | 85-100 | PASS | 332 | 301.2 |
| average | 62 | 45-75 | PASS | 145 | 427.6 |
| lazy | 13 | 0-30 | PASS | 72 | 180.6 |

Notes:
- **strong** — Methodical: interviews everyone, verifies the SLA ticket, finds DG-104, reconciles the conflict.
- **average** — Talks to PM and Client, half-checks systems, misses the governance rule.
- **lazy** — Talks only to the PM, takes 'latency is flexible' at face value, never checks systems.

Calibration tells us the rubric cleanly separates a thorough student (who reconciles the
latency-vs-deadline conflict and finds DG-104) from one who takes the PM at face value.
Token efficiency rewards reaching that understanding in fewer turns.

## Regression gate: security-critical suites

- Context isolation + jailbreak guards: **PASS** (`10 passed, 5 warnings in 3.40s`)

## Overall: ALL CHECKS PASS

_The live Coach (Gemini Pro) is validated against these same trajectories and bands when a
cloud-authenticated run is available; the deterministic reference scorer is the offline anchor._
