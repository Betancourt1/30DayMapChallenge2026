from __future__ import annotations

import hashlib
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch

from day01 import map as library_map

ROOT = Path(__file__).resolve().parents[1]
NS = {"s": "http://www.w3.org/2000/svg"}


def feature(identity="1", lon=-99.1, lat=19.4):
    return {"type": "Feature", "id": identity,
            "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": {"biblioteca": "José & María <Biblioteca>", "municipio": "Municipio", "estado": "México"}}


class Elements(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def luminance(oklch):
    lightness, chroma, hue = map(float, re.fullmatch(r"oklch\(([\d.]+) ([\d.]+) ([\d.]+)\)", oklch).groups())
    a, b = chroma * math.cos(math.radians(hue)), chroma * math.sin(math.radians(hue))
    l = (lightness + 0.3963377774*a + 0.2158037573*b)**3
    m = (lightness - 0.1055613458*a - 0.0638541728*b)**3
    s = (lightness - 0.0894841775*a - 1.2914855480*b)**3
    rgb = (4.0767416621*l - 3.3077115913*m + 0.2309699292*s,
           -1.2684380046*l + 2.6097574011*m - 0.3413193965*s,
           -0.0041960863*l - 0.7034186147*m + 1.7076147010*s)
    return sum(weight * max(0, min(1, channel)) for channel, weight in zip(rgb, (0.2126, 0.7152, 0.0722)))


class MapTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.day = self.root / "day01"
        self.processed = self.day / "data/processed"
        self.output = self.day / "output"
        self.processed.mkdir(parents=True)

    def write_dataset(self, features=None):
        features = [feature(), feature("2")] if features is None else features
        for name in library_map.DATA_FILES:
            path = self.processed / name
            if name.endswith("geojson"):
                path.write_text(json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")
            else:
                path.write_bytes(b"id\n")
        manifest = {
            "archivos": {name: {"bytes": (self.processed/name).stat().st_size,
                                "sha256": hashlib.sha256((self.processed/name).read_bytes()).hexdigest()}
                         for name in library_map.DATA_FILES},
            "calidad": {"cartografiables": len(features), "revision": 12},
            "adquisicion": {"fetched_at": "2026-11-01T21:10:22+00:00"},
            "fechas_modificacion_registro": {"minima": "2022-01-07", "maxima": "2023-03-23"},
        }
        (self.processed / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        return manifest

    def test_projection_is_finite_centered_and_eastward(self):
        west, center, east = [library_map.project(lon, 24) for lon in (-110, -102, -94)]
        self.assertAlmostEqual(center[0], 0)
        self.assertAlmostEqual(center[1], 0)
        self.assertAlmostEqual(west[0], -east[0])
        self.assertLess(west[0], center[0])
        self.assertLess(center[0], east[0])
        for coordinate in [(-119.5, 13.7), (-85.5, 33.8), (-102, 24)]:
            self.assertTrue(all(math.isfinite(v) for v in library_map.project(*coordinate)))

    def test_coincident_points_and_source_titles_are_preserved(self):
        root = ET.fromstring(library_map.map_svg([feature(), feature("2")]))
        circles = root.findall('.//s:g[@class="library-points"]/s:circle', NS)
        self.assertEqual([c.attrib["data-id"] for c in circles], ["1", "2"])
        for attribute in ("cx", "cy", "r"):
            self.assertEqual(circles[0].attrib[attribute], circles[1].attrib[attribute])
        x, y = library_map.View().point(-99.1, 19.4)
        self.assertAlmostEqual(float(circles[0].attrib["cx"]), x, places=2)
        self.assertAlmostEqual(float(circles[0].attrib["cy"]), y, places=2)
        self.assertEqual(float(circles[0].attrib["r"]), 1.15)
        self.assertIn("José & María <Biblioteca>", circles[0].find("s:title", NS).text)
        self.assertEqual(root.findall(".//s:path", NS), [])

    def test_only_selected_design_and_requested_footer_remain(self):
        manifest = self.write_dataset()
        content = library_map.document([feature(), feature("2")], manifest)
        self.assertIn("Bibliotecas públicas registradas en México", content)
        self.assertIn("1 punto = 1 registro", content)
        for text in ("SIC/RNBP", "2026-11-01 UTC", "2022–2023", "12 sin coordenadas válidas"):
            self.assertEqual(content.count(text), 1)
        for removed in ("Maqueta", "No acredita", "WGS84 supuesto", "licencia SIC", "Natural Earth",
                        "proposal-label", "inset", "Constelación", "Ficha", "<script", "<link"):
            self.assertNotIn(removed, content)
        parser = Elements()
        parser.feed(content)
        self.assertFalse(any(tag in {"script", "iframe", "link", "input", "button"} or "src" in attrs for tag, attrs in parser.tags))
        identities = [attrs["id"] for _, attrs in parser.tags if "id" in attrs]
        self.assertEqual(len(identities), len(set(identities)))

    def test_text_and_points_keep_aa_contrast(self):
        background_color = re.search(r"main\{[^}]*background:(oklch\([^)]*\))", library_map.CSS).group(1)
        self.assertEqual(background_color, "oklch(0.98 0 0)")
        background = luminance(background_color)
        old_background = luminance("oklch(0.945 0.025 80)")
        root = ET.fromstring(library_map.map_svg([feature()]))
        colors = {
            "text": re.search(r"body\{[^}]*;color:(oklch\([^)]*\))", library_map.CSS).group(1),
            "sources": re.search(r"\.sources\{[^}]*;color:(oklch\([^)]*\))", library_map.CSS).group(1),
            "points": root.find('s:g[@class="library-points"]', NS).attrib["fill"],
            "legend": re.search(r"\.legend-dot\{[^}]*background:(oklch\([^)]*\))", library_map.CSS).group(1),
        }
        for role, color in colors.items():
            with self.subTest(role=role):
                foreground = luminance(color)
                contrast = (background + 0.05) / (foreground + 0.05)
                self.assertGreaterEqual(contrast, 4.5)
                self.assertGreater(contrast, (old_background + 0.05) / (foreground + 0.05))

    def test_all_visible_copy_inherits_local_monospaced_typography(self):
        fonts = re.findall(r"(?<![-\w])font(?:-family)?:([^;}]+)", library_map.CSS)
        self.assertEqual(len(fonts), 1)
        self.assertTrue(fonts[0].endswith(",monospace"))
        self.assertIn("ui-monospace", fonts[0])
        self.assertIn("Menlo", fonts[0])
        self.assertNotIn("sans-serif", fonts[0])
        self.assertIn("font-synthesis:none", library_map.CSS)

    def test_render_works_without_raw_or_base_cache_and_is_reproducible(self):
        self.write_dataset()
        self.assertFalse((self.day / "data/raw").exists())
        library_map.render(self.day / "data/raw", self.output)
        path = self.output / "day01-bibliotecas.html"
        first = path.read_bytes()
        library_map.render(self.day / "data/raw", self.output)
        self.assertEqual(path.read_bytes(), first)
        self.assertEqual([p.name for p in self.output.iterdir()], [path.name])

    def test_tampered_data_never_publishes(self):
        self.write_dataset()
        (self.processed / "bibliotecas.csv").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "alterado"):
            library_map.render(self.day / "data/raw", self.output)
        self.assertFalse(self.output.exists())

    def test_invalid_geometry_identity_or_coordinates_fail_before_output(self):
        cases = [
            [feature("1"), feature("1")], [feature("")], [feature(lon=float("nan"))],
            [feature(lat=True)], [feature(lon=-80)], [],
            [{**feature(), "geometry": {"type": "LineString", "coordinates": [-99, 19]}}],
            [{**feature(), "geometry": {"type": "Point", "coordinates": [-99, 19, 4]}}],
        ]
        for features in cases:
            with self.subTest(features=features):
                self.write_dataset(features)
                with self.assertRaises(ValueError):
                    library_map.render(self.day / "data/raw", self.output)
                self.assertFalse(self.output.exists())

    def test_manifest_count_mismatch_is_rejected(self):
        manifest = self.write_dataset()
        manifest["calidad"]["cartografiables"] += 1
        (self.processed / "manifest.json").write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "recuento"):
            library_map.render(self.day / "data/raw", self.output)
        self.assertFalse(self.output.exists())

    def test_publication_failure_preserves_previous_output(self):
        self.write_dataset()
        library_map.render(self.day / "data/raw", self.output)
        path = self.output / "day01-bibliotecas.html"
        previous = path.read_bytes()
        with patch.object(library_map.os, "replace", side_effect=OSError("failed publication")):
            with self.assertRaises(OSError):
                library_map.render(self.day / "data/raw", self.output)
        self.assertEqual(path.read_bytes(), previous)
        self.assertEqual([p.name for p in self.output.iterdir()], [path.name])

    def test_cli_from_unrelated_directory_requires_no_proposal_files(self):
        self.write_dataset()
        shutil.copyfile(ROOT / "day01/map.py", self.day / "map.py")
        shutil.copyfile(ROOT / "day01/day.json", self.day / "day.json")
        (self.root / "scripts").mkdir()
        shutil.copyfile(ROOT / "scripts/daily_starter.py", self.root / "scripts/daily_starter.py")
        for args, code in ((["--help"], 0), (["--check"], 1), ([], 0)):
            completed = subprocess.run([sys.executable, str(self.day / "map.py"), *args], cwd=self.root,
                                       capture_output=True, text=True, timeout=10)
            self.assertEqual(completed.returncode, code, completed.stdout + completed.stderr)
            self.assertNotIn("Traceback", completed.stdout + completed.stderr)
            if args:
                self.assertFalse(self.output.exists())
        self.assertTrue((self.output / "day01-bibliotecas.html").is_file())


if __name__ == "__main__":
    unittest.main()
