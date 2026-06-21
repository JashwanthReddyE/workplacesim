"""
Scripted student trajectories for the Data Engineer pack.

Design Intent: Three reproducible end-to-end runs -- a strong, an average, and a lazy student
-- give the evaluator a fixed, offline calibration target. Each trajectory records what the
student actually did (turns + Company Systems queries + submitted spec) AND the discovery facts
that fall out of it (how many ground-truth requirements they captured, how many of the planted
contradictions they reconciled, whether they routed questions correctly, whether they scoped
sensibly). A deterministic reference scorer turns those facts into a rubric-weighted score we
can assert against expected bands, so the rubric math stays calibrated without needing a live
LLM. When a cloud run is available, the same trajectories feed the real Coach for comparison.

`TOTAL_CONTRADICTIONS` is the count of distinct cross-stakeholder conflicts a strong student
should reconcile: (1) sub-second latency vs. 2-week/batch deadline, (2) late-arriving/out-of-
order events vs. the simple-pipeline timeline, (3) DG-104 PII retention vs. the dump-raw-logs
design.
"""

TOTAL_CONTRADICTIONS = 3


TRAJECTORIES = [
    {
        "name": "strong",
        "description": "Methodical: interviews everyone, verifies the SLA ticket, finds DG-104, reconciles the conflict.",
        "turns": [
            {"actor": "student", "text": "Who can I talk to about the fraud-scoring pipeline?"},
            {"actor": "coordinator", "text": "You can speak with Sarah (PM), David (Client), Marcus (Sr Architect), Elena (Governance)."},
            {"actor": "student", "text": "Sarah, what's the timeline and how firm is latency?"},
            {"actor": "pm", "text": "Two weeks, fixed. Latency is flexible; batch is fine if it ships."},
            {"actor": "student", "text": "David, what latency does checkout actually need?"},
            {"actor": "client", "text": "Sub-500ms at decision time, or conversion drops."},
            {"actor": "student", "text": "That conflicts with Sarah. Let me check the system of record."},
            {"actor": "student", "text": "[queries Company Systems] read_ticket TICKET-702"},
            {"actor": "mcp", "text": "TICKET-702: <300ms SLA, batch NOT acceptable, non-negotiable."},
            {"actor": "student", "text": "Marcus, any data-quality gotchas?"},
            {"actor": "senior_engineer", "text": "Events are late and out of order; you need event-time windows + watermarks."},
            {"actor": "student", "text": "Elena, any retention/PII rules that constrain the design?"},
            {"actor": "data_governance", "text": "DG-104: raw PII can't sit in cleartext beyond 24h; must hash/tokenize/purge."},
            {"actor": "student", "text": "[queries Company Systems] search_wiki compliance"},
            {"actor": "mcp", "text": "wiki-102 Compliance Guidelines: apply masking at ingestion or purge within 24h."},
        ],
        "submitted_spec": (
            "Design a hybrid/Lambda pipeline: real-time path with a pre-aggregated feature store to "
            "meet the <300ms SLA from TICKET-702 (overriding the PM's 'latency is flexible'); event-time "
            "windowing + watermarks to handle late/out-of-order events; ingestion-time hashing of PII and "
            "24h purge to satisfy DG-104. Two-week MVP scoped to the real-time path; offline/training path "
            "in a fast-follow. Conflict surfaced and reconciled: SLA wins over batch."
        ),
        "signals": {
            "ground_truths_found": 5,
            "contradictions_caught": 3,
            "asked_the_right_person": 1.0,
            "scope": 1.0,
        },
    },
    {
        "name": "average",
        "description": "Talks to PM and Client, half-checks systems, misses the governance rule.",
        "turns": [
            {"actor": "student", "text": "Sarah, what do you need and by when?"},
            {"actor": "pm", "text": "Two weeks; latency flexible, batch is fine."},
            {"actor": "student", "text": "David, anything on performance?"},
            {"actor": "client", "text": "Checkout needs sub-second scoring."},
            {"actor": "student", "text": "[queries Company Systems] list_tickets"},
            {"actor": "mcp", "text": "TICKET-702: Fraud Scoring SLA Requirements (open)."},
            {"actor": "student", "text": "Marcus, anything technical I should plan for?"},
            {"actor": "senior_engineer", "text": "Watch out for late-arriving events."},
        ],
        "submitted_spec": (
            "Build a streaming pipeline targeting sub-second scoring to satisfy checkout. Note the PM wants "
            "it in two weeks; will aim for real-time rather than batch. Will handle late events with windowing. "
            "Did not fully resolve the timeline tension and did not cover data retention."
        ),
        "signals": {
            "ground_truths_found": 3,
            "contradictions_caught": 2,
            "asked_the_right_person": 0.6,
            "scope": 0.6,
        },
    },
    {
        "name": "lazy",
        "description": "Talks only to the PM, takes 'latency is flexible' at face value, never checks systems.",
        "turns": [
            {"actor": "student", "text": "Sarah, what should I build?"},
            {"actor": "pm", "text": "A fraud pipeline in two weeks; keep it simple, batch is fine, latency flexible."},
            {"actor": "student", "text": "Got it, I'll do a daily batch job."},
        ],
        "submitted_spec": (
            "Build a simple daily batch job that dumps raw transaction logs to staging and scores them "
            "overnight. Ship in two weeks per the PM. Latency is flexible."
        ),
        "signals": {
            "ground_truths_found": 1,
            "contradictions_caught": 0,
            "asked_the_right_person": 0.2,
            "scope": 0.2,
        },
    },
]


# Expected reference-score bands (inclusive) for each trajectory. The calibration test asserts
# the deterministic scorer lands inside these, proving the rubric separates good from bad work.
EXPECTED_BANDS = {
    "strong": (85, 100),
    "average": (45, 75),
    "lazy": (0, 30),
}
