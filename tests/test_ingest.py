import io, json, tempfile, unittest, zipfile
from pathlib import Path
from app.ingest import ingest, IngestError
from app.collectors.csv_collector import CsvCollector
from tests.test_pbix import make_legacy


class TestIngest(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())

    def test_csv_semicolon(self):
        body = b"Dataset;Status;Start;End;Error\nSales;Failed;2026-12-03T02:00:00Z;2026-12-03T02:02:00Z;bad credentials\n"
        r = ingest(body, "a.csv", self.d)
        self.assertEqual(r["kind"], "refresh")
        self.assertEqual(CsvCollector(self.d).get_refresh_history()[0]["status"], "Failed")

    def test_power_bi_api_json(self):
        data = {"value": [{"requestId": "1", "refreshType": "Scheduled", "startTime": "2026-12-03T02:00:00.5Z",
                           "endTime": "2026-12-03T02:03:00.5Z", "status": "Failed",
                           "serviceExceptionJson": "{\"errorCode\":\"ModelRefreshFailed_CredentialsNotSpecified\"}"}]}
        r = ingest(json.dumps(data).encode(), "Sales Model.json", self.d)
        self.assertEqual(r["kind"], "refresh")
        row = CsvCollector(self.d).get_refresh_history()[0]
        self.assertEqual(row["dataset"], "Sales Model")
        self.assertIn("Credentials", row["error"])

    def test_excel(self):
        from openpyxl import Workbook
        wb = Workbook(); ws = wb.active
        ws.append(["Pipeline", "Status", "Start", "Failed Activity", "Error"])
        ws.append(["Load", "Failed", "2026-12-03T01:00:00Z", "Copy", "Column X not found"])
        buf = io.BytesIO(); wb.save(buf)
        r = ingest(buf.getvalue(), "runs.xlsx", self.d)
        self.assertEqual(r["kind"], "excel")
        self.assertEqual(CsvCollector(self.d).get_pipeline_runs()[0]["status"], "Failed")

    def test_pbix(self):
        r = ingest(make_legacy(), "demo.pbix", self.d)
        self.assertEqual(r["kind"], "pbix")
        self.assertEqual(len(CsvCollector(self.d).get_report_findings()), 1)

    def test_business_csv_goes_to_quality_check(self):
        r = ingest(b"OrderID,Revenue,Region\n1,10,N\n2,20,S\n", "sales.csv", self.d)
        self.assertEqual(r["kind"], "data")
        from app.collectors.csv_collector import CsvCollector
        self.assertEqual(CsvCollector(self.d).get_quality_findings()[0]["rows"], 2)

    def test_single_column_text_rejected(self):
        with self.assertRaises(IngestError):
            ingest(b"just some words\nmore words\n", "notes.txt", self.d)

    def test_stray_carriage_return_does_not_crash(self):
        with self.assertRaises(IngestError):
            ingest(b"\\x89PNG\rIHDR\n1,2\n", "weird.dat", self.d)

    def test_unsupported_types(self):
        with self.assertRaises(IngestError):
            ingest(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", "pic.png", self.d)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("word/document.xml", "<x/>")
        with self.assertRaises(IngestError):
            ingest(buf.getvalue(), "doc.docx", self.d)
        with self.assertRaises(IngestError):
            ingest(b"", "empty.csv", self.d)


if __name__ == "__main__":
    unittest.main()
