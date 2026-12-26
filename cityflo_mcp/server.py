"""Cityflo MCP server exposing the route-review pipeline."""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from .analysis import analyze_routes
from .adjudicator import FinalAdjudicationError, adjudicate_routes
from .artifacts import write_decision_artifacts
from .lateness import calculate_raw_lateness
from .loader import load_bundle
from .event_adjustments import apply_event_adjustments
from .ops_events import OpsEventInterpretation, OpsEventInterpretationError, interpret_ops_events
from .preprocessing import preprocess_bundle
from .validation import validate_bundle


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"

mcp = FastMCP("Cityflo route review")


def _run_pipeline(
    data_dir: str | None,
    *,
    use_llm_context: bool,
    late_threshold_min: float,
    route_scope_map: dict[str, list[str]] | None,
    top_n: int,
    include_final_adjudication: bool = False,
) -> tuple[dict[str, Any], Any, Any, Any]:
    bundle = load_bundle(Path(data_dir) if data_dir else DEFAULT_DATA_DIR)
    validation = validate_bundle(bundle)
    processed = preprocess_bundle(bundle, validation)
    raw = calculate_raw_lateness(processed)

    if use_llm_context:
        usable_dates = [trip.scheduled_departure.date() for trip in processed.usable_trips]
        week_start = min(usable_dates) if usable_dates else None
        try:
            events = interpret_ops_events(bundle.ops_log, week_start=week_start)
        except OpsEventInterpretationError as exc:
            raise RuntimeError(str(exc)) from exc
    else:
        from .ops_events import OpsEventInterpretation

        events = OpsEventInterpretation(
            events=[],
            model_note="LLM context disabled for this run; no event adjustments applied.",
        )

    analysis = analyze_routes(
        raw,
        events,
        late_threshold_min=late_threshold_min,
        route_scope_map=route_scope_map,
        top_n=top_n,
    )
    result = analysis.to_dict()
    result["data_quality"] = {
        "trip_rows_loaded": validation.trip_rows,
        "usable_trip_rows": len(processed.usable_trips),
        "excluded_trip_rows": len(processed.excluded_trips),
        "validation_issue_counts": validation.counts_by_code,
        "excluded_trip_ids": list(raw.excluded_trip_ids),
    }
    adjusted = apply_event_adjustments(
        raw.trips,
        events,
        route_scope_map=route_scope_map,
    )
    if include_final_adjudication:
        try:
            adjudication = adjudicate_routes(result, adjusted.trips, events)
        except FinalAdjudicationError as exc:
            raise RuntimeError(str(exc)) from exc
        decision_by_route = {decision.route: decision for decision in adjudication.route_decisions}
        for route in result["routes"]:
            decision = decision_by_route[route["route"]]
            route["deterministic_verdict"] = route["verdict"]
            route["verdict"] = decision.verdict
            route["model_rank"] = decision.rank
        result["worst_three"] = list(adjudication.worst_three)
        result["final_adjudication"] = adjudication.model_dump(mode="json")
    return result, raw, analysis, adjusted


@mcp.tool()
def analyze_route_review(
    data_dir: str | None = None,
    use_llm_context: bool = True,
    late_threshold_min: float = 5.0,
    route_scope_map: dict[str, list[str]] | None = None,
    top_n: int = 3,
    transcript_decisions: list[dict[str, str]] | None = None,
    use_ai_verdict: bool = True,
) -> dict[str, Any]:
    """Analyze all routes and return verdicts plus the worst-three ranking.

    Set use_llm_context=false for deterministic local testing without a Gemini
    key. Set it to true for ops-log interpretation and event adjustments.
    """

    if top_n < 1:
        raise ValueError("top_n must be at least 1")
    if late_threshold_min < 0:
        raise ValueError("late_threshold_min cannot be negative")
    if use_ai_verdict and not use_llm_context:
        raise ValueError("use_ai_verdict requires use_llm_context=true")
    result, _, _, _ = _run_pipeline(
        data_dir,
        use_llm_context=use_llm_context,
        late_threshold_min=late_threshold_min,
        route_scope_map=route_scope_map,
        top_n=top_n,
        include_final_adjudication=use_ai_verdict,
    )
    decision_path, ledger_path = write_decision_artifacts(
        result,
        PROJECT_ROOT,
        transcript_decisions=transcript_decisions,
    )
    result["artifacts"] = {
        "decision_record": str(decision_path),
        "decision_ledger": str(ledger_path),
    }
    return result


