"""
Prepara los datos de viajes para el mapa de Kepler.gl y el video por hora.

Entrada:
    datos/datos_abiertos_2026_09.csv   (codificación cp1252)

Salidas en datos_procesados/:
    arcos_hora.csv      Flujos origen-destino agregados por hora
    origenes_hora.csv   Estaciones de origen agregadas por hora
    destinos_hora.csv   Estaciones de destino agregadas por hora
    resumen_horas.csv   Totales de viajes por hora (todas las horas, 0-23)
    metadatos.json      Resumen del dataset y cobertura de los flujos
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[1]
RAW = BASE / "datos" / "datos_abiertos_2026_09.csv"
OUT = BASE / "datos_procesados"
POR_FRAME = "--frames" in sys.argv
if POR_FRAME:
    OUT = BASE / "datos_procesados" / "frames"
OUT.mkdir(parents=True, exist_ok=True)

# Los nombres originales incluyen "Año_de_nacimiento"; se renombran a ASCII
# para evitar problemas de codificación entre scripts.
COLUMNAS = [
    "Viaje_Id",
    "Usuario_Id",
    "Genero",
    "Anio_nac",
    "Inicio",
    "Fin",
    "Origen_Id",
    "Destino_Id",
    "lat_origen",
    "lon_origen",
    "des_origen",
    "lat_destino",
    "lon_destino",
    "des_destino",
]

# Un flujo se dibuja si tiene al menos 2 viajes en esa hora. Con 1 viaje por
# hora los arcos son ruido visual y además son casi todos irrepetibles.
MIN_VIAJES_FLUJO = 1 if POR_FRAME else 4

RADIO_TIERRA_KM = 6371.0088


def haversine_km(lat1, lon1, lat2, lon2):
    """Distancia en línea recta entre dos coordenadas (km)."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    return 2 * RADIO_TIERRA_KM * np.arcsin(np.sqrt(a))


