"""Raw-input validation for the Cityflo analysis pipeline."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from typing import Iterable, Mapping

from .loader import DataBundle


DEFAULT_TIMEZONE_OFFSET = "+05:30"


@dataclass(frozen=True)
class ValidationIssue:
    """A validation finding attached to a source row or file."""

    code: str
    severity: str
    source: str
    message: str
    trip_id: str | None = None
    field: str | None = None


@dataclass(frozen=True)
class ValidationReport:
    """All validation findings and counts for one loaded bundle."""

    issues: tuple[ValidationIssue, ...]
    trip_rows: int
    schedule_rows: int

    @property
    def error_count(self) -> int:
        return sum(issue.severity == "error" for issue in self.issues)

    @property
    def warning_count(self) -> int:
        return sum(issue.severity == "warning" for issue in self.issues)

    @property
    def counts_by_code(self) -> dict[str, int]:
        return dict(Counter(issue.code for issue in self.issues))

    def for_trip(self, trip_id: str) -> tuple[ValidationIssue, ...]:
        return tuple(issue for issue in self.issues if issue.trip_id == trip_id)


def validate_bundle(bundle: DataBundle) -> ValidationReport:
    """Validate raw values without changing or dropping any rows.

    Validation is intentionally separate from preprocessing. The report says
    what is wrong; preprocessing decides which rows can safely become typed
    analytical records and retains the rest as excluded records.
    """

    issues: list[ValidationIssue] = []
    trip_ids: Counter[str] = Counter()

    for row in bundle.trips:
        trip_id = row.get("trip_id", "")
        trip_ids[trip_id] += 1
        for field in (
            "trip_id",
            "route",
            "vehicle_series",
            "scheduled_departure",
            "scheduled_runtime_min",
            "actual_arrival",
            "tz_offset",
        ):
            if not row.get(field, "").strip():
                issues.append(
                    ValidationIssue(
                        code="missing_required_value",
                        severity="error",
                        source="trips.csv",
                        trip_id=trip_id or None,
                        field=field,
                        message=f"Required field {field!r} is blank",
                    )
                )

        scheduled = _parse_scheduled_departure(row.get("scheduled_departure", ""))
        if scheduled is None and row.get("scheduled_departure", "").strip():
            issues.append(
                ValidationIssue(
                    code="invalid_scheduled_departure",
                    severity="error",
                    source="trips.csv",
                    trip_id=trip_id or None,
                    field="scheduled_departure",
                    message="Expected local timestamp YYYY-MM-DD HH:MM",
                )
            )

        actual = _parse_actual_arrival(
            row.get("actual_arrival", ""), row.get("tz_offset", "")
        )
        if actual is None and row.get("actual_arrival", "").strip():
            issues.append(
                ValidationIssue(
                    code="invalid_actual_arrival",
                    severity="error",
                    source="trips.csv",
                    trip_id=trip_id or None,
                    field="actual_arrival",
                    message="Actual arrival is not a valid timestamp with its offset",
                )
            )

        try:
            runtime = float(row.get("scheduled_runtime_min", ""))
            if runtime <= 0:
                raise ValueError
        except ValueError:
            issues.append(
                ValidationIssue(
                    code="invalid_scheduled_runtime",
                    severity="error",
                    source="trips.csv",
                    trip_id=trip_id or None,
                    field="scheduled_runtime_min",
                    message="Scheduled runtime must be a positive number",
                )
            )

        if row.get("tz_offset", "") and row.get("tz_offset") != DEFAULT_TIMEZONE_OFFSET:
            issues.append(
                ValidationIssue(
                    code="unusual_timezone_offset",
                    severity="warning",
                    source="trips.csv",
                    trip_id=trip_id or None,
                    field="tz_offset",
                    message=(
                        f"Device offset {row['tz_offset']!r} differs from the dominant "
                        f"offset {DEFAULT_TIMEZONE_OFFSET!r}"
                    ),
                )
            )

    for trip_id, count in trip_ids.items():
        if trip_id and count > 1:
            issues.append(
                ValidationIssue(
                    code="duplicate_trip_id",
                    severity="error",
                    source="trips.csv",
                    trip_id=trip_id,
                    message=f"trip_id occurs {count} times",
                )
            )

    for row in bundle.schedule:
        route = row.get("route", "")
        try:
            runtime = float(row.get("revised_runtime_min", ""))
            if runtime <= 0:
                raise ValueError
        except ValueError:
            issues.append(
                ValidationIssue(
                    code="invalid_revised_runtime",
                    severity="error",
                    source="schedule_v2.csv",
                    field="revised_runtime_min",
                    message=f"Route {route or '<blank>'} has a non-positive revised runtime",
                )
            )

        try:
            date.fromisoformat(row.get("effective_date", ""))
        except ValueError:
            issues.append(
                ValidationIssue(
                    code="invalid_effective_date",
                    severity="error",
                    source="schedule_v2.csv",
                    field="effective_date",
                    message=f"Route {route or '<blank>'} has an invalid effective date",
                )
            )

    return ValidationReport(
        issues=tuple(issues),
        trip_rows=len(bundle.trips),
        schedule_rows=len(bundle.schedule),
    )


def _parse_scheduled_departure(value: str) -> datetime | None:
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return None


def _parse_actual_arrival(value: str, offset: str) -> datetime | None:
    try:
        return datetime.fromisoformat(f"{value}{offset}")
    except (TypeError, ValueError):
        return None