@mcp.tool()
def get_route_evidence(
    route: str,
    data_dir: str | None = None,
    use_llm_context: bool = True,
    late_threshold_min: float = 5.0,
    route_scope_map: dict[str, list[str]] | None = None,
) -> dict[str, Any]:
    """Return one route's verdict and supporting trip IDs/statistics."""

    result, raw, analysis, adjusted = _run_pipeline(
        data_dir,
        use_llm_context=use_llm_context,
        late_threshold_min=late_threshold_min,
        route_scope_map=route_scope_map,
        top_n=3,
        include_final_adjudication=False,
    )
    matching = [item for item in result["routes"] if item["route"] == route]
    if not matching:
        raise ValueError(f"Unknown route: {route}")

    route_trip_ids = {trip.trip_id for trip in adjusted.trips if trip.route == route}
    adjusted_by_id = {trip.trip_id: trip for trip in adjusted.trips}
    trip_evidence = [
        {
            "trip_id": trip.trip_id,
            "route": trip.route,
            "scheduled_departure": trip.scheduled_departure.isoformat(),
            "actual_arrival": trip.actual_arrival.isoformat(),
            "raw_lateness_min": trip.raw_lateness_min,
            "passenger_delay_min": trip.passenger_delay_min,
            "runtime_source": trip.runtime_source,
            "applicable_runtime_min": trip.applicable_runtime_min,
            "adjusted_lateness_min": adjusted_by_id[trip.trip_id].adjusted_lateness_min,
            "event_adjustment_min": adjusted_by_id[trip.trip_id].event_adjustment_min,
            "adjustment_status": adjusted_by_id[trip.trip_id].adjustment_status,
            "event_id": adjusted_by_id[trip.trip_id].event_id,
            "adjustment_reason": adjusted_by_id[trip.trip_id].adjustment_reason,
        }
        for trip in raw.trips
        if trip.trip_id in route_trip_ids
    ]
    excluded = [
        {"trip_id": trip.trip_id, "quality_flags": list(trip.quality_flags)}
        for trip in preprocess_bundle(
            load_bundle(Path(data_dir) if data_dir else DEFAULT_DATA_DIR),
            validate_bundle(load_bundle(Path(data_dir) if data_dir else DEFAULT_DATA_DIR)),
        ).excluded_trips
        if trip.route == route
    ]
    return {"route": matching[0], "trip_evidence": trip_evidence, "excluded_trips": excluded}


@mcp.tool()
def get_data_quality(data_dir: str | None = None) -> dict[str, Any]:
    """Return validation findings and excluded rows without running Gemini."""

    bundle = load_bundle(Path(data_dir) if data_dir else DEFAULT_DATA_DIR)
    validation = validate_bundle(bundle)
    processed = preprocess_bundle(bundle, validation)
    return {
        "trip_rows_loaded": validation.trip_rows,
        "schedule_rows_loaded": validation.schedule_rows,
        "usable_trip_rows": len(processed.usable_trips),
        "excluded_trip_rows": len(processed.excluded_trips),
        "validation_issue_counts": validation.counts_by_code,
        "excluded_trips": [
            {"trip_id": trip.trip_id, "quality_flags": list(trip.quality_flags)}
            for trip in processed.excluded_trips
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Cityflo MCP server")
    parser.add_argument("--transport", choices=["stdio"], default="stdio")
    args = parser.parse_args()
    mcp.run(transport=args.transport)


if __name__ == "__main__":
    main()

