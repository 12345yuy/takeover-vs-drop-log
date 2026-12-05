"""takeover-vs-drop-log: pure functions for classifying channel drops.

No IO lives here. Every function is pure: same input, same output, no
clock reads, no file access. The CLI in cli.py owns all IO.

Observation fields:
  channel (str)
  last_user_activity_at (ISO timestamp str or None)
  last_heartbeat_at (ISO timestamp str or None)
  drop_at (ISO timestamp str)
  backgrounded (bool)
  explicit_takeover (bool)
"""

from __future__ import annotations

from datetime import datetime

VERDICTS = ("user_takeover", "channel_drop", "unknown")


def _parse(ts: str | None) -> datetime | None:
    if ts is None:
        return None
    return datetime.fromisoformat(ts)


def _seconds_between(earlier: datetime | None, later: datetime) -> float | None:
    if earlier is None:
        return None
    return (later - earlier).total_seconds()


def classify_drop(
    obs: dict,
    heartbeat_timeout_seconds: int = 120,
    takeover_window_seconds: int = 30,
) -> dict:
    """Classify one drop. Returns {"verdict", "evidence", "confidence"}.

    Never raises on missing optional fields; None means missing evidence.
    Invalid timestamps raise ValueError.
    """
    drop_at = _parse(obs.get("drop_at"))
    if drop_at is None:
        raise ValueError("drop_at is required and must be an ISO timestamp")
    last_user = _parse(obs.get("last_user_activity_at"))
    last_beat = _parse(obs.get("last_heartbeat_at"))
    evidence: list[str] = []

    if obs.get("explicit_takeover"):
        evidence.append("explicit takeover signal recorded")
        return {"verdict": "user_takeover",
                "evidence": evidence, "confidence": "high"}

    gap_user = _seconds_between(last_user, drop_at)
    if gap_user is not None and 0 <= gap_user <= takeover_window_seconds:
        evidence.append(
            f"user active {gap_user:.0f}s before drop "
            f"(window {takeover_window_seconds}s)")
        return {"verdict": "user_takeover",
                "evidence": evidence, "confidence": "low"}

    gap_beat = _seconds_between(last_beat, drop_at)
    if last_beat is None:
        evidence.append("no heartbeat ever recorded")
        return {"verdict": "channel_drop",
                "evidence": evidence, "confidence": "low"}
    if gap_beat > heartbeat_timeout_seconds:
        evidence.append(
            f"heartbeat missed: last beat {gap_beat:.0f}s before drop "
            f"(timeout {heartbeat_timeout_seconds}s)")
        return {"verdict": "channel_drop",
                "evidence": evidence, "confidence": "high"}

    if gap_user is None:
        evidence.append("no user activity recorded")
    else:
        evidence.append(
            f"user inactive for {gap_user:.0f}s before drop")
    evidence.append(
        f"heartbeat fresh ({gap_beat:.0f}s); "
        f"backgrounded={bool(obs.get('backgrounded'))}")
    return {"verdict": "unknown", "evidence": evidence, "confidence": "low"}


def summarise(records: list[dict]) -> dict:
    """Count classified records per verdict."""
    counts = {v: 0 for v in VERDICTS}
    for record in records:
        verdict = record.get("verdict")
        if verdict in counts:
            counts[verdict] += 1
    counts["total"] = sum(counts.values())
    return counts


def is_misreport(record: dict) -> bool:
    """True when the claimed cause disagrees with the classified verdict.

    A record with verdict "unknown" can never be a misreport: the
    evidence could not decide, so no claim is contradicted.
    """
    verdict = record.get("verdict")
    claimed = record.get("claimed")
    if verdict == "unknown" or claimed is None:
        return False
    return claimed != verdict
