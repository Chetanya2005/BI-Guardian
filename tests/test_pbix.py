import io, json, unittest, zipfile
from app.collectors.pbix_reader import analyze_pbix
from app.detectors import report_detector


def _mashup(m_code: str) -> bytes:
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w") as z:
        z.writestr("Formulas/Section1.m", m_code)
    pkg = inner.getvalue()
    return (0).to_bytes(4, "little") + len(pkg).to_bytes(4, "little") + pkg + b"\x00" * 8


def make_legacy(n_visuals=25, with_m=True) -> bytes:
    visuals = [{"config": json.dumps({"singleVisual": {"visualType": "clusteredColumnChart"}})}
               for _ in range(n_visuals)]
    visuals += [{"config": json.dumps({"singleVisual": {"visualType": "slicer"}})} for _ in range(8)]
    visuals += [{"config": json.dumps({"singleVisual": {"visualType": "textbox"}})}]
    visuals += [{"config": json.dumps({"singleVisual": {"visualType": "myCustomViz123"}})}]
    layout = {"sections": [{"displayName": "Overview", "config": "{}", "visualContainers": visuals},
                           {"displayName": "Small", "config": "{}",
                            "visualContainers": visuals[:3]}]}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("Report/Layout", json.dumps(layout).encode("utf-16-le"))
        if with_m:
            z.writestr("DataMashup", _mashup(
                'section Section1;\nshared Sales = let\n'
                '  Source = Excel.Workbook(File.Contents("C:\\Users\\me\\sales.xlsx")),\n'
                '  Db = Sql.Database("srv", "db", [Query="select 1", Password=abc123])\n in Source;\n'))
    return buf.getvalue()


def make_pbir() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("Report/definition/pages/p1/page.json", json.dumps({"displayName": "Page One"}))
        for i in range(22):
            z.writestr(f"Report/definition/pages/p1/visuals/v{i}/visual.json",
                       json.dumps({"visual": {"visualType": "lineChart"}}))
    return buf.getvalue()


class TestPbix(unittest.TestCase):
    def test_legacy_pages_and_counts(self):
        r = analyze_pbix(make_legacy(), "demo.pbix")
        self.assertEqual(r["format"], "legacy")
        p = r["pages"][0]
        self.assertEqual(p["visuals"], 34)          # 25 charts + 8 slicers + 1 custom (textbox ignored)
        self.assertEqual(p["slicers"], 8)
        self.assertEqual(p["custom"], ["myCustomViz123"])

    def test_m_code_findings(self):
        r = analyze_pbix(make_legacy(), "demo.pbix")
        self.assertIn("Excel file", r["sources"])
        self.assertTrue(r["local_paths"])
        self.assertEqual(r["password_hits"], 1)

    def test_pbir_format(self):
        r = analyze_pbix(make_pbir(), "new.pbix")
        self.assertEqual(r["format"], "pbir")
        self.assertEqual(r["pages"][0]["visuals"], 22)

    def test_alerts(self):
        alerts = report_detector.detect([analyze_pbix(make_legacy(), "demo.pbix")])
        msgs = " | ".join(a.message for a in alerts)
        self.assertIn("34 visuals", msgs)
        self.assertIn("8 slicers", msgs)
        self.assertIn("local files", msgs)
        self.assertTrue(any(a.severity == "critical" and "password" in a.message for a in alerts))
        self.assertTrue(all(a.explanation and a.recommended_action for a in alerts))

    def test_bad_file(self):
        with self.assertRaises(ValueError):
            analyze_pbix(b"not a zip", "x.pbix")


if __name__ == "__main__":
    unittest.main()
