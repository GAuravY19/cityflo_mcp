"""Deterministic raw trip-lateness calculations."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from .preprocessing import PreprocessedData, ProcessedTrip


@dataclass(frozen=True)
class RawTripLateness:
    """Raw schedule comparison for one usable trip.

    ``raw_lateness_min`` is signed: a negative value means the vehicle arrived
    before the calculated scheduled arrival. ``passenger_delay_min`` is the
    rider-facing value and floors early arrivals at zero.
    """

    trip_id: str
    route: str
    scheduled_departure: datetime
    actual_arrival: datetime
    applicable_runtime_min: float
    runtime_source: str
    scheduled_arrival: datetime
    raw_lateness_min: float
    passenger_delay_min: float


@dataclass(frozen=True)
class RawLatenessResult:
    """Raw lateness records and the input rows not eligible for calculation."""

    trips: tuple[RawTripLateness, ...]
    excluded_trip_ids: tuple[str, ...]


def calculate_raw_lateness(data: PreprocessedData) -> RawLatenessResult:
    """Calculate raw lateness for every usable preprocessed trip.

    A schedule row is selected by route and latest ``effective_date`` that is
    not after the trip date. The supplied schedule file is the operational
    representation of REC-114, so its runtime replaces the export runtime for
    matching trips. No operations-log adjustment is applied here.
    """

    schedule_by_route: dict[str, list] = {}
    for schedule in data.schedule:
        if schedule.status == "usable" and schedule.effective_date is not None:
            schedule_by_route.setdefault(schedule.route, []).append(schedule)

    for rows in schedule_by_route.values():
        rows.sort(key=lambda row: row.effective_date)

    results: list[RawTripLateness] = []
    excluded: list[str] = []

    for trip in data.trips:
        if trip.status != "usable":
            excluded.append(trip.trip_id)
            continue

        # These fields are guaranteed by the usable status, but the guard
        # keeps this stage safe if it is called with a hand-built record.
        if (
            trip.scheduled_departure is None
            or trip.actual_arrival is None
            or trip.scheduled_runtime_min is None
        ):
            excluded.append(trip.trip_id)
            continue

        schedule = _schedule_for_trip(trip, schedule_by_route.get(trip.route, ()))
        if schedule is None:
            runtime = trip.scheduled_runtime_min
            source = "trips.csv"
        else:
            runtime = schedule.revised_runtime_min
            source = "schedule_v2.csv / REC-114"

        if runtime is None:
            excluded.append(trip.trip_id)
            continue

        scheduled_arrival = trip.scheduled_departure + timedelta(minutes=runtime)
        raw_lateness = (
            trip.actual_arrival - scheduled_arrival
        ).total_seconds() / 60

        results.append(
            RawTripLateness(
                trip_id=trip.trip_id,
                route=trip.route,
                scheduled_departure=trip.scheduled_departure,
                actual_arrival=trip.actual_arrival,
                applicable_runtime_min=runtime,
                runtime_source=source,
                scheduled_arrival=scheduled_arrival,
                raw_lateness_min=raw_lateness,
                passenger_delay_min=max(raw_lateness, 0.0),
            )
        )

    return RawLatenessResult(
        trips=tuple(results),
        excluded_trip_ids=tuple(excluded),
    )


def _schedule_for_trip(trip: ProcessedTrip, schedules: list) -> object | None:
    eligible = [
        schedule
        for schedule in schedules
        if schedule.effective_date is not None
        and schedule.effective_date <= trip.scheduled_departure.date()
    ]
    return eligible[-1] if eligible else None

