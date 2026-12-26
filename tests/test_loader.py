import tempfile
import unittest
from pathlib import Path

from cityflo_mcp.loader import DataLoadError, load_bundle
from cityflo_mcp.preprocessing import preprocess_bundle
from cityflo_mcp.validation import validate_bundle
from cityflo_mcp.lateness import calculate_raw_lateness
from cityflo_mcp.ops_events import interpret_ops_events
from cityflo_mcp.ops_events import OperationalEvent, OpsEventInterpretation
from cityflo_mcp.event_adjustments import apply_event_adjustments
from cityflo_mcp.analysis import analyze_routes
from cityflo_mcp.artifacts import write_decision_artifacts


class LoadBundleTests(unittest.TestCase):
    def test_loads_the_provided_bundle_without_converting_values(self):
        bundle = load_bundle(Path(__file__).parents[1] / "data")

        self.assertEqual(bundle.trip_count, 5292)
        self.assertEqual(bundle.schedule_count, 2)
        self.assertEqual(bundle.trips[0]["scheduled_runtime_min"], "40")
        self.assertTrue(bundle.ops_log.startswith("Mon 06:10"))

    def test_missing_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "trips.csv").write_text("trip_id\n", encoding="utf-8")

            with self.assertRaises(DataLoadError) as error:
                load_bundle(root)

            self.assertIn("schedule", str(error.exception))

    def test_validation_and_preprocessing_preserve_bad_rows_as_exclusions(self):
        bundle = load_bundle(Path(__file__).parents[1] / "data")
        report = validate_bundle(bundle)
        processed = preprocess_bundle(bundle, report)

        self.assertEqual(report.counts_by_code["invalid_actual_arrival"], 24)
        self.assertEqual(report.counts_by_code["unusual_timezone_offset"], 1)
        self.assertEqual(report.counts_by_code.get("duplicate_trip_id", 0), 0)
        self.assertEqual(len(processed.usable_trips), 5250)
        self.assertEqual(len(processed.excluded_trips), 42)

        invalid = next(trip for trip in processed.excluded_trips if trip.trip_id == "T1-00136")
        self.assertIn("invalid_actual_arrival", invalid.quality_flags)

        offset_row = next(trip for trip in processed.usable_trips if trip.trip_id == "T1-02864")
        self.assertIn("unusual_timezone_offset", offset_row.quality_flags)
        self.assertEqual(offset_row.status, "usable")

    def test_calculates_signed_raw_lateness_and_rider_delay(self):
        bundle = load_bundle(Path(__file__).parents[1] / "data")
        processed = preprocess_bundle(bundle, validate_bundle(bundle))
        result = calculate_raw_lateness(processed)

        self.assertEqual(len(result.trips), 5250)
        self.assertEqual(len(result.excluded_trip_ids), 42)

        first = next(trip for trip in result.trips if trip.trip_id == "T1-00001")
        self.assertEqual(first.applicable_runtime_min, 40)
        self.assertEqual(first.runtime_source, "trips.csv")
        self.assertEqual(first.raw_lateness_min, 1.0)
        self.assertEqual(first.passenger_delay_min, 1.0)

        r14_before = next(
            trip for trip in result.trips
            if trip.route == "R-14" and trip.scheduled_departure.date().isoformat() < "2026-08-05"
        )
        r14_after = next(
            trip for trip in result.trips
            if trip.route == "R-14" and trip.scheduled_departure.date().isoformat() >= "2026-08-05"
        )
        self.assertEqual(r14_before.runtime_source, "trips.csv")
        self.assertEqual(r14_after.applicable_runtime_min, 53)
        self.assertEqual(r14_after.runtime_source, "schedule_v2.csv / REC-114")

        early_arrival = next(trip for trip in result.trips if trip.raw_lateness_min < 0)
        self.assertEqual(early_arrival.passenger_delay_min, 0.0)

    def test_ops_event_interpreter_validates_gemini_structured_output(self):
        class FakeResponse:
            text = (
                '{"events": [{"event_id": "OPS-001", "day_of_week": "Wed", '
                '"date": "2026-08-05", "start_time_local": "06:40", '
                '"end_time_local": null, "time_basis": "explicit", '
                '"scope": "western corridor", "cause_category": "waterlogging", '
                '"reported_effect_min": 35, "effect_type": "fixed_estimate", '
                '"confidence": "high", "source_reference": "ops_log.txt line 3"}], '
                '"model_note": "One numeric effect was explicitly reported."}'
            )

        class FakeModels:
            def generate_content(self, **kwargs):
                self.kwargs = kwargs
                return FakeResponse()

        class FakeClient:
            models = FakeModels()

        interpretation = interpret_ops_events(
            "Wed 06:40 waterlogged, diverted ~35min all AM",
            week_start=__import__("datetime").date(2026, 8, 3),
            client=FakeClient(),
        )

        self.assertEqual(len(interpretation.events), 1)
        self.assertEqual(interpretation.events[0].reported_effect_min, 35)
        self.assertEqual(interpretation.events[0].effect_type, "fixed_estimate")

    def test_applies_only_numeric_events_with_resolved_scope_and_time(self):
        bundle = load_bundle(Path(__file__).parents[1] / "data")
        processed = preprocess_bundle(bundle, validate_bundle(bundle))
        raw = calculate_raw_lateness(processed)
        interpretation = OpsEventInterpretation(
            events=[
                OperationalEvent(
                    event_id="OPS-WED-AM",
                    day_of_week="Wed",
                    date="2026-08-05",
                    start_time_local="06:00",
                    end_time_local="12:00",
                    time_basis="inferred",
                    scope="western corridor",
                    affected_routes=["R-01"],
                    cause_category="waterlogging",
                    reported_effect_min=35,
                    effect_type="fixed_estimate",
                    confidence="high",
                    source_reference="ops_log.txt line 3",
                ),
                OperationalEvent(
                    event_id="OPS-WED-EVE",
                    day_of_week="Wed",
                    date="2026-08-05",
                    start_time_local="18:20",
                    end_time_local=None,
                    time_basis="explicit",
                    scope="city-wide",
                    cause_category="festival_crowd",
                    reported_effect_min=None,
                    effect_type="qualitative_only",
                    confidence="medium",
                    source_reference="ops_log.txt line 4",
                ),
            ],
            model_note="Test interpretation",
        )

        adjusted = apply_event_adjustments(raw.trips, interpretation)
        candidate = next(
            trip for trip in adjusted.trips
            if trip.route == "R-01"
            and trip.scheduled_departure.date().isoformat() == "2026-08-05"
            and trip.scheduled_departure.time().isoformat() < "12:00:00"
        )
        self.assertEqual(candidate.adjustment_status, "adjusted")
        self.assertEqual(candidate.event_adjustment_min, 35.0)
        self.assertEqual(
            candidate.adjusted_lateness_min,
            max(candidate.raw_lateness_min - 35.0, 0.0),
        )
        self.assertIn("OPS-WED-EVE", adjusted.unapplied_event_ids)

    def test_does_not_guess_corridor_membership(self):
        raw = [
            type("Trip", (), {
                "trip_id": "T",
                "route": "R-01",
                "scheduled_departure": __import__("datetime").datetime(2026, 8, 5, 8, 0),
                "raw_lateness_min": 40.0,
            })()
        ]
        interpretation = OpsEventInterpretation(
            events=[
                OperationalEvent(
                    event_id="OPS-CORRIDOR",
                    date="2026-08-05",
                    start_time_local="06:00",
                    end_time_local="12:00",
                    scope="western corridor",
                    cause_category="waterlogging",
                    reported_effect_min=35,
                    effect_type="fixed_estimate",
                    confidence="high",
                    source_reference="ops_log.txt line 3",
                )
            ],
            model_note="Test interpretation",
        )
        adjusted = apply_event_adjustments(raw, interpretation)
        self.assertEqual(adjusted.trips[0].event_adjustment_min, 0.0)
        self.assertEqual(adjusted.unapplied_event_ids, ("OPS-CORRIDOR",))

    def test_route_analysis_returns_verdicts_and_worst_three(self):
        bundle = load_bundle(Path(__file__).parents[1] / "data")
        processed = preprocess_bundle(bundle, validate_bundle(bundle))
        raw = calculate_raw_lateness(processed)
        analysis = analyze_routes(
            raw,
            OpsEventInterpretation(events=[], model_note="No context"),
        )

        self.assertEqual(len(analysis.routes), 40)
        self.assertEqual(len(analysis.worst_three), 3)
        self.assertTrue(all(route.verdict in {"late", "not_late", "borderline"} for route in analysis.routes))
        self.assertTrue(all(route.usable_trip_count > 0 for route in analysis.routes))

    def test_decision_artifacts_are_recreated_deterministically(self):
        import tempfile

        bundle = load_bundle(Path(__file__).parents[1] / "data")
        processed = preprocess_bundle(bundle, validate_bundle(bundle))
        raw = calculate_raw_lateness(processed)
        result = analyze_routes(
            raw,
            OpsEventInterpretation(events=[], model_note="No context"),
        ).to_dict()
        result["data_quality"] = {"trip_rows_loaded": 5292, "usable_trip_rows": 5250, "excluded_trip_rows": 42, "validation_issue_counts": {}}

        with tempfile.TemporaryDirectory() as directory:
            first, ledger = write_decision_artifacts(result, directory, transcript_decisions=[])
            first_text = first.read_text(encoding="utf-8")
            ledger.write_text("stale", encoding="utf-8")
            write_decision_artifacts(result, directory, transcript_decisions=[])
            self.assertEqual(first_text, first.read_text(encoding="utf-8"))
            self.assertEqual(ledger.read_text(encoding="utf-8"), "")


if __name__ == "__main__":
    unittest.main()

