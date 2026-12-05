#!/usr/bin/env python3
"""Construye el dataset del mapa 'Una biblioteca, un punto'.

Python >= 3.10. Sin dependencias externas.

    python3 extraer_bibliotecas_mexico.py --out datos_bibliotecas
    python3 extraer_bibliotecas_mexico.py --csv fuente_sic_rnbp.csv --out datos_bibliotecas

Fuente: descarga publica SIC/RNBP, Secretaria de Cultura.
No consulta fichas individuales ni geocodifica o desplaza ubicaciones.
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import html
import io
import json
import math
from pathlib import Path
import sys
import time
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


URL = "https://sic.cultura.gob.mx/opendata/d/0_rnbp_directorio.csv"
LANDING = "https://sic.cultura.gob.mx/datos.php?table=rnbp"
MAX_BYTES = 64 * 1024 * 1024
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


def normalize(value: str) -> str:
    return unicodedata.normalize("NFC", html.unescape(value or "")).strip()


def download() -> tuple[bytes, dict]:
    """Una descarga publica; reintenta solo errores transitorios, con TLS verificado."""
    for attempt in range(1, 4):
        try:
            req = Request(URL, headers={"User-Agent": "Bibliotecas-MX-dataset/1.0", "Accept": "text/csv"})
            with urlopen(req, timeout=60) as response:
                data = response.read(MAX_BYTES + 1)
                metadata = {
                    "modo": "descarga",
                    "descargado_utc": datetime.now(timezone.utc).isoformat(),
                    "url_final": response.geturl(),
                    "http": response.status,
                    "content_type": response.headers.get("Content-Type"),
                    "last_modified_http": response.headers.get("Last-Modified"),
                    "intentos": attempt,
                }
            if len(data) > MAX_BYTES:
                raise ValueError("La respuesta supera 64 MiB; revisar manualmente la fuente.")
            return data, metadata
        except HTTPError as exc:
            # No reintentar bloqueos de acceso ni evadir autenticacion.
            if exc.code not in {500, 502, 503, 504} or attempt == 3:
                raise
        except (URLError, TimeoutError):
            if attempt == 3:
                raise
        time.sleep(attempt * 2)
    raise RuntimeError("No se pudo descargar la fuente.")


def parse_source(data: bytes) -> tuple[list[dict], str]:
    if not data or data.lstrip().lower().startswith((b"<!doctype", b"<html", b"<head")):
        raise ValueError("Respuesta vacia o HTML en lugar de CSV.")
    text = None
    for encoding in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError("No se pudo decodificar el CSV.")
    reader = csv.DictReader(io.StringIO(text, newline=""))
    missing = REQUIRED - set(reader.fieldnames or [])
    if missing:
        raise ValueError(f"El esquema de la fuente cambio; faltan columnas: {sorted(missing)}")
    rows = list(reader)
    if not rows:
        raise ValueError("El CSV no tiene registros.")
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError("Hay filas incompletas o con columnas adicionales; revisar el CSV.")
    ids = [normalize(row["rnbp_id"]) for row in rows]
    if any(not item for item in ids) or len(set(ids)) != len(ids):
        raise ValueError("Hay IDs vacios o duplicados; no se eliminan automaticamente.")
    return rows, encoding


def coordinates(raw: dict) -> tuple[float | None, float | None, str]:
    sx, sy = raw["gmaps_longitud"].strip(), raw["gmaps_latitud"].strip()
    if not sx or not sy:
        return None, None, "coordenada_ausente"
    try:
        lon, lat = float(sx), float(sy)
    except ValueError:
        return None, None, "coordenada_no_numerica"
    if not (math.isfinite(lon) and math.isfinite(lat)):
        return None, None, "coordenada_no_finita"
    if lon == 0 and lat == 0:
        return lon, lat, "coordenadas_0_0"
    # Misma envolvente geografica empleada en el mapa. Es un filtro grueso,
    # no una comprobacion contra costas, limites ni domicilio fisico.
    if not (-118.6 <= lon <= -86.6 and 14.3 <= lat <= 32.8):
        return lon, lat, "fuera_envolvente_mexico"
    return lon, lat, "coordenadas_publicadas_en_rango"


def clean_rows(raw_rows: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    all_rows, mapped, excluded = [], [], []
    for raw in raw_rows:
        lon, lat, quality = coordinates(raw)
        row = {target: normalize(raw.get(source, "")) for target, source in TEXT_FIELDS.items()}
        row.update({
            "longitud": lon,
            "latitud": lat,
            "longitud_original": raw["gmaps_longitud"],
            "latitud_original": raw["gmaps_latitud"],
            "calidad_coordenadas": quality,
            "estado_operativo": "no_informado",
        })
        all_rows.append(row)
        (mapped if quality == "coordenadas_publicadas_en_rango" else excluded).append(row)
    if not mapped:
        raise ValueError("Ningun registro tiene coordenadas en el rango esperado.")
    counts = Counter((row["longitud"], row["latitud"]) for row in mapped)
    for row in all_rows:
        row["registros_en_misma_coordenada"] = (
            counts[(row["longitud"], row["latitud"])]
            if row["calidad_coordenadas"] == "coordenadas_publicadas_en_rango" else 0
        )
    return all_rows, mapped, excluded


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("datos_bibliotecas"), help="Directorio de salida")
    parser.add_argument("--csv", type=Path, help="Usar el CSV bruto local, sin acceder a Internet")
    parser.add_argument("--sha256", help="Exigir un checksum concreto para reproducir una version")
    args = parser.parse_args()

    if args.csv:
        data = args.csv.read_bytes()
        acquisition = {"modo": "archivo_local", "archivo": str(args.csv.resolve())}
    else:
        data, acquisition = download()
    checksum = hashlib.sha256(data).hexdigest()
    if args.sha256 and checksum.lower() != args.sha256.lower():
        raise ValueError(f"La fuente no coincide con el checksum solicitado. Recibido: {checksum}")
    raw, encoding = parse_source(data)
    all_rows, mapped, excluded = clean_rows(raw)

    # Solo escribir salidas una vez que la fuente y su estructura son validas.
    args.out.mkdir(parents=True, exist_ok=True)
    fields = list(all_rows[0])
    (args.out / "fuente_sic_rnbp.csv").write_bytes(data)
    write_csv(args.out / "bibliotecas_todas.csv", all_rows, fields)
    write_csv(args.out / "bibliotecas_mapeadas.csv", mapped, fields)
    write_csv(args.out / "bibliotecas_sin_coordenadas.csv", excluded, fields)
    features = [{
        "type": "Feature",
        "id": row["id_sic"],
        "geometry": {"type": "Point", "coordinates": [row["longitud"], row["latitud"]]},
        "properties": {key: value for key, value in row.items() if key not in {"longitud", "latitud"}},
    } for row in mapped]
    geojson = {"type": "FeatureCollection", "features": features}
    (args.out / "bibliotecas.geojson").write_text(
        json.dumps(geojson, ensure_ascii=False, allow_nan=False), encoding="utf-8")

    positions = Counter((row["longitud"], row["latitud"]) for row in mapped)
    dated = [row["fecha_modificacion_registro"] for row in all_rows if row["fecha_modificacion_registro"]]
    manifest = {
        "generado_utc": datetime.now(timezone.utc).isoformat(),
        "fuente_url": URL,
        "fuente_pagina": LANDING,
        "fuente_sha256": checksum,
        "fuente_bytes": len(data),
        "fuente_encoding": encoding,
        "adquisicion": acquisition,
        "registros_fuente": len(raw),
        "registros_mapeables": len(mapped),
        "registros_excluidos": len(excluded),
        "motivos_exclusion": dict(Counter(row["calidad_coordenadas"] for row in excluded)),
        "pares_coordenadas_distintos": len(positions),
        "registros_en_coordenadas_compartidas": sum(n for n in positions.values() if n > 1),
        "ultima_modificacion_registro_publicada": max(dated, default=None),
        "registros_por_estado": dict(sorted(Counter(row["estado"] for row in mapped).items())),
        "crs_asumido": "EPSG:4326; GeoJSON en orden longitud, latitud",
        "validaciones": "Esquema requerido; IDs unicos; coordenadas finitas y dentro de envolvente Mexico",
        "notas": [
            "Un punto corresponde a un registro de biblioteca, no a un prestamo.",
            "Los nombres se decodifican de entidades HTML y se normalizan a Unicode NFC.",
            "Los IDs y codigos postales se conservan como texto.",
            "No se deduplican bibliotecas por nombre ni por ubicacion; no hay jitter.",
            "La descarga no incluye estado abierta/cerrada: estado_operativo=no_informado.",
            "La fecha de descarga no equivale a actualizacion de los registros.",
            "El filtro de rango no verifica la ubicacion fisica ni pertenencia a un estado o municipio.",
            "No se genera la columna fuera_geometria_generalizada del paquete del mapa; aquella era una comprobacion adicional contra sus limites cartograficos.",
            "Los conteos pueden cambiar si el SIC actualiza la fuente; usar --csv y --sha256 para fijar version.",
        ],
    }
    (args.out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Fuente: {len(raw):,} registros")
    print(f"Mapeables: {len(mapped):,}; excluidos: {len(excluded):,}; ubicaciones distintas: {len(positions):,}")
    print(f"SHA-256: {checksum}")
    print(f"Salidas: {args.out.resolve()}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, RuntimeError, OSError, csv.Error) as exc:
        sys.exit(f"ERROR: {exc}")
