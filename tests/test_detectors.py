import unittest
from app.detectors import refresh_detector, pipeline_detector, capacity_detector
from app.collectors.sample_collector import SampleCollector


class TestDetectors(unittest.TestCase):
    def setUp(self):
        self.c = SampleCollector()

    def test_refresh_failures_found(self):
        alerts = refresh_detector.detect(self.c.get_refresh_history())
        names = [a.item_name for a in alerts if a.severity == "critical"]
        self.assertIn("Sales Dataset", names)
        self.assertIn("Finance Dataset", names)

    def test_repeat_failures_counted(self):
        alerts = refresh_detector.detect(self.c.get_refresh_history())
        sales = [a for a in alerts if a.item_name == "Sales Dataset"][0]
        self.assertEqual(sales.failure_count, 2)

    def test_slow_refresh_found(self):
        alerts = refresh_detector.detect(self.c.get_refresh_history())
        self.assertTrue(any(a.severity == "warning" and a.item_name == "HR Dataset" for a in alerts))

    def test_pipeline_failure(self):
        alerts = pipeline_detector.detect(self.c.get_pipeline_runs())
        self.assertEqual(len(alerts), 1)

    def test_capacity_levels(self):
        alerts = capacity_detector.detect(self.c.get_capacity_metrics())
        self.assertEqual(sorted(a.severity for a in alerts), ["critical", "warning"])


if __name__ == "__main__":
    unittest.main()


class TestCsvCollector(unittest.TestCase):
    def test_csv_reads_and_detects(self):
        import tempfile, pathlib
        from app.collectors.csv_collector import CsvCollector
        d = pathlib.Path(tempfile.mkdtemp())
        (d / "refresh_history.csv").write_text(
            "dataset,status,start_time,end_time,duration_minutes,error\n"
            "Sales,failed,2026-12-03T02:00:00Z,2026-12-03T02:03:00Z,,Invalid credentials\n",
            encoding="utf-8")
        rows = CsvCollector(d).get_refresh_history()
        self.assertEqual(rows[0]["status"], "Failed")          # normalised
        self.assertEqual(rows[0]["duration_minutes"], 3.0)     # calculated
        self.assertEqual(len(refresh_detector.detect(rows)), 1)
        self.assertEqual(CsvCollector(d).get_pipeline_runs(), [])   # missing file = empty


class TestImportDetection(unittest.TestCase):
    def test_detect_kinds_with_flexible_headers(self):
        from app.collectors.csv_collector import detect_kind
        self.assertEqual(detect_kind(["Dataset Name", "Status", "Start", "End", "Error Message"]), "refresh")
        self.assertEqual(detect_kind(["Pipeline Name", "Status", "Failed Activity"]), "pipeline")
        self.assertEqual(detect_kind(["Capacity Name", "Timestamp", "CU %", "Top Item"]), "capacity")
        self.assertIsNone(detect_kind(["foo", "bar"]))
