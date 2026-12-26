"""Gemini final-verdict adjudication over deterministic route evidence."""

from __future__ import annotations

import json
import os
from typing import Literal, Mapping, Sequence

from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError

from .event_adjustments import AdjustedTripLateness
from .ops_events import OpsEventInterpretation


class AdjudicatedRouteDecision(BaseModel):
    route: str
    verdict: Literal["late", "not_late", "borderline"]
    rank: int | None = None
    rule: str
    breaking_case_trip_id: str
    cost_and_payer: str
    what_would_change_my_mind: str
    rationale: str
    evidence_trip_ids: list[str] = Field(min_length=1)


class FinalAdjudication(BaseModel):
    overall_rule: str
    worst_three: list[str] = Field(min_length=3, max_length=3)
    route_decisions: list[AdjudicatedRouteDecision]
    important_uncertainties: list[str] = Field(default_factory=list)


class FinalAdjudicationError(RuntimeError):
    """Raised when Gemini cannot produce a valid evidence-grounded verdict."""


FINAL_INSTRUCTIONS = """You are the final decision-maker for Priya's Cityflo route review.

Use only the supplied deterministic metrics and trip evidence. Produce one
committed verdict for every route and rank exactly three worst routes.

Requirements:
- Do not recalculate timestamps or invent metrics.
- Do not invent route IDs, trip IDs, events, dates, or numeric values.
- The worst-three ranking must be defensible from the supplied evidence.
- Use 'late', 'not_late', or 'borderline'. You may disagree with the default
  deterministic classification, but explain the reason in rationale.
- For every worst-three or borderline route, fill rule, breaking_case_trip_id,
  cost_and_payer, what_would_change_my_mind, rationale, and evidence_trip_ids.
- breaking_case_trip_id and evidence_trip_ids must come from the supplied trip evidence.
- Keep cost discussion tied to Priya's stated incentives, refund queue, and rider impact.
- Return only JSON matching the requested schema.
"""


def adjudicate_routes(
    route_result: Mapping[str, object],
    adjusted_trips: Sequence[AdjustedTripLateness],
    events: OpsEventInterpretation,
) -> FinalAdjudication:
    """Ask Gemini for final route verdicts and validate every citation."""

    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise FinalAdjudicationError("GEMINI_API_KEY is not set for final adjudication.")

    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:  # pragma: no cover
        raise FinalAdjudicationError("google-genai is not installed.") from exc

    route_rows = route_result.get("routes", [])
    evidence_trip_ids = {
        trip_id
        for row in route_rows
        for trip_id in row.get("supporting_trip_ids", [])  # type: ignore[union-attr]
    }
    trip_rows = [
        {
            "trip_id": trip.trip_id,
            "route": trip.route,
            "scheduled_departure": trip.scheduled_departure.isoformat(),
            "raw_lateness_min": trip.raw_lateness_min,
            "event_adjustment_min": trip.event_adjustment_min,
            "adjusted_lateness_min": trip.adjusted_lateness_min,
            "event_id": trip.event_id,
        }
        for trip in adjusted_trips
        if trip.trip_id in evidence_trip_ids
    ]
    evidence = {
        "rule": route_result.get("rule", {}),
        "routes": route_rows,
        "trip_evidence": trip_rows,
        "ops_events": [event.model_dump(mode="json") for event in events.events],
    }
    prompt = (
        FINAL_INSTRUCTIONS
        + "\n\nEvidence JSON:\n"
        + json.dumps(evidence, ensure_ascii=False, separators=(",", ":"))
    )
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=30000),
    )
    try:
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0,
                response_mime_type="application/json",
                response_schema=FinalAdjudication,
            ),
        )
        text = getattr(response, "text", None)
        if not text:
            raise FinalAdjudicationError("Gemini returned an empty final-adjudication response.")
        adjudication = FinalAdjudication.model_validate_json(text)
    except FinalAdjudicationError:
        raise
    except (ValidationError, ValueError) as exc:
        raise FinalAdjudicationError(
            "Gemini final adjudication did not match the required schema."
        ) from exc
    except Exception as exc:  # pragma: no cover
        raise FinalAdjudicationError(f"Gemini final adjudication failed: {exc}") from exc

    _validate_against_evidence(adjudication, route_rows, adjusted_trips)
    return adjudication


def _validate_against_evidence(
    adjudication: FinalAdjudication,
    route_rows: object,
    adjusted_trips: Sequence[AdjustedTripLateness],
) -> None:
    routes = {row["route"] for row in route_rows}  # type: ignore[index]
    decisions = adjudication.route_decisions
    decision_routes = [decision.route for decision in decisions]
    if set(decision_routes) != routes or len(decision_routes) != len(routes):
        raise FinalAdjudicationError("Final adjudication did not contain exactly one decision per route.")
    if len(set(adjudication.worst_three)) != 3 or not set(adjudication.worst_three) <= routes:
        raise FinalAdjudicationError("Final adjudication contains an invalid worst-three ranking.")

    trip_ids = {trip.trip_id for trip in adjusted_trips}
    for decision in decisions:
        if decision.breaking_case_trip_id not in trip_ids:
            raise FinalAdjudicationError(
                f"{decision.route} cites unknown breaking trip {decision.breaking_case_trip_id}."
            )
        if not set(decision.evidence_trip_ids) <= trip_ids:
            raise FinalAdjudicationError(f"{decision.route} cites an unknown evidence trip.")
        if decision.route in adjudication.worst_three or decision.verdict == "borderline":
            required = (
                decision.rule,
                decision.cost_and_payer,
                decision.what_would_change_my_mind,
                decision.rationale,
            )
            if any(not value.strip() for value in required):
                raise FinalAdjudicationError(
                    f"{decision.route} is consequential but lacks a required defense field."
                )

