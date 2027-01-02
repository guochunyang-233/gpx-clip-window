import datetime as dt
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

from gpx_window import crop, timestamp

BASE = dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc)
NS = "{http://www.topografix.com/GPX/1/1}"

def fixture(*segments):
    body = ""
    for seconds in segments:
        body += "<trkseg>"
        for s in seconds:
            t = (BASE + dt.timedelta(seconds=s)).isoformat()
            body += f'<trkpt lat="27" lon="109"><ele>100</ele><time>{t}</time><extensions><hr xmlns="urn:test">143</hr></extensions></trkpt>'
        body += "</trkseg>"
    return ('<gpx xmlns="http://www.topografix.com/GPX/1/1" version="1.1" creator="synthetic"><metadata><bounds minlat="27" minlon="109" maxlat="27" maxlon="109"/></metadata><trk><name>Demo</name>'+body+"</trk></gpx>").encode()

def cut(data, a, b, n=1):
    return crop(data, BASE+dt.timedelta(seconds=a), BASE+dt.timedelta(seconds=b), n)

class TestCrop(unittest.TestCase):
    def test_context(self):
        xml, r = cut(fixture([0,10,20,30,40]), 11,29)
        self.assertEqual((r["input_points"],r["output_points"],r["in_window_points"]),(5,3,1))
        root=ET.fromstring(xml)
        self.assertEqual(len(root.findall(".//{urn:test}hr")),3)
        self.assertIsNone(root.find(".//"+NS+"bounds"))

    def test_unqualified_sensor_extension(self):
        data = fixture([0, 10]).replace(
            b"</extensions>", b'<sample xmlns="" unit="bpm">143</sample></extensions>'
        )
        payload, _ = cut(data, 0, 10)
        point = ET.fromstring(payload).find(".//" + NS + "trkpt")
        extensions = point.find(NS + "extensions")
        self.assertEqual(extensions.findtext("sample"), "143")
        self.assertEqual(extensions.find("sample").get("unit"), "bpm")
        self.assertEqual(extensions.findtext("{urn:test}hr"), "143")

    def test_no_context(self):
        _, r=cut(fixture([0,10,20,30]),10,20,0)
        self.assertEqual(r["output_points"],2)

    def test_sparse_crossing(self):
        _, r=cut(fixture([0,100]),20,30)
        self.assertEqual((r["output_points"],r["in_window_points"]),(2,0))

    def test_segments(self):
        _,r=cut(fixture([0,10,20],[30,40,50],[100,110]),15,45)
        self.assertEqual((r["output_segments"],r["output_points"]),(2,5))

    def test_gap_between_segments_rejected(self):
        with self.assertRaises(ValueError): cut(fixture([0,10],[40,50]),20,30)

    def test_outside_rejected(self):
        with self.assertRaises(ValueError): cut(fixture([0,10]),20,30)

    def test_reverse_rejected(self):
        with self.assertRaises(ValueError): cut(fixture([0,10]),9,1)

    def test_unsorted_rejected(self):
        with self.assertRaises(ValueError): cut(fixture([10,0]),0,10)

    def test_missing_time_rejected(self):
        with self.assertRaises(ValueError): cut(fixture([0]).replace(b"<time>",b"<x>").replace(b"</time>",b"</x>"),0,1)

    def test_timezone(self):
        self.assertEqual(timestamp("2027-01-01T08:00:00+08:00"),BASE)
        with self.assertRaises(ValueError): timestamp("2027-01-01T08:00:00")

    def test_dtd_rejected(self):
        with self.assertRaises(ValueError): cut(b'<!DOCTYPE gpx [<!ENTITY x "unsafe">]>'+fixture([0]),0,1)

    def test_duplicate_boundary(self):
        _,r=cut(fixture([0,10,10,20]),10,10,0)
        self.assertEqual(r["output_points"],2)

    def test_empty_end_is_a_usage_error(self):
        script = Path(__file__).with_name("gpx_window.py")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.gpx"
            path.write_bytes(fixture([0, 10]))
            result = subprocess.run(
                [sys.executable, str(script), str(path), "--start", BASE.isoformat(),
                 "--end", "", "--dry-run"], capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("Invalid timestamp", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_cli(self):
        script=Path(__file__).with_name("gpx_window.py")
        with tempfile.TemporaryDirectory() as tmp:
            a=Path(tmp)/"input.gpx"; b=Path(tmp)/"output.gpx"
            a.write_bytes(fixture([0,10,20,30]))
            args=[sys.executable,str(script),str(a),str(b),"--start",BASE.isoformat(),"--duration","10"]
            dry=subprocess.run(args+["--dry-run"],capture_output=True)
            self.assertEqual(dry.returncode,0,dry.stderr)
            self.assertFalse(b.exists())
            run=subprocess.run(args,capture_output=True)
            self.assertEqual(run.returncode,0,run.stderr)
            self.assertEqual(json.loads(run.stdout)["output_points"],3)
            self.assertTrue(b.exists())
            old=b.read_bytes()
            self.assertNotEqual(subprocess.run(args,capture_output=True).returncode,0)
            self.assertEqual(b.read_bytes(),old)
            self.assertEqual(a.read_bytes(),fixture([0,10,20,30]))

if __name__=="__main__": unittest.main()