def main() -> None:
    print(f"Leyendo {RAW.name} ...")
    df = pd.read_csv(RAW, encoding="cp1252", low_memory=False)
    df.columns = COLUMNAS

    # 758 filas duplicadas exactas en el archivo original.
    df = df.drop_duplicates(subset=["Viaje_Id"]).copy()

    df["inicio"] = pd.to_datetime(df["Inicio"], format="%d/%m/%Y %H:%M")
    df["fin"] = pd.to_datetime(df["Fin"], format="%d/%m/%Y %H:%M")
    df["Hora"] = df["inicio"].dt.hour.astype("int8")
    if POR_FRAME:
        segundos = (df["inicio"].dt.hour * 3600 + df["inicio"].dt.minute * 60 - 5 * 3600) % 86400
        assert (segundos < 21 * 3600).all(), "Viajes fuera del servicio"
        df["Hora"] = (segundos * 990 // (21 * 3600)).astype(int)
    df["dur_min"] = (df["fin"] - df["inicio"]).dt.total_seconds() / 60

    for col in ("des_origen", "des_destino"):
        df[col] = df[col].str.strip()

    df["dist_km"] = haversine_km(
        df["lat_origen"], df["lon_origen"], df["lat_destino"], df["lon_destino"]
    )

    total_viajes = int(len(df))
    estaciones = int(
        pd.concat([df["Origen_Id"], df["Destino_Id"]]).nunique()
    )
    usuarios = int(df["Usuario_Id"].nunique())

    # ---------------------------------------------------------------- resumen
    resumen = (
        df.groupby("Hora")
        .agg(
            viajes=("Viaje_Id", "size"),
            usuarios=("Usuario_Id", "nunique"),
            dur_med=("dur_min", "median"),
            dist_med=("dist_km", "median"),
        )
        .reindex(range(990 if POR_FRAME else 24))
        .fillna({"viajes": 0, "usuarios": 0})
        .reset_index()
    )
    resumen["viajes"] = resumen["viajes"].astype(int)
    resumen["usuarios"] = resumen["usuarios"].astype(int)
    resumen["dur_med"] = resumen["dur_med"].round(1)
    resumen["dist_med"] = resumen["dist_med"].round(3)

    # --------------------------------------------------------------- puntos
    origenes = (
        df.groupby(["Origen_Id", "Hora"], as_index=False)
        .agg(
            lat=("lat_origen", "first"),
            lon=("lon_origen", "first"),
            nombre=("des_origen", "first"),
            viajes=("Viaje_Id", "size"),
        )
        .rename(columns={"Origen_Id": "estacion_id"})
    )
    origenes["viajes"] = origenes["viajes"].astype(int)
    origenes["lat"] = origenes["lat"].round(6)
    origenes["lon"] = origenes["lon"].round(6)
    origenes = origenes.sort_values(["Hora", "viajes"]).reset_index(drop=True)

    destinos = (
        df.groupby(["Destino_Id", "Hora"], as_index=False)
        .agg(
            lat=("lat_destino", "first"),
            lon=("lon_destino", "first"),
            nombre=("des_destino", "first"),
            viajes=("Viaje_Id", "size"),
        )
        .rename(columns={"Destino_Id": "estacion_id"})
    )
    destinos["viajes"] = destinos["viajes"].astype(int)
    destinos["lat"] = destinos["lat"].round(6)
    destinos["lon"] = destinos["lon"].round(6)
    destinos = destinos.sort_values(["Hora", "viajes"]).reset_index(drop=True)

    # ---------------------------------------------------------------- arcos
    arcos = (
        df.groupby(["Origen_Id", "Destino_Id", "Hora"], as_index=False)
        .agg(
            lat0=("lat_origen", "first"),
            lon0=("lon_origen", "first"),
            lat1=("lat_destino", "first"),
            lon1=("lon_destino", "first"),
            des_origen=("des_origen", "first"),
            des_destino=("des_destino", "first"),
            viajes=("Viaje_Id", "size"),
        )
        .rename(columns={"Origen_Id": "origen_id", "Destino_Id": "destino_id"})
    )
    arcos["viajes"] = arcos["viajes"].astype(int)
    arcos["dist_km"] = haversine_km(
        arcos["lat0"], arcos["lon0"], arcos["lat1"], arcos["lon1"]
    ).round(3)
    for col in ("lat0", "lon0", "lat1", "lon1"):
        arcos[col] = arcos[col].round(6)

    arcos_todos = arcos.copy()
    arcos = arcos[arcos["viajes"] >= MIN_VIAJES_FLUJO].copy()
    arcos = arcos.sort_values(["Hora", "viajes"]).reset_index(drop=True)

    # --------------------------------------------------------------- guardar
    resumen.to_csv(OUT / "resumen_horas.csv", index=False, encoding="utf-8")
    origenes.to_csv(OUT / "origenes_hora.csv", index=False, encoding="utf-8")
    destinos.to_csv(OUT / "destinos_hora.csv", index=False, encoding="utf-8")
    arcos.to_csv(OUT / "arcos_hora.csv", index=False, encoding="utf-8")

    meta = {
        "archivo_origen": RAW.name,
        "periodo": "2026-09-01 a 2026-09-30",
        "total_viajes": total_viajes,
        "usuarios": usuarios,
        "estaciones": estaciones,
        "filas_od_hora_totales": int(len(arcos_todos)),
        "filas_od_hora_dibujadas": int(len(arcos)),
        "min_viajes_por_flujo_hora": MIN_VIAJES_FLUJO,
        "viajes_en_arcos": int(arcos["viajes"].sum()),
        "cobertura_arcos_pct": round(
            100 * arcos["viajes"].sum() / total_viajes, 2
        ),
        "viajes_por_hora": {
            str(int(r.Hora)): int(r.viajes) for r in resumen.itertuples()
        },
        "viaje_maximo_por_hora": int(resumen["viajes"].max()),
    }
    (OUT / "metadatos.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("\nResumen")
    print(f"  Viajes únicos:       {total_viajes:,}")
    print(f"  Usuarios:            {usuarios:,}")
    print(f"  Estaciones:          {estaciones:,}")
    print(f"  Filas OD-hora:       {len(arcos_todos):,}")
    print(f"  Arcos dibujados:     {len(arcos):,} (>= {MIN_VIAJES_FLUJO} viajes/hora)")
    print(f"  Cobertura de arcos:  {meta['cobertura_arcos_pct']}% de los viajes")
    print(f"  Puntos origen:       {len(origenes):,}")
    print(f"  Puntos destino:      {len(destinos):,}")
    print(f"  Salida:              {OUT}")


if __name__ == "__main__":
    main()
