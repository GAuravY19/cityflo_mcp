"""Timestamp and numeric preprocessing for validated Cityflo input."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from .loader import DataBundle
from .validation import DEFAULT_TIMEZONE_OFFSET, ValidationIssue, ValidationReport


MUMBAI_TZ = timezone(timedelta(hours=5, minutes=30), name="Asia/Kolkata")


@dataclass(frozen=True)
class ProcessedTrip:
    """A typed trip record plus its data-quality state."""

    trip_id: str
    route: str
    vehicle_series: str
    scheduled_departure: datetime | None
    scheduled_runtime_min: float | None
    actual_arrival: datetime | None
    tz_offset: str
    observed_runtime_min: float | None
    status: str
    quality_flags: tuple[str, ...]


@dataclass(frozen=True)
class ProcessedSchedule:
    route: str
    revised_runtime_min: float | None
    effective_date: date | None
    note: str
    status: str
    quality_flags: tuple[str, ...]


@dataclass(frozen=True)
class PreprocessedData:
    trips: tuple[ProcessedTrip, ...]
    schedule: tuple[ProcessedSchedule, ...]
    ops_log: str

    @property
    def usable_trips(self) -> tuple[ProcessedTrip, ...]:
        return tuple(trip for trip in self.trips if trip.status == "usable")

    @property
    def excluded_trips(self) -> tuple[ProcessedTrip, ...]:
        return tuple(trip for trip in self.trips if trip.status == "excluded")


def preprocess_bundle(
    bundle: DataBundle, report: ValidationReport | None = None
) -> PreprocessedData:
    """Convert raw rows into typed records while preserving exclusions.

    Rows with errors that prevent safe time arithmetic are marked excluded.
    Warnings, such as an unusual timezone offset, remain usable but are carried
    as quality flags for later lateness and confidence calculations.
    """

    report = report or _empty_report(bundle)
    processed_trips = tuple(
        _preprocess_trip(row, report.for_trip(row.get("trip_id", "")))
        for row in bundle.trips
    )
    processed_schedule = tuple(_preprocess_schedule(row) for row in bundle.schedule)
    return PreprocessedData(
        trips=processed_trips,
        schedule=processed_schedule,
        ops_log=bundle.ops_log,
    )


def _preprocess_trip(row: dict[str, str], issues: tuple[ValidationIssue, ...]) -> ProcessedTrip:
    trip_id = row.get("trip_id", "")
    flags = tuple(issue.code for issue in issues)
    scheduled = _parse_scheduled(row.get("scheduled_departure", ""))
    actual = _parse_actual(row.get("actual_arrival", ""), row.get("tz_offset", ""))
    runtime = _parse_positive_float(row.get("scheduled_runtime_min", ""))

    blocking_codes = {
        "missing_required_value",
        "invalid_scheduled_departure",
        "invalid_actual_arrival",
        "invalid_scheduled_runtime",
        "duplicate_trip_id",
    }
    blocking = any(issue.code in blocking_codes for issue in issues)

    observed_runtime = None
    if scheduled is not None and actual is not None:
        observed_runtime = (actual - scheduled).total_seconds() / 60
        if observed_runtime < 0:
            flags = (*flags, "arrival_before_departure")
            blocking = True

    return ProcessedTrip(
        trip_id=trip_id,
        route=row.get("route", ""),
        vehicle_series=row.get("vehicle_series", ""),
        scheduled_departure=scheduled,
        scheduled_runtime_min=runtime,
        actual_arrival=actual,
        tz_offset=row.get("tz_offset", ""),
        observed_runtime_min=observed_runtime,
        status="excluded" if blocking else "usable",
        quality_flags=tuple(dict.fromkeys(flags)),
    )


def _preprocess_schedule(row: dict[str, str]) -> ProcessedSchedule:
    runtime = _parse_positive_float(row.get("revised_runtime_min", ""))
    try:
        effective = date.fromisoformat(row.get("effective_date", ""))
    except (TypeError, ValueError):
        effective = None

    flags: list[str] = []
    if runtime is None:
        flags.append("invalid_revised_runtime")
    if effective is None:
        flags.append("invalid_effective_date")

    return ProcessedSchedule(
        route=row.get("route", ""),
        revised_runtime_min=runtime,
        effective_date=effective,
        note=row.get("note", ""),
        status="usable" if not flags else "excluded",
        quality_flags=tuple(flags),
    )


def _parse_scheduled(value: str) -> datetime | None:
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M").replace(tzinfo=MUMBAI_TZ)
    except (TypeError, ValueError):
        return None


def _parse_actual(value: str, offset: str) -> datetime | None:
    try:
        return datetime.fromisoformat(f"{value}{offset}").astimezone(MUMBAI_TZ)
    except (TypeError, ValueError):
        return None


def _parse_positive_float(value: str) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def _empty_report(bundle: DataBundle) -> ValidationReport:
    return ValidationReport(
        issues=(), trip_rows=len(bundle.trips), schedule_rows=len(bundle.schedule)
    )

