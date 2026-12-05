from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from day01 import build_dataset as dataset

ROOT = Path(__file__).resolve().parents[1]
SOURCE = {
    "url": "https://example.org/libraries.csv",
    "page": "https://example.org/libraries",
    "attribution": "Test source",
}


def row(**changes):
    result = {
        "rnbp_id": "0001", "rnbp_numero_coleccion": "0012",
        "rnbp_nombre": "  Jos&eacute; Mart&iacute;  ", "nom_ent": "México",
        "nom_mun": "Municipio", "nom_loc": "Localidad",
        "gmaps_longitud": "-99.123450", "gmaps_latitud": "19.432100",
        "link_sic": "https://example.org/1", "fecha_mod": "2022-01-07 09:58:59-06",
        "rnbp_cp": "01234",
    }
    result.update(changes)
    return result


def encode_rows(rows, encoding="cp1252"):
    handle = io.StringIO(newline="")
    writer = csv.DictWriter(handle, fieldnames=list(row()))
    writer.writeheader()
    writer.writerows(rows)
    return handle.getvalue().encode(encoding)


class DatasetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.input = self.root / "source.csv"
        self.output = self.root / "processed"

    def build(self, rows):
        self.input.write_bytes(encode_rows(rows))
        return dataset.build_dataset(self.input, self.output, SOURCE, "cp1252", {"modo": "archivo_local"})

    def read_csv(self, filename):
        with (self.output / filename).open(encoding="utf-8-sig", newline="") as handle:
            return list(csv.DictReader(handle))

    def test_normalization_preserves_identifiers_source_and_precision(self):
        original = row()
        manifest = self.build([original])
        output = self.read_csv("bibliotecas.csv")[0]
        self.assertEqual(output["biblioteca"], "José Martí")
        self.assertEqual(output["id_sic"], "0001")
        self.assertEqual(output["numero_coleccion"], "0012")
        self.assertEqual(output["codigo_postal"], "01234")
        self.assertEqual(output["longitud_original"], "-99.123450")
        self.assertEqual(self.input.read_bytes(), encode_rows([original]))
        self.assertEqual(manifest["fuente_sha256"], hashlib.sha256(self.input.read_bytes()).hexdigest())
        self.assertEqual(manifest["fechas_modificacion_registro"]["ausentes_o_invalidas"], 0)
        feature = json.loads((self.output / "bibliotecas.geojson").read_text())["features"][0]
        self.assertEqual(feature["id"], "0001")
        self.assertEqual(feature["geometry"]["coordinates"], [-99.12345, 19.4321])
        self.assertEqual(self.read_csv("revision.csv"), [])

    def test_coordinate_edge_cases(self):
        cases = [
            ("", "19", "coordenadas_ausentes"),
            ("bad", "19", "coordenadas_no_numericas"),
            ("NaN", "19", "coordenadas_no_finitas"),
            ("-99", "inf", "coordenadas_no_finitas"),
            ("-181", "19", "fuera_rango_mundial"),
            ("0", "0", "coordenadas_cero"),
            ("19", "-99", "fuera_rango_mundial"),
            ("0", "51", "fuera_envolvente_mexico"),
            ("-80", "25", "fuera_envolvente_mexico"),
        ]
        rows = [row()]
        for index, (lon, lat, _) in enumerate(cases, 2):
            rows.append(row(rnbp_id=str(index), gmaps_longitud=lon, gmaps_latitud=lat))
        manifest = self.build(rows)
        review = self.read_csv("revision.csv")
        self.assertEqual([r["motivos_revision"] for r in review], [reason for _, _, reason in cases])
        self.assertEqual(manifest["calidad"]["cartografiables"], 1)
        self.assertEqual(manifest["calidad"]["revision"], len(cases))
        json.loads((self.output / "bibliotecas.geojson").read_text(), parse_constant=lambda value: self.fail(value))
        self.assertEqual(review[2]["longitud_original"], "NaN")
        self.assertEqual(review[2]["longitud"], "")

    def test_shared_coordinates_are_flagged_not_removed(self):
        manifest = self.build([row(), row(rnbp_id="0002")])
        self.assertEqual(manifest["calidad"]["cartografiables"], 2)
        self.assertEqual(manifest["calidad"]["posiciones_distintas_cartografiables"], 1)
        self.assertEqual(manifest["calidad"]["registros_en_coordenadas_compartidas"], 2)
        for record in self.read_csv("bibliotecas.csv"):
            self.assertEqual(record["alertas"], "coordenada_compartida")
            self.assertEqual(record["registros_misma_coordenada"], "2")

    def test_identical_duplicates_keep_first_conflicts_quarantine_all(self):
        rows = [row(), row(), row(rnbp_id="2"), row(rnbp_id="2", rnbp_nombre="Otro"), row(rnbp_id="3")]
        manifest = self.build(rows)
        self.assertEqual(manifest["calidad"]["cartografiables"], 2)
        self.assertEqual([r["id_sic"] for r in self.read_csv("bibliotecas.csv")], ["0001", "3"])
        reasons = [r["motivos_revision"] for r in self.read_csv("revision.csv")]
        self.assertEqual(reasons, ["id_duplicado_identico", "id_duplicado_conflictivo", "id_duplicado_conflictivo"])

    def test_missing_identity_and_name_go_to_review(self):
        self.build([row(), row(rnbp_id=""), row(rnbp_id="2", rnbp_nombre=" ")])
        self.assertEqual([r["motivos_revision"] for r in self.read_csv("revision.csv")], ["id_ausente", "nombre_ausente"])

    def test_parser_rejects_html_bad_headers_and_row_width(self):
        valid = encode_rows([row()])
        invalid = [
            b"", b"<html>error</html>", b"<!DOCTYPE html>", b"name\nx\n",
            b"rnbp_id,rnbp_id\n1,2\n", valid.splitlines(keepends=True)[0],
            valid + b"a,b\n", valid + valid.splitlines(keepends=True)[1].rstrip() + b",extra\n",
        ]
        for payload in invalid:
            with self.subTest(payload=payload[:80]), self.assertRaises((ValueError, csv.Error)):
                dataset.parse_source(payload, "cp1252")

    def test_explicit_decoding_never_replaces_characters(self):
        payload = encode_rows([row(rnbp_nombre="José")])
        with self.assertRaises(UnicodeDecodeError):
            dataset.parse_source(payload, "utf-8-sig")
        self.assertEqual(dataset.parse_source(payload, "cp1252")[0]["rnbp_nombre"], "José")
        payload = encode_rows([row(rnbp_nombre="José")], "utf-8-sig")
        self.assertEqual(dataset.parse_source(payload, "utf-8-sig")[0]["rnbp_nombre"], "José")

    def test_invalid_input_preserves_previous_outputs(self):
        self.build([row()])
        previous = {p.name: p.read_bytes() for p in self.output.iterdir()}
        self.input.write_bytes(b"<html>error</html>")
        with self.assertRaises(ValueError):
            dataset.build_dataset(self.input, self.output, SOURCE, "cp1252", {})
        self.assertEqual({p.name: p.read_bytes() for p in self.output.iterdir()}, previous)

    def test_all_review_source_publishes_audit_and_explicit_warning(self):
        manifest = self.build([row(gmaps_longitud="0", gmaps_latitud="0")])
        self.assertEqual(manifest["calidad"]["cartografiables"], 0)
        self.assertEqual(manifest["calidad"]["revision"], 1)
        self.assertTrue(manifest["advertencias"])
        self.assertEqual(self.read_csv("bibliotecas.csv"), [])
        self.assertEqual(self.read_csv("registros.csv"), self.read_csv("revision.csv"))
        self.assertEqual(self.read_csv("revision.csv")[0]["motivos_revision"], "coordenadas_cero")
        geojson = json.loads((self.output / "bibliotecas.geojson").read_text())
        self.assertEqual(geojson, {"type": "FeatureCollection", "features": []})

    def test_balances_manifest_and_reproducible_data(self):
        rows = [row(), row(rnbp_id="2", nom_ent="Puebla", gmaps_longitud="0", gmaps_latitud="0")]
        first = self.build(rows)
        quality = first["calidad"]
        self.assertEqual(quality["registros_leidos"], quality["cartografiables"] + quality["revision"])
        self.assertEqual(sum(s["registros"] for s in quality["por_estado"]), quality["registros_leidos"])
        self.assertEqual(sum(s["cartografiables"] for s in quality["por_estado"]), quality["cartografiables"])
        for filename, metadata in first["archivos"].items():
            path = self.output / filename
            self.assertEqual(metadata, dataset.file_metadata(path))
        second = self.build(rows)
        self.assertEqual(first["archivos"], second["archivos"])
        self.assertEqual(len(self.read_csv("registros.csv")), 2)

    def test_source_cannot_be_overwritten(self):
        self.input = self.root / "bibliotecas.csv"
        self.input.write_bytes(encode_rows([row()]))
        with self.assertRaisesRegex(ValueError, "sobrescribir"):
            dataset.build_dataset(self.input, self.root, SOURCE, "cp1252", {})
        self.assertEqual(self.input.read_bytes(), encode_rows([row()]))

    def test_case_alias_source_cannot_be_overwritten(self):
        self.input = self.root / "BIBLIOTECAS.CSV"
        self.input.write_bytes(encode_rows([row()]))
        alias = self.root / "bibliotecas.csv"
        if not alias.exists():
            alias.hardlink_to(self.input)
        with self.assertRaisesRegex(ValueError, "sobrescribir"):
            dataset.build_dataset(self.input, self.root, SOURCE, "cp1252", {})
        self.assertEqual(self.input.read_bytes(), encode_rows([row()]))

    def test_local_csv_cli_from_unrelated_directory(self):
        self.input.write_bytes(encode_rows([row()]))
        result = subprocess.run(
            [sys.executable, str(ROOT / "day01" / "build_dataset.py"), "--csv", str(self.input), "--out", str(self.output)],
            cwd=self.root, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        manifest = json.loads((self.output / "manifest.json").read_text())
        self.assertIsNone(manifest["adquisicion"]["fecha_adquisicion"])
        self.assertTrue(manifest["adquisicion"]["origen_no_verificado"])
        self.assertEqual(manifest["calidad"]["cartografiables"], 1)


if __name__ == "__main__":
    unittest.main()
