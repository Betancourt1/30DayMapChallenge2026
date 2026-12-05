#!/usr/bin/env python3
"""Build the Day 01 SIC/RNBP dataset offline; acquire inputs with prepare_data.py.

    uv run --locked python day01/build_dataset.py
    uv run --locked python day01/build_dataset.py --csv /path/to/source.csv
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import html
import io
import json
import math
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unicodedata

DAY_DIR = Path(__file__).resolve().parent
MAX_BYTES = 64 * 1024 * 1024
MEXICO_ENVELOPE = (-119.0, 14.0, -86.0, 33.5)
REQUIRED = {
    "rnbp_id", "rnbp_numero_coleccion", "rnbp_nombre", "nom_ent", "nom_mun",
    "nom_loc", "gmaps_longitud", "gmaps_latitud", "link_sic", "fecha_mod",
}
TEXT_FIELDS = {
    "id_sic": "rnbp_id",
    "numero_coleccion": "rnbp_numero_coleccion",
    "biblioteca": "rnbp_nombre",
    "estado_id": "estado_id",
    "estado": "nom_ent",
    "municipio_id": "municipio_id",
    "municipio": "nom_mun",
    "localidad_id": "localidad_id",
    "localidad": "nom_loc",
    "domicilio": "rnbp_calle_numero",
    "colonia": "rnbp_colonia",
    "codigo_postal": "rnbp_cp",
    "adscripcion": "rnbp_adscripcion",
    "fecha_fundacion": "rnbp_fecha_fundacion",
    "fecha_modificacion_registro": "fecha_mod",
    "fuente": "link_sic",
}
FIELDS = [
    "registro_csv", *TEXT_FIELDS, "longitud_original", "latitud_original",
    "longitud", "latitud", "estado_calidad", "motivos_revision", "alertas",
    "registros_misma_coordenada",
]
OUTPUTS = ["bibliotecas.csv", "bibliotecas.geojson", "registros.csv", "revision.csv"]


def normalize(value: str) -> str:
    return unicodedata.normalize("NFC", html.unescape(value)).strip()


def parse_source(data: bytes, encoding: str) -> list[dict]:
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Fuente vacía o mayor de 64 MiB.")
    text = data.decode(encoding, errors="strict")
    if text.lstrip("\ufeff \t\r\n").lower().startswith(("<!doctype", "<html", "<head")):
        raise ValueError("HTML en lugar de CSV.")
    reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
    headers = reader.fieldnames
    if not headers or any(not h for h in headers) or len(set(headers)) != len(headers):
        raise ValueError("Encabezados ausentes, vacíos o duplicados.")
    if missing := REQUIRED - set(headers):
        raise ValueError(f"Faltan columnas: {', '.join(sorted(missing))}.")
    rows = []
    for number, row in enumerate(reader, 1):
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"Registro CSV {number}: número de campos incorrecto.")
        rows.append(row)
    if not rows:
        raise ValueError("El CSV no contiene registros; no se publica un dataset vacío.")
    return rows


def coordinates(row: dict) -> tuple[float | None, float | None, str | None]:
    raw = [row["gmaps_longitud"].strip(), row["gmaps_latitud"].strip()]
    if not all(raw):
        return None, None, "coordenadas_ausentes"
    try:
        lon, lat = map(float, raw)
    except ValueError:
        return None, None, "coordenadas_no_numericas"
    if not math.isfinite(lon) or not math.isfinite(lat):
        return None, None, "coordenadas_no_finitas"
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        return lon, lat, "fuera_rango_mundial"
    if lon == lat == 0:
        return lon, lat, "coordenadas_cero"
    west, south, east, north = MEXICO_ENVELOPE
    if not (west <= lon <= east and south <= lat <= north):
        return lon, lat, "fuera_envolvente_mexico"
    return lon, lat, None


def prepare_records(raw_rows: list[dict]) -> tuple[list[dict], list[dict], list[dict], dict]:
    groups = defaultdict(list)
    for index, row in enumerate(raw_rows):
        if identity := normalize(row["rnbp_id"]):
            groups[identity].append(index)
    duplicate_reasons = {}
    for indices in groups.values():
        if len(indices) < 2:
            continue
        if all(raw_rows[i] == raw_rows[indices[0]] for i in indices[1:]):
            duplicate_reasons.update({i: "id_duplicado_identico" for i in indices[1:]})
        else:
            duplicate_reasons.update({i: "id_duplicado_conflictivo" for i in indices})

    records = []
    for index, source in enumerate(raw_rows):
        row = {"registro_csv": index + 1}
        row.update({key: normalize(source.get(column, "")) for key, column in TEXT_FIELDS.items()})
        lon, lat, coordinate_reason = coordinates(source)
        reasons = [coordinate_reason] if coordinate_reason else []
        if not row["id_sic"]:
            reasons.append("id_ausente")
        if not row["biblioteca"]:
            reasons.append("nombre_ausente")
        if index in duplicate_reasons:
            reasons.append(duplicate_reasons[index])
        alerts = []
        if any("\ufffd" in value or any(0x80 <= ord(c) <= 0x9f for c in value) for value in row.values() if isinstance(value, str)):
            alerts.append("texto_sospechoso")
        if not row["estado"]:
            alerts.append("estado_ausente")
        if not row["fuente"].startswith(("https://", "http://")):
            alerts.append("enlace_fuente_ausente_o_invalido")
        row.update({
            "longitud_original": source["gmaps_longitud"],
            "latitud_original": source["gmaps_latitud"],
            "longitud": lon,
            "latitud": lat,
            "estado_calidad": "revision" if reasons else "cartografiable",
            "motivos_revision": ";".join(reasons),
            "alertas": ";".join(alerts),
            "registros_misma_coordenada": 0,
        })
        records.append(row)
    mapped = [r for r in records if r["estado_calidad"] == "cartografiable"]
    review = [r for r in records if r["estado_calidad"] == "revision"]
    locations = defaultdict(list)
    for row in mapped:
        locations[row["longitud"], row["latitud"]].append(row)
    shared = []
    for (lon, lat), members in sorted(locations.items()):
        for row in members:
            row["registros_misma_coordenada"] = len(members)
            if len(members) > 1:
                row["alertas"] = ";".join(filter(None, [row["alertas"], "coordenada_compartida"]))
        if len(members) > 1:
            shared.append({"longitud": lon, "latitud": lat, "ids_sic": sorted(r["id_sic"] for r in members)})
    by_state = []
    for state in sorted({r["estado"] for r in records}):
        subset = [r for r in records if r["estado"] == state]
        count = sum(r["estado_calidad"] == "cartografiable" for r in subset)
        by_state.append({"estado": state, "registros": len(subset), "cartografiables": count, "revision": len(subset) - count})
    reasons = Counter(reason for r in review for reason in r["motivos_revision"].split(";"))
    alerts = Counter(alert for r in records for alert in r["alertas"].split(";") if alert)
    summary = {
        "registros_leidos": len(records),
        "ids_distintos_no_vacios": len(groups),
        "cartografiables": len(mapped),
        "revision": len(review),
        "motivos_revision": dict(sorted(reasons.items())),
        "alertas": dict(sorted(alerts.items())),
        "ids_repetidos": sorted(identity for identity, indices in groups.items() if len(indices) > 1),
        "posiciones_distintas_cartografiables": len(locations),
        "grupos_coordenadas_compartidas": len(shared),
        "registros_en_coordenadas_compartidas": sum(len(g["ids_sic"]) for g in shared),
        "coordenadas_compartidas": shared,
        "por_estado": by_state,
    }
    return records, mapped, review, summary


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def file_metadata(path: Path) -> dict:
    return {"bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def build_dataset(input_path: Path, output_dir: Path, source: dict, encoding: str, acquisition: dict) -> dict:
    if input_path.stat().st_size > MAX_BYTES:
        raise ValueError("El archivo supera 64 MiB.")
    data = input_path.read_bytes()
    rows = parse_source(data, encoding)
    records, mapped, review, summary = prepare_records(rows)
    destinations = [output_dir / name for name in [*OUTPUTS, "manifest.json"]]
    if any(input_path.resolve() == p.resolve() or (p.exists() and input_path.samefile(p)) for p in destinations):
        raise ValueError("La salida no puede sobrescribir la fuente.")
    valid_dates, invalid_dates = [], 0
    for row in records:
        try:
            valid_dates.append(datetime.fromisoformat(row["fecha_modificacion_registro"]).isoformat())
        except ValueError:
            invalid_dates += 1
    features = [{
        "type": "Feature",
        "id": row["id_sic"],
        "geometry": {"type": "Point", "coordinates": [row["longitud"], row["latitud"]]},
        "properties": {key: value for key, value in row.items() if key not in {"longitud", "latitud"}},
    } for row in mapped]
    manifest = {
        "construido_utc": datetime.now(timezone.utc).isoformat(),
        "concepto": "Una biblioteca, un punto",
        "fuente_url": source["url"],
        "fuente_pagina": source["page"],
        "atribucion": source["attribution"],
        "archivo_fuente": input_path.name,
        "fuente_sha256": hashlib.sha256(data).hexdigest(),
        "fuente_bytes": len(data),
        "adquisicion": acquisition,
        "codificacion_fuente": encoding,
        "codificacion_csv_salida": "utf-8-sig",
        "generador_sha256": file_metadata(Path(__file__))["sha256"],
        "crs_salida": "OGC:CRS84 (longitud, latitud; supuesto WGS84 no confirmado con metadatos del SIC)",
        "envolvente_control": {"oeste_sur_este_norte": MEXICO_ENVELOPE, "es_frontera_territorial": False},
        "fechas_modificacion_registro": {
            "minima": min(valid_dates) if valid_dates else None,
            "maxima": max(valid_dates) if valid_dates else None,
            "ausentes_o_invalidas": invalid_dates,
            "representan_fecha_de_apertura_o_verificacion": False,
        },
        "calidad": summary,
        "advertencias": [] if mapped else ["Ningún registro es cartografiable; consultar revision.csv. No hay puntos para un mapa."],
        "notas": [
            "Directorio SIC/RNBP; no es un censo de todas las bibliotecas de México ni prueba de apertura actual.",
            "Cartografiable significa que pasa controles automáticos; no acredita exactitud de la sede ni pertenencia al territorio.",
            "No se consultan fichas, geocodifican, intercambian ejes, redondean ni desplazan coordenadas.",
            "Coordenadas inválidas, cero o exteriores a la envolvente se separan, no se corrigen.",
            "IDs conflictivos se separan completos; de duplicados idénticos se conserva la primera aparición.",
            "Coordenadas compartidas se conservan con alerta; no prueban duplicación ni co-ubicación real.",
            "registro_csv es el ordinal de registro desde 1, no el número de línea física.",
            "CSV original intacto; textos derivados con entidades HTML decodificadas, NFC y espacios de extremos eliminados.",
            "IDs y códigos postales se mantienen como texto; no se infieren ceros faltantes.",
            "Licencia de reutilización pendiente de verificar; la descarga pública no la acredita.",
            "El manifiesto se publica al final; verificar hashes antes de usar salidas de una ejecución interrumpida.",
        ],
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".build-", dir=output_dir) as temporary:
        staged = Path(temporary)
        write_csv(staged / "registros.csv", records)
        write_csv(staged / "bibliotecas.csv", mapped)
        write_csv(staged / "revision.csv", review)
        write_json(staged / "bibliotecas.geojson", {"type": "FeatureCollection", "features": features})
        manifest["archivos"] = {name: file_metadata(staged / name) for name in OUTPUTS}
        write_json(staged / "manifest.json", manifest)
        for name in [*OUTPUTS, "manifest.json"]:
            os.replace(staged / name, output_dir / name)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, help="Leer un CSV local sin descargar ni atribuirle fecha de adquisición")
    parser.add_argument("--encoding", choices=["cp1252", "latin-1", "utf-8", "utf-8-sig"], help="Codificación explícita; por defecto la de day.json")
    parser.add_argument("--out", type=Path, default=DAY_DIR / "data" / "processed", help="Directorio de derivados")
    args = parser.parse_args()
    helper = runpy.run_path(str(DAY_DIR.parent / "scripts" / "daily_starter.py"))
    try:
        config = helper["load_config"](DAY_DIR)
        source = next(s for s in config["sources"] if s["id"] == "libraries")
        input_path = args.csv if args.csv is not None else DAY_DIR / "data" / "raw" / source["filename"]
        if args.csv is None:
            helper["verify_cache"](input_path, source)
            acquisition = {"modo": "cache_verificada", **json.loads(helper["provenance_path"](input_path).read_text(encoding="utf-8"))}
        else:
            acquisition = {"modo": "archivo_local", "fecha_adquisicion": None, "origen_no_verificado": True}
        manifest = build_dataset(input_path, args.out, source, args.encoding or source.get("encoding", "utf-8-sig"), acquisition)
        quality = manifest["calidad"]
        print(f"OK: {quality['registros_leidos']:,} registros; {quality['cartografiables']:,} cartografiables; {quality['revision']:,} en revisión.")
        for warning in manifest["advertencias"]:
            print(f"ADVERTENCIA: {warning}")
        print(f"Salidas: {args.out.resolve()}")
        print("WGS84 supuesto, licencia y precisión de sedes pendientes de verificar. No se ha creado un mapa.")
        return 0
    except (OSError, ValueError, csv.Error, helper["StarterError"]) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
