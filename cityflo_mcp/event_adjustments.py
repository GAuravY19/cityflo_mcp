"""Apply explicit operational-event adjustments to raw trip lateness."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from typing import Mapping, Sequence

from .lateness import RawTripLateness
from .ops_events import OperationalEvent, OpsEventInterpretation


@dataclass(frozen=True)
class AdjustedTripLateness:
    """Raw and context-adjusted lateness for one trip."""

    trip_id: str
    route: str
    scheduled_departure: datetime
    raw_lateness_min: float
    event_adjustment_min: float
    adjusted_lateness_min: float
    adjustment_status: str
    event_id: str | None
    adjustment_confidence: str | None
    adjustment_reason: str


@dataclass(frozen=True)
class EventAdjustmentResult:
    """Adjusted trip records plus events that could not be applied numerically."""

    trips: tuple[AdjustedTripLateness, ...]
    unapplied_event_ids: tuple[str, ...]


def apply_event_adjustments(
    raw_trips: Sequence[RawTripLateness],
    interpretation: OpsEventInterpretation,
    *,
    route_scope_map: Mapping[str, Sequence[str]] | None = None,
) -> EventAdjustmentResult:
    """Apply only defensible numeric event adjustments.

    An event is applicable when:

    * it has a date matching the trip;
    * its time window contains the trip's scheduled departure;
    * it has a numeric ``reported_effect_min`` and ``fixed_estimate`` type; and
    * its scope is city-wide, explicitly names the route, or is resolved by
      ``route_scope_map``.

    Qualitative events and unresolved corridor scopes remain visible in
    ``unapplied_event_ids`` and do not change any trip's number. If multiple
    numeric events match one trip, the largest adjustment is used to avoid
    double-counting overlapping causes.
    """

    applied_events: set[str] = set()
    output: list[AdjustedTripLateness] = []

    for trip in raw_trips:
        candidates: list[OperationalEvent] = []
        for event in interpretation.events:
            if _event_matches_trip(event, trip, route_scope_map):
                candidates.append(event)

        if not candidates:
            output.append(
                AdjustedTripLateness(
                    trip_id=trip.trip_id,
                    route=trip.route,
                    scheduled_departure=trip.scheduled_departure,
                    raw_lateness_min=trip.raw_lateness_min,
                    event_adjustment_min=0.0,
                    adjusted_lateness_min=max(trip.raw_lateness_min, 0.0),
                    adjustment_status="not_adjusted",
                    event_id=None,
                    adjustment_confidence=None,
                    adjustment_reason="No applicable numeric operational event",
                )
            )
            continue

        event = max(candidates, key=lambda item: (item.reported_effect_min or 0.0, item.event_id))
        adjustment = max(float(event.reported_effect_min or 0.0), 0.0)
        applied_events.add(event.event_id)
        output.append(
            AdjustedTripLateness(
                trip_id=trip.trip_id,
                route=trip.route,
                scheduled_departure=trip.scheduled_departure,
                raw_lateness_min=trip.raw_lateness_min,
                event_adjustment_min=adjustment,
                adjusted_lateness_min=max(trip.raw_lateness_min - adjustment, 0.0),
                adjustment_status="adjusted",
                event_id=event.event_id,
                adjustment_confidence=event.confidence,
                adjustment_reason=(
                    f"Applied {event.event_id}: {event.cause_category}; "
                    f"reported effect {adjustment:g} minutes"
                ),
            )
        )

    unapplied = tuple(
        event.event_id for event in interpretation.events if event.event_id not in applied_events
    )
    return EventAdjustmentResult(trips=tuple(output), unapplied_event_ids=unapplied)


def _event_matches_trip(
    event: OperationalEvent,
    trip: RawTripLateness,
    route_scope_map: Mapping[str, Sequence[str]] | None,
) -> bool:
    if event.effect_type != "fixed_estimate" or event.reported_effect_min is None:
        return False
    if event.date != trip.scheduled_departure.date():
        return False
    if not _time_matches(event, trip.scheduled_departure.time()):
        return False
    if event.affected_routes:
        return trip.route in event.affected_routes
    if _is_city_wide(event.scope):
        return True
    if route_scope_map:
        routes = route_scope_map.get(event.scope, ())
        return trip.route in routes
    return False


def _time_matches(event: OperationalEvent, departure: time) -> bool:
    start = _parse_time(event.start_time_local)
    end = _parse_time(event.end_time_local)
    if start is None and end is None:
        return False
    if start is not None and departure < start:
        return False
    if end is not None and departure > end:
        return False
    return True


def _parse_time(value: str | None) -> time | None:
    if not value:
        return None
    try:
        return time.fromisoformat(value)
    except ValueError:
        return None


def _is_city_wide(scope: str) -> bool:
    normalized = scope.casefold().replace("-", " ")
    return any(term in normalized for term in ("city wide", "citywide", "all routes", "system wide"))

