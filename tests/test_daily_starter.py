from __future__ import annotations

from contextlib import redirect_stdout
from datetime import datetime
from http.client import IncompleteRead
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import URLError
import zipfile
import zlib

from scripts import daily_starter as starter

ROOT = Path(__file__).resolve().parents[1]
GEOJSON = b'{"type":"FeatureCollection","features":[]}'


class Response(io.BytesIO):
    def __init__(self, payload, url="https://example.org/input.geojson", length=True):
        super().__init__(payload)
        self.url = url
        self.headers = {"Content-Length": str(len(payload))} if length else {}

    def geturl(self):
        return self.url


def source(**changes):
    result = {
        "id": "input",
        "label": "Test input",
        "page": "https://example.org/guide",
        "url": "https://example.org/input.geojson",
        "filename": "input.geojson",
        "format": "geojson",
        "required": True,
        "attribution": "Test author",
        "instructions": "Obtain the real input.",
    }
    result.update(changes)
    return result


def config(**changes):
    result = {
        "day": 1,
        "date": "2026-11-01",
        "theme": "Points",
        "concept": "Test a raw-input workflow",
        "sources": [source()],
        "steps": ["Inspect the snapshot", "Implement the map"],
        "special_rules": [],
    }
    result.update(changes)
    return result


class StarterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.day_dir = Path(self.temp.name) / "day01"
        self.day_dir.mkdir()
        self.raw = self.day_dir / "data" / "raw"
        self.write_config(config())

    def write_config(self, payload):
        (self.day_dir / "day.json").write_text(json.dumps(payload), encoding="utf-8")

    def write_input(self, name, data):
        self.raw.mkdir(parents=True, exist_ok=True)
        path = self.raw / name
        path.write_bytes(data)
        return path

    def invoke(self, entry, argv, *extra):
        output = io.StringIO()
        with patch.object(sys, "argv", ["starter.py", *argv]), redirect_stdout(output):
            result = entry(self.day_dir, *extra)
        return result, output.getvalue()

    def test_config_validation(self):
        self.assertEqual(starter.load_config(self.day_dir)["day"], 1)
        invalid = [
            config(day=True), config(date="2025-11-01"), config(steps=[]),
            config(sources=[source(filename="../escape")]),
            config(sources=[source(filename="..\\escape")]),
            config(sources=[source(), source()]),
            config(sources=[source(url="http://example.org/input")]),
            config(sources=[source(url="https://[invalid/input")]),
            config(sources=[source(url="https://example.org:bad/input")]),
            config(sources=[source(url="https://secret:password@example.org/input")]),
            config(sources=[source(format="html")]),
            config(sources=[source(format="csv", encoding="unknown")]),
            config(sources=[source(format="csv", encoding=[])]),
            config(sources=[source(format="csv", encoding={})]),
            config(sources=[source(encoding="cp1252")]),
            config(special_rules=[None]),
            config(sources=[source(required="yes")]),
        ]
        for payload in invalid:
            with self.subTest(payload=payload):
                self.write_config(payload)
                with self.assertRaises(starter.StarterError):
                    starter.load_config(self.day_dir)

    def test_csv_explicit_encoding_preserves_original_bytes(self):
        library = source(format="csv", filename="libraries.csv", encoding="cp1252", columns=["name"])
        payload = "name\nBiblioteca José\n".encode("cp1252")
        with patch.object(starter, "urlopen", return_value=Response(payload)):
            self.assertEqual(starter.acquire(self.raw, library)[0], "downloaded")
        path = self.raw / "libraries.csv"
        self.assertEqual(path.read_bytes(), payload)
        self.assertEqual(starter.inspect_input(path, library), [])
        with self.assertRaises(starter.StarterError):
            starter.inspect_input(path, {**library, "encoding": "utf-8-sig"})
        self.write_config(config(sources=[library]))
        self.assertEqual(starter.load_config(self.day_dir)["sources"][0]["encoding"], "cp1252")

    def test_successful_download_provenance_and_cache(self):
        with patch.object(starter, "urlopen", return_value=Response(GEOJSON)) as download:
            status, warnings = starter.acquire(self.raw, source())
        self.assertEqual(status, "downloaded")
        self.assertTrue(warnings)
        self.assertEqual(download.call_args.kwargs["timeout"], starter.TIMEOUT_SECONDS)
        path = self.raw / "input.geojson"
        metadata = json.loads(starter.provenance_path(path).read_text())
        self.assertEqual(metadata["sha256"], starter.file_hash(path))
        self.assertEqual(metadata["bytes"], len(GEOJSON))
        self.assertIsNotNone(datetime.fromisoformat(metadata["fetched_at"]).tzinfo)
        with patch.object(starter, "urlopen") as download:
            self.assertEqual(starter.acquire(self.raw, source())[0], "cached")
            download.assert_not_called()
        self.assertEqual(sorted(p.name for p in self.raw.iterdir()), ["input.geojson", "input.geojson.provenance.json"])

    def test_overpass_uses_encoded_post_and_detects_api_remark(self):
        query = '[out:json][timeout:25];node["amenity"="cafe"](1,2,3,4);out geom;'
        osm = source(format="overpass", query=query, filename="osm.json")
        payload = b'{"elements":[{"type":"node","id":1,"lat":1,"lon":2}]}'
        with patch.object(starter, "urlopen", return_value=Response(payload)) as download:
            self.assertEqual(starter.acquire(self.raw, osm)[0], "downloaded")
        request = download.call_args.args[0]
        self.assertEqual(request.get_method(), "POST")
        self.assertIn(b"data=", request.data)
        self.assertEqual(json.loads((self.raw / "osm.json.provenance.json").read_text())["query"], query)
        path = self.write_input("error.json", b'{"elements":[],"remark":"runtime error: timeout"}')
        with self.assertRaisesRegex(starter.StarterError, "timeout"):
            starter.inspect_input(path, osm)

    def test_invalid_download_is_not_cached(self):
        with patch.object(starter, "urlopen", return_value=Response(b"<html>service unavailable</html>")):
            with self.assertRaises(starter.StarterError):
                starter.acquire(self.raw, source())
        self.assertEqual(list(self.raw.iterdir()), [])

    def test_download_limits_announced_and_streaming(self):
        for length in (True, False):
            with self.subTest(length=length), patch.object(starter, "MAX_BYTES", 10):
                with patch.object(starter, "urlopen", return_value=Response(GEOJSON, length=length)):
                    with self.assertRaisesRegex(starter.StarterError, "size limit"):
                        starter.acquire(self.raw, source())
                self.assertEqual(list(self.raw.iterdir()), [])

    def test_truncated_download_is_rejected(self):
        response = Response(GEOJSON)
        response.headers["Content-Length"] = str(len(GEOJSON) + 10)
        with patch.object(starter, "urlopen", return_value=response):
            with self.assertRaisesRegex(starter.StarterError, "Incomplete response"):
                starter.acquire(self.raw, source())
        self.assertEqual(list(self.raw.iterdir()), [])

    def test_network_failure_is_actionable(self):
        for failure in (URLError("unreachable"), IncompleteRead(b"partial", 100)):
            with self.subTest(failure=failure):
                with patch.object(starter, "urlopen", side_effect=failure):
                    with self.assertRaisesRegex(starter.StarterError, "acquisition failed"):
                        starter.acquire(self.raw, source())
                self.assertEqual(list(self.raw.iterdir()), [])

    def test_failed_refresh_preserves_previous_valid_cache(self):
        with patch.object(starter, "urlopen", return_value=Response(GEOJSON)):
            starter.acquire(self.raw, source())
        original = (self.raw / "input.geojson.provenance.json").read_bytes()
        with patch.object(starter, "urlopen", return_value=Response(b"not json")):
            with self.assertRaises(starter.StarterError):
                starter.acquire(self.raw, source(), refresh=True)
        self.assertEqual((self.raw / "input.geojson").read_bytes(), GEOJSON)
        self.assertEqual((self.raw / "input.geojson.provenance.json").read_bytes(), original)
        starter.verify_cache(self.raw / "input.geojson", source())

    def test_publication_failure_restores_previous_snapshot(self):
        with patch.object(starter, "urlopen", return_value=Response(GEOJSON)):
            starter.acquire(self.raw, source())
        original_metadata = (self.raw / "input.geojson.provenance.json").read_bytes()
        replacement = b'{"type":"FeatureCollection","features":[],"new_snapshot":true}'
        real_replace = os.replace

        def fail_metadata(staged, target):
            if Path(target).name == "input.geojson.provenance.json":
                raise OSError("metadata publication failed")
            return real_replace(staged, target)

        with patch.object(starter, "urlopen", return_value=Response(replacement)):
            with patch.object(starter.os, "replace", side_effect=fail_metadata):
                with self.assertRaisesRegex(starter.StarterError, "acquisition failed"):
                    starter.acquire(self.raw, source(), refresh=True)
        self.assertEqual((self.raw / "input.geojson").read_bytes(), GEOJSON)
        self.assertEqual((self.raw / "input.geojson.provenance.json").read_bytes(), original_metadata)
        starter.verify_cache(self.raw / "input.geojson", source())
        self.assertEqual(len(list(self.raw.iterdir())), 2)

    def test_new_cache_publication_failure_removes_unpaired_data(self):
        real_replace = os.replace

        def fail_metadata(staged, target):
            if Path(target).name.endswith(".provenance.json"):
                raise OSError("metadata publication failed")
            return real_replace(staged, target)

        with patch.object(starter, "urlopen", return_value=Response(GEOJSON)):
            with patch.object(starter.os, "replace", side_effect=fail_metadata):
                with self.assertRaises(starter.StarterError):
                    starter.acquire(self.raw, source())
        self.assertEqual(list(self.raw.iterdir()), [])

    def test_filename_collision_cannot_overwrite_manual_source(self):
        manual = source(id="observations", url=None, filename="input.geojson.provenance.json")
        self.write_config(config(sources=[source(), manual]))
        original = b'{"human_observations":"must survive"}'
        path = self.write_input(manual["filename"], original)
        with patch.object(starter, "urlopen") as download:
            result, text = self.invoke(starter.prepare_main, ["--download"])
            download.assert_not_called()
        self.assertEqual(result, 1)
        self.assertIn("collide", text)
        self.assertEqual(path.read_bytes(), original)

    def test_case_aliases_rejected_before_acquisition_on_any_filesystem(self):
        for alias in ("INPUT.GEOJSON", "INPUT.GEOJSON.PROVENANCE.JSON"):
            with self.subTest(alias=alias):
                manual = source(id="observations", url=None, filename=alias)
                self.write_config(config(sources=[source(), manual]))
                original = b'{"human_observations":"must survive"}'
                path = self.write_input(alias, original)
                with patch.object(starter, "urlopen") as download:
                    result, text = self.invoke(starter.prepare_main, ["--download"])
                    download.assert_not_called()
                self.assertEqual(result, 1)
                self.assertIn("lowercase ASCII", text)
                self.assertEqual(path.read_bytes(), original)
                path.unlink()

    def test_unhashable_format_is_actionable_through_cli(self):
        for malformed in ([], {}):
            with self.subTest(format=malformed):
                self.write_config(config(sources=[source(format=malformed)]))
                result, text = self.invoke(starter.prepare_main, [])
                self.assertEqual(result, 1)
                self.assertIn("unsupported input format", text)
                self.assertNotIn("Traceback", text)

    def test_invalid_optional_sources_do_not_block_readiness(self):
        required = source(url=None)
        optional = source(id="optional", url=None, filename="optional.csv", format="csv", columns=["name"], required=False)
        self.write_input("input.geojson", GEOJSON)
        self.write_input("optional.csv", b"wrong_header\n")
        self.write_config(config(sources=[required, optional]))
        result, text = self.invoke(starter.map_main, ["--check"], lambda raw, output: self.fail("rendered"))
        self.assertEqual(result, 0)
        self.assertIn("OPTIONAL invalid input", text)
        optional.update(url="https://example.org/optional.csv")
        self.write_input("optional.csv", b"name\nactual observation\n")
        self.write_config(config(sources=[required, optional]))
        result, text = self.invoke(starter.map_main, ["--check"], lambda raw, output: self.fail("rendered"))
        self.assertEqual(result, 0)
        self.assertIn("provenance invalid", text)
        reached = []
        result, text = self.invoke(starter.map_main, [], lambda raw, output: reached.append(raw))
        self.assertEqual(result, 0)
        self.assertEqual(reached, [self.raw.resolve()])

    def test_modified_cache_requires_refresh(self):
        with patch.object(starter, "urlopen", return_value=Response(GEOJSON)):
            starter.acquire(self.raw, source())
        (self.raw / "input.geojson").write_bytes(GEOJSON + b" ")
        with patch.object(starter, "urlopen") as download:
            with self.assertRaisesRegex(starter.StarterError, "refresh"):
                starter.acquire(self.raw, source())
            download.assert_not_called()

    def test_missing_provenance_rejected_for_automatic_source(self):
        self.write_input("input.geojson", GEOJSON)
        with self.assertRaisesRegex(starter.StarterError, "provenance invalid"):
            starter.verify_cache(self.raw / "input.geojson", source())

    def test_manual_input_never_downloaded_or_fabricated(self):
        manual = source(url=None, filename="observations.csv", format="csv", columns=["name", "latitude", "longitude"])
        self.write_config(config(sources=[manual], special_rules=["A human collaborator supplies actual observations."]))
        with patch.object(starter, "urlopen") as download:
            result, text = self.invoke(starter.prepare_main, ["--download"])
            download.assert_not_called()
        self.assertEqual(result, 0)
        self.assertIn("MANUAL", text)
        self.assertFalse(self.raw.exists())
        result, text = self.invoke(starter.map_main, ["--check"], lambda raw, output: self.fail("rendered"))
        self.assertEqual(result, 1)
        self.assertIn("human collaborator", text)
        self.assertIn("NOT READY", text)

    def test_listing_is_side_effect_free(self):
        before = list(self.day_dir.iterdir())
        with patch.object(starter, "urlopen") as download:
            result, text = self.invoke(starter.prepare_main, [])
            download.assert_not_called()
        self.assertEqual(result, 0)
        self.assertIn("No network or file changes", text)
        self.assertEqual(list(self.day_dir.iterdir()), before)

    def test_missing_inputs_fail_without_rendering_or_network(self):
        with patch.object(starter, "urlopen") as download:
            result, text = self.invoke(starter.map_main, [], lambda raw, output: self.fail("rendered"))
            download.assert_not_called()
        self.assertEqual(result, 1)
        self.assertIn("NOT READY", text)
        self.assertFalse((self.day_dir / "output").exists())

    def test_check_is_not_a_render_and_unimplemented_hook_fails(self):
        with patch.object(starter, "urlopen", return_value=Response(GEOJSON)):
            starter.acquire(self.raw, source())
        def unfinished(raw, output):
            self.assertEqual(raw, self.raw.resolve())
            self.assertEqual(output, (self.day_dir / "output").resolve())
            raise NotImplementedError("Implement this day's map first")
        result, text = self.invoke(starter.map_main, ["--check"], lambda raw, output: self.fail("rendered"))
        self.assertEqual(result, 0)
        self.assertIn("does NOT mean", text)
        result, text = self.invoke(starter.map_main, [], unfinished)
        self.assertEqual(result, 2)
        self.assertIn("NOT IMPLEMENTED", text)
        self.assertFalse((self.day_dir / "output").exists())

    def test_csv_structure_and_empty_observations(self):
        manual = source(url=None, format="csv", columns=["name", "latitude", "longitude"])
        path = self.write_input("observations.csv", b"name,latitude,longitude\n")
        self.assertIn("no observations", starter.inspect_input(path, manual)[0])
        for content in (b"name,name\n", b"other\n", b"name,latitude,longitude\na,1\n"):
            path.write_bytes(content)
            with self.assertRaises(starter.StarterError):
                starter.inspect_input(path, manual)

    def test_zip_integrity_and_safety(self):
        path = self.raw / "data.zip"
        self.raw.mkdir(parents=True)
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("map.prj", "EPSG:4326")
        self.assertTrue(starter.inspect_input(path, source(format="zip")))
        with patch.object(zipfile.ZipFile, "testzip", side_effect=zlib.error("corrupt stream")):
            with self.assertRaisesRegex(starter.StarterError, "corrupt stream"):
                starter.inspect_input(path, source(format="zip"))
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("../escape.txt", "bad")
        with self.assertRaisesRegex(starter.StarterError, "unsafe"):
            starter.inspect_input(path, source(format="zip"))
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("big.txt", "123456789")
        with patch.object(starter, "MAX_ARCHIVE_BYTES", 8):
            with self.assertRaisesRegex(starter.StarterError, "expanded"):
                starter.inspect_input(path, source(format="zip"))

    def test_geotiff_checks_only_header(self):
        path = self.write_input("terrain.tif", b"II*\x00" + b"not a real raster")
        warnings = starter.inspect_input(path, source(format="geotiff"))
        self.assertIn("header only", warnings[0])
        path.write_bytes(b"<html>not tiff</html>")
        with self.assertRaisesRegex(starter.StarterError, "TIFF"):
            starter.inspect_input(path, source(format="geotiff"))


