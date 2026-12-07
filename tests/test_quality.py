import unittest
from app.collectors.quality_reader import analyze_table
from app.detectors import quality_detector

H = ["OrderID", "Region", "Revenue", "Quantity", "Status", "Notes"]
ROWS = [
    ["1", "North", "100", "2", "Done", "x"],
    ["2", "north ", "200", "-1", "Done", "x"],
    ["2", "South", "TBD", "3", "Done", "x"],
    ["3", "", "150", "1", "Done", "x"],
    ["3", "", "150", "1", "Done", "x"],
    ["4", "East", "90", "4", "Done", "x"],
]


class TestQuality(unittest.TestCase):
    def setUp(self):
        self.f = analyze_table(H, ROWS, "sales.csv")
        self.alerts = quality_detector.detect([self.f])
        self.msgs = " | ".join(f"{a.item_name}: {a.message}" for a in self.alerts)

    def test_duplicates_and_keys(self):
        self.assertEqual(self.f["duplicate_rows"], 1)
        self.assertEqual(self.f["duplicate_keys"]["count"], 2)   # IDs 2 and 3 repeat

    def test_missing_mixed_inconsistent_negative_constant(self):
        self.assertIn("Region: 33.3% missing", self.msgs)
        self.assertIn("Revenue: 1 text values", self.msgs)
        self.assertIn("'North' / 'north'", self.msgs)
        self.assertIn("Quantity: 1 negative", self.msgs)
        self.assertIn("Status: Every row has the same value", self.msgs)

    def test_all_alerts_explained_and_sourced(self):
        self.assertTrue(all(a.explanation and a.recommended_action and a.source == "sales.csv"
                            for a in self.alerts))

    def test_clean_file_has_no_alerts(self):
        f = analyze_table(["A", "B"], [["1", "x"], ["2", "y"], ["3", "z"], ["4", "w"], ["5", "v"]], "ok.csv")
        self.assertEqual(quality_detector.detect([f]), [])


if __name__ == "__main__":
    unittest.main()
