"""Load the input files for the Cityflo analysis pipeline.

This module deliberately performs no timestamp parsing, schedule application,
lateness calculation, or interpretation of the operations log. It is the raw
file-loading boundary for the later pipeline stages.
"""

from __future__ import annotations

import csv
import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping


TRIPS_FILE = "trips.csv"
SCHEDULE_FILE = "schedule_v2.csv"
OPS_LOG_FILE = "ops_log.txt"

TRIPS_COLUMNS = (
    "trip_id",
    "route",
    "vehicle_series",
    "scheduled_departure",
    "scheduled_runtime_min",
    "actual_arrival",
    "tz_offset",
    "scheduled_lateness_min",
)

SCHEDULE_COLUMNS = (
    "route",
    "revised_runtime_min",
    "effective_date",
    "note",
)


class DataLoadError(RuntimeError):
    """Raised when the input bundle cannot be loaded safely."""


@dataclass(frozen=True)
class DataBundle:
    """Raw inputs loaded from one data directory.

    CSV values remain strings intentionally. Type conversion belongs to the
    preprocessing stage so that the raw input can always be inspected.
    """

    data_dir: Path
    trips: tuple[Mapping[str, str], ...]
    schedule: tuple[Mapping[str, str], ...]
    ops_log: str

    @property
    def trip_count(self) -> int:
        return len(self.trips)

    @property
    def schedule_count(self) -> int:
        return len(self.schedule)


def load_bundle(data_dir: str | Path = "data") -> DataBundle:
    """Load the required Cityflo files from *data_dir*.

    The loader fails closed when a required file or required CSV column is
    missing. It does not reject malformed cell values yet; that is the next
    validation/preprocessing stage.
    """

    root = Path(data_dir).expanduser().resolve()
    paths = {
        "trips": root / TRIPS_FILE,
        "schedule": root / SCHEDULE_FILE,
        "ops_log": root / OPS_LOG_FILE,
    }

    missing = [name for name, path in paths.items() if not path.is_file()]
    if missing:
        names = ", ".join(missing)
        raise DataLoadError(f"Missing required input file(s) in {root}: {names}")

    trips = _read_csv(paths["trips"], TRIPS_COLUMNS)
    schedule = _read_csv(paths["schedule"], SCHEDULE_COLUMNS)

    try:
        ops_log = paths["ops_log"].read_text(encoding="utf-8")
    except OSError as exc:
        raise DataLoadError(f"Could not read {paths['ops_log']}: {exc}") from exc

    return DataBundle(
        data_dir=root,
        trips=tuple(trips),
        schedule=tuple(schedule),
        ops_log=ops_log,
    )


def _read_csv(path: Path, required_columns: tuple[str, ...]) -> list[dict[str, str]]:
    """Read a CSV while checking its header and preserving cell text."""

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                raise DataLoadError(f"CSV file has no header: {path}")

            actual = tuple(reader.fieldnames)
            missing = [column for column in required_columns if column not in actual]
            if missing:
                names = ", ".join(missing)
                raise DataLoadError(f"Missing column(s) in {path.name}: {names}")

            rows: list[dict[str, str]] = []
            for line_number, row in enumerate(reader, start=2):
                if None in row:
                    raise DataLoadError(
                        f"Unexpected extra CSV field in {path.name} at line {line_number}"
                    )
                rows.append({column: row.get(column, "") or "" for column in actual})
            return rows
    except DataLoadError:
        raise
    except (OSError, csv.Error) as exc:
        raise DataLoadError(f"Could not read {path}: {exc}") from exc


if __name__ == "__main__":
    
    parser = argparse.ArgumentParser(description="Load and inspect Cityflo input files")
    parser.add_argument("data_dir", nargs="?", default="data")
    args = parser.parse_args()

    bundle = load_bundle(args.data_dir)
    print(f"data_dir={bundle.data_dir}")
    print(f"trips={bundle.trip_count}")
    print(f"schedule_rows={bundle.schedule_count}")
    print(f"ops_log_chars={len(bundle.ops_log)}")

