"""Route aggregation, verdicts, ranking, and evidence formatting."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from statistics import median
from typing import Any, Mapping, Sequence

from .event_adjustments import AdjustedTripLateness, EventAdjustmentResult, apply_event_adjustments
from .lateness import RawLatenessResult
from .ops_events import OpsEventInterpretation


@dataclass(frozen=True)
class RouteSummary:
    route: str
    verdict: str
    usable_trip_count: int
    passenger_median_delay_min: float
    passenger_p90_delay_min: float
    passenger_late_rate: float
    adjusted_median_lateness_min: float
    adjusted_p90_lateness_min: float
    adjusted_late_rate: float
    persistent_late_days: int
    observed_days: int
    worst_day_share: float
    applied_event_ids: tuple[str, ...]
    supporting_trip_ids: tuple[str, ...]
    daily_metrics: tuple[dict[str, Any], ...]


@dataclass(frozen=True)
class RouteAnalysis:
    rule: dict[str, Any]
    routes: tuple[RouteSummary, ...]
    worst_three: tuple[str, ...]
    event_ids_not_applied: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule": self.rule,
            "routes": [asdict(route) for route in self.routes],
            "worst_three": list(self.worst_three),
            "event_ids_not_applied": list(self.event_ids_not_applied),
        }


def analyze_routes(
    raw: RawLatenessResult,
    events: OpsEventInterpretation,
    *,
    late_threshold_min: float = 5.0,
    route_scope_map: Mapping[str, Sequence[str]] | None = None,
    top_n: int = 3,
) -> RouteAnalysis:
    """Apply event adjustments, aggregate routes, classify, and rank."""

    adjusted = apply_event_adjustments(
        raw.trips,
        events,
        route_scope_map=route_scope_map,
    )
    raw_by_id = {trip.trip_id: trip for trip in raw.trips}
    by_route: dict[str, list[AdjustedTripLateness]] = {}
    for trip in adjusted.trips:
        by_route.setdefault(trip.route, []).append(trip)

    summaries = [
        _summarize_route(route, trips, raw_by_id, late_threshold_min)
        for route, trips in by_route.items()
    ]
    summaries.sort(key=lambda item: _ranking_key(item))

    return RouteAnalysis(
        rule={
            "late_threshold_min": late_threshold_min,
            "late_verdict": (
                "adjusted median > threshold AND adjusted late rate >= 30% "
                "AND persistent late days >= 2"
            ),
            "not_late_verdict": (
                "adjusted median <= threshold AND adjusted late rate < 30%"
            ),
            "ranking": [
                "adjusted median descending",
                "adjusted late rate descending",
                "adjusted p90 descending",
                "persistent late days descending",
                "usable trip count descending",
            ],
        },
        routes=tuple(summaries),
        worst_three=tuple(route.route for route in summaries[:top_n]),
        event_ids_not_applied=adjusted.unapplied_event_ids,
    )


def _summarize_route(
    route: str,
    trips: list[AdjustedTripLateness],
    raw_by_id: Mapping[str, Any],
    threshold: float,
) -> RouteSummary:
    passenger_values = [raw_by_id[trip.trip_id].passenger_delay_min for trip in trips]
    adjusted_values = [trip.adjusted_lateness_min for trip in trips]
    passenger_late_rate = _rate(passenger_values, threshold)
    adjusted_late_rate = _rate(adjusted_values, threshold)

    daily: dict[date, list[float]] = {}
    for trip in trips:
        daily.setdefault(trip.scheduled_departure.date(), []).append(trip.adjusted_lateness_min)
    daily_medians = {day: median(values) for day, values in daily.items()}
    persistent_days = sum(value > threshold for value in daily_medians.values())

    total_adjusted = sum(adjusted_values)
    worst_day_total = max(
        (sum(values) for values in _group_by_day(trips).values()),
        default=0.0,
    )
    worst_day_share = worst_day_total / total_adjusted if total_adjusted else 0.0

    if (
        median(adjusted_values) > threshold
        and adjusted_late_rate >= 0.30
        and persistent_days >= 2
    ):
        verdict = "late"
    elif median(adjusted_values) <= threshold and adjusted_late_rate < 0.30:
        verdict = "not_late"
    else:
        verdict = "borderline"

    evidence = sorted(
        trips,
        key=lambda trip: (trip.adjusted_lateness_min, trip.raw_lateness_min, trip.trip_id),
        reverse=True,
    )[:5]
    daily_metrics = tuple(
        {
            "date": day.isoformat(),
            "trip_count": len(values),
            "adjusted_median_lateness_min": round(median(values), 3),
            "adjusted_late_rate": round(_rate(values, threshold), 4),
        }
        for day, values in sorted(_group_by_day(trips).items())
    )
    return RouteSummary(
        route=route,
        verdict=verdict,
        usable_trip_count=len(trips),
        passenger_median_delay_min=round(median(passenger_values), 3),
        passenger_p90_delay_min=round(_percentile(passenger_values, 0.90), 3),
        passenger_late_rate=round(passenger_late_rate, 4),
        adjusted_median_lateness_min=round(median(adjusted_values), 3),
        adjusted_p90_lateness_min=round(_percentile(adjusted_values, 0.90), 3),
        adjusted_late_rate=round(adjusted_late_rate, 4),
        persistent_late_days=persistent_days,
        observed_days=len(daily),
        worst_day_share=round(worst_day_share, 4),
        applied_event_ids=tuple(sorted({trip.event_id for trip in trips if trip.event_id})),
        supporting_trip_ids=tuple(trip.trip_id for trip in evidence),
        daily_metrics=daily_metrics,
    )


def _group_by_day(trips: Sequence[AdjustedTripLateness]) -> dict[date, list[float]]:
    grouped: dict[date, list[float]] = {}
    for trip in trips:
        grouped.setdefault(trip.scheduled_departure.date(), []).append(trip.adjusted_lateness_min)
    return grouped


def _rate(values: Sequence[float], threshold: float) -> float:
    return sum(value > threshold for value in values) / len(values) if values else 0.0


def _percentile(values: Sequence[float], percentile: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    position = (len(ordered) - 1) * percentile
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


def _ranking_key(summary: RouteSummary) -> tuple:
    return (
        -summary.adjusted_median_lateness_min,
        -summary.adjusted_late_rate,
        -summary.adjusted_p90_lateness_min,
        -summary.persistent_late_days,
        -summary.usable_trip_count,
        summary.route,
    )