class DailyKitTests(unittest.TestCase):
    def test_all_thirty_configurations_and_briefs(self):
        themes = [
            "Points", "Lines", "Polygons", "Clusters", "Senses: Sight", "Vintage",
            "10 minute map", "Utopia", "Urban-rural", "Prompting only", "Senses: Sound",
            "Power", "Interactions", "Borgesian map", "Inside out", "Collaborative map",
            "Light & dark", "NULL", "Senses: Smell", "Hexagons", "OpenStreetMap",
            "Projections", "Senses: Taste", "Network", "Is this a map?", "Water",
            "New tool", "Senses: Feeling", "Raster", "Pen & paper",
        ]
        for day, theme in enumerate(themes, 1):
            folder = ROOT / f"day{day:02d}"
            with self.subTest(day=day):
                actual = starter.load_config(folder)
                self.assertEqual(actual["day"], day)
                self.assertEqual(actual["theme"], theme)
                brief = (folder / "MAP.md").read_text(encoding="utf-8")
                self.assertIn(theme, brief)
                self.assertIn("prepare_data.py", brief)
                self.assertIn("map.py --check", brief)
                self.assertFalse((folder / ".gitkeep").exists())
                for script in ("prepare_data.py", "map.py"):
                    compile((folder / script).read_text(), str(folder / script), "exec")
                if day in {7, 10, 16, 27, 30}:
                    self.assertTrue(actual["special_rules"])

    def test_every_entry_point_from_unrelated_working_directory(self):
        with tempfile.TemporaryDirectory() as cwd, tempfile.TemporaryDirectory() as checkout:
            isolated_root = Path(checkout)
            shutil.copytree(ROOT / "scripts", isolated_root / "scripts")
            for day in range(1, 31):
                folder = isolated_root / f"day{day:02d}"
                folder.mkdir()
                for filename in ("day.json", "prepare_data.py", "map.py"):
                    shutil.copyfile(ROOT / folder.name / filename, folder / filename)
                for script, args in (
                    ("prepare_data.py", ["--help"]),
                    ("prepare_data.py", []),
                    ("map.py", ["--help"]),
                    ("map.py", ["--check"]),
                    ("map.py", []),
                ):
                    with self.subTest(day=day, script=script, args=args):
                        completed = subprocess.run(
                            [sys.executable, str(folder / script), *args], cwd=cwd,
                            text=True, capture_output=True, timeout=10,
                        )
                        self.assertNotIn("Traceback", completed.stdout + completed.stderr)
                        if "--help" in args or script == "prepare_data.py":
                            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
                        elif args == ["--check"]:
                            self.assertIn(completed.returncode, (0, 1), completed.stdout + completed.stderr)
                            self.assertIn("raw", completed.stdout.lower())
                        else:
                            self.assertIn(completed.returncode, (1, 2), completed.stdout + completed.stderr)
                        self.assertFalse((folder / "output").exists())
                        self.assertFalse((folder / "data").exists())


if __name__ == "__main__":
    unittest.main()
