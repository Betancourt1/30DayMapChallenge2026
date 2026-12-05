#!/usr/bin/env python3
"""Convierte el dataset de fichas en un GeoJSON de puntos.

Uso:
    python scripts/exportar_geojson.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ENTRADA = BASE / "datos_fichas.jsonl"
SALIDA = BASE / "datos_fichas.geojson"

PROPIEDADES = [
    "id_aviso",
    "titulo_anuncio",
    "operacion",
    "precio",
    "moneda",
    "precio_renta",
    "precio_venta",
    "mantenimiento_mxn",
    "mantenimiento_incluido",
    "colonia",
    "ciudad",
    "estado",
    "recamaras",
    "banos",
    "estacionamientos",
    "m2_construccion",
    "amueblado",
    "anunciante",
    "anunciante_tipo",
    "url",
    "alertas",
    "estado_descarga",
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entrada", type=Path, default=ENTRADA)
    parser.add_argument("--salida", type=Path, default=SALIDA)
    args = parser.parse_args()

    features = []
    sin_coordenadas = 0
    with args.entrada.open(encoding="utf-8") as fh:
        for linea in fh:
            linea = linea.strip()
            if not linea:
                continue
            fila = json.loads(linea)
            lat, lng = fila.get("latitud"), fila.get("longitud")
            if not isinstance(lat, (int, float)) or not isinstance(lng, (int, float)):
                sin_coordenadas += 1
                continue
            features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [lng, lat]},
                    "properties": {clave: fila.get(clave) for clave in PROPIEDADES},
                }
            )

    coleccion = {"type": "FeatureCollection", "features": features}
    args.salida.write_text(
        json.dumps(coleccion, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"Features: {len(features)}")
    print(f"Sin coordenadas: {sin_coordenadas}")
    print(f"GeoJSON: {args.salida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
