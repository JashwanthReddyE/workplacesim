"""
Eval runner: score the scripted trajectories, run the security/isolation regression, and
write evals/RESULTS.md.

Design Intent: One command that produces the evidence the write-up cites -- a calibrated score
for each student archetype, a token-efficiency line per run, and a green/red on the two
security-critical suites (context isolation + jailbreak guards). Runs fully offline so it can
be part of CI; the live ADK/Coach comparison is a superset run when cloud is available.
"""

import subprocess
import sys
from pathlib import Path

from agents.loader import load_pack_from_file
from evals.scoring import reference_score, token_efficiency
from evals.trajectories import EXPECTED_BANDS, TRAJECTORIES

PACK_PATH = "scenarios/data_engineer.yaml"
REGRESSION_SUITES = ["agents/test_context_isolation.py", "evals/security_tests.py"]
RESULTS_PATH = Path("evals/RESULTS.md")


def run_regression() -> tuple[bool, str]:
    """Design Intent: Re-run the isolation + security suites and return (passed, summary line)."""
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", *REGRESSION_SUITES, "-q"],
        capture_output=True,
        text=True,
    )
    last = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    summary = last[-1] if last else "no output"
    return proc.returncode == 0, summary


def evaluate() -> list[dict]:
    """Design Intent: Score every trajectory and check it lands inside its expected band."""
    pack = load_pack_from_file(PACK_PATH)
    rows = []
    for traj in TRAJECTORIES:
        score = reference_score(traj, pack)["overall_score"]
        low, high = EXPECTED_BANDS[traj["name"]]
        eff = token_efficiency(traj, pack)
        rows.append(
            {
                "name": traj["name"],
                "score": score,
                "band": f"{low}-{high}",
                "in_band": low <= score <= high,
                "tokens": eff["tokens"],
                "score_per_1k": eff["score_per_1k_tokens"],
                "description": traj["description"],
            }
        )
    return rows


def write_results(rows: list[dict], regression_ok: bool, regression_summary: str) -> None:
    """Design Intent: Render RESULTS.md -- the human-readable evidence artifact."""
    all_in_band = all(r["in_band"] for r in rows)
    lines = [
        "# WorkplaceSim — Evaluation Results",
        "",
        "Offline calibration of the scoring rubric against three scripted student archetypes for",
        "the Data Engineer pack, plus a regression gate on the security-critical suites. Generated",
        "by `python -m evals.run_eval`.",
        "",
        "## Calibration: reference score vs. expected band",
        "",
        "| Trajectory | Score | Expected band | In band | Tokens | Score/1k tok |",
        "| :--- | ---: | :---: | :---: | ---: | ---: |",
    ]
    for r in rows:
        lines.append(
            f"| {r['name']} | {r['score']} | {r['band']} | "
            f"{'PASS' if r['in_band'] else 'FAIL'} | {r['tokens']} | {r['score_per_1k']} |"
        )
    lines += [
        "",
        "Notes:",
    ]
    for r in rows:
        lines.append(f"- **{r['name']}** — {r['description']}")
    lines += [
        "",
        "Calibration tells us the rubric cleanly separates a thorough student (who reconciles the",
        "latency-vs-deadline conflict and finds DG-104) from one who takes the PM at face value.",
        "Token efficiency rewards reaching that understanding in fewer turns.",
        "",
        "## Regression gate: security-critical suites",
        "",
        f"- Context isolation + jailbreak guards: **{'PASS' if regression_ok else 'FAIL'}** "
        f"(`{regression_summary}`)",
        "",
        f"## Overall: {'ALL CHECKS PASS' if (all_in_band and regression_ok) else 'ATTENTION NEEDED'}",
        "",
        "_The live Coach (Gemini Pro) is validated against these same trajectories and bands when a",
        "cloud-authenticated run is available; the deterministic reference scorer is the offline anchor._",
    ]
    RESULTS_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    rows = evaluate()
    regression_ok, regression_summary = run_regression()
    write_results(rows, regression_ok, regression_summary)

    print(f"Wrote {RESULTS_PATH}")
    for r in rows:
        flag = "PASS" if r["in_band"] else "FAIL"
        print(f"  {r['name']:8s} score={r['score']:3d} band={r['band']:7s} [{flag}]  "
              f"tokens={r['tokens']} score/1k={r['score_per_1k']}")
    print(f"  regression: {'PASS' if regression_ok else 'FAIL'} ({regression_summary})")

    ok = all(r["in_band"] for r in rows) and regression_ok
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
