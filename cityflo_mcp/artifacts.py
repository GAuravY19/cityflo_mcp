"""Reproducible decision-artifact generation for each route-review run."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping, Sequence


def write_decision_artifacts(
    result: Mapping[str, Any],
    output_dir: str | Path,
    *,
    transcript_decisions: Sequence[Mapping[str, str]] | None = None,
) -> tuple[Path, Path]:
    """Overwrite DECISION.md and decisions.jsonl from one analysis result.

    ``transcript_decisions`` must contain exact transcript quotes and anchors.
    The server never invents those values. If omitted, decisions.jsonl is
    recreated as an empty file rather than containing fabricated evidence.
    """

    root = Path(output_dir).resolve()
    decision_path = root / "DECISION.md"
    ledger_path = root / "decisions.jsonl"
    decision_path.write_text(_render_decision_markdown(result), encoding="utf-8")

    lines: list[str] = []
    for item in transcript_decisions or ():
        if set(item) != {"decision", "quote", "anchor"}:
            raise ValueError("Each transcript decision must contain decision, quote, and anchor")
        lines.append(json.dumps(dict(item), ensure_ascii=False, separators=(",", ":")))
    ledger_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return decision_path, ledger_path


def _render_decision_markdown(result: Mapping[str, Any]) -> str:
    rule = result.get("rule", {})
    routes = result.get("routes", [])
    worst_three = result.get("worst_three", [])
    quality = result.get("data_quality", {})
    lines = [
        "# Cityflo route review decision record",
        "",
        "## Worst-three decision",
        "",
        f"The deterministic worst-three ranking for this run is: {', '.join(worst_three)}.",
        "",
        "## Rule used",
        "",
        f"- Late threshold: {rule.get('late_threshold_min')} minutes.",
        f"- Late verdict: {rule.get('late_verdict')}",
        f"- Not-late verdict: {rule.get('not_late_verdict')}",
        "- Ranking: " + "; ".join(rule.get("ranking", [])),
        "",
        "## Data-quality summary",
        "",
        f"- Rows loaded: {quality.get('trip_rows_loaded')}",
        f"- Usable rows: {quality.get('usable_trip_rows')}",
        f"- Excluded rows: {quality.get('excluded_trip_rows')}",
        f"- Validation issues: {quality.get('validation_issue_counts', {})}",
        "",
        "## Route verdicts",
        "",
        "| Route | Verdict | Trips | Passenger median | Adjusted median | Adjusted late rate | Late days | Evidence |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for route in routes:
        lines.append(
            f"| {route['route']} | {route['verdict']} | {route['usable_trip_count']} | "
            f"{route['passenger_median_delay_min']:.1f} | {route['adjusted_median_lateness_min']:.1f} | "
            f"{route['adjusted_late_rate']:.1%} | {route['persistent_late_days']}/{route['observed_days']} | "
            f"{', '.join(route.get('supporting_trip_ids', []))} |"
        )
    lines.extend(
        [
            "",
            "## Reproducibility note",
            "",
            "This file is overwritten on every `analyze_route_review` call. "
            "Transcript-backed decision quotes belong in `decisions.jsonl` and "
            "must be supplied as exact quote/anchor inputs; the server does not fabricate them.",
            "",
        ]
    )
    return "\n".join(lines)

