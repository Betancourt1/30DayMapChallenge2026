#!/usr/bin/env python3
"""Estima y cartografía visibilidad estelar en tres regiones urbanas.

Uso: python mapa.py --config config.json
Consulte METODOLOGIA.md para unidades, ecuaciones y limitaciones.
Las descargas se conservan en data/ y las escrituras se completan con rename.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

import astropy.units as u
from astropy.coordinates import AltAz, EarthLocation, SkyCoord
from astropy.time import Time
from astropy.utils import iers
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
import numpy as np
from pyproj import Transformer
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject
from rasterio.transform import from_origin
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ATLAS_URL = "https://datapub.gfz-potsdam.de/download/10.5880.GFZ.1.4.2016.001/World_Atlas_2015.zip"
STARS_URL = "https://raw.githubusercontent.com/brettonw/YaleBrightStarCatalog/master/bsc5-short.json"


def sha256(path: Path) -> str:
    """Calcula la huella de un archivo sin cargarlo entero en memoria."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def download(url: str, destination: Path) -> None:
    """Descarga completa con reintentos HTTP y reemplazo atómico.

    Un archivo terminado se reutiliza. Un .part se sobrescribe al reintentar.
    Se rechaza HTTP 206 para evitar confundir una respuesta parcial con el ZIP.
    """
    if destination.exists():
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    session = requests.Session()
    retry = Retry(total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
    session.mount("https://", HTTPAdapter(max_retries=retry))
    print(f"Descargando {destination.name}", flush=True)
    with session.get(url, stream=True, timeout=(30, 180)) as response:
        response.raise_for_status()
        if response.status_code != 200:
            raise ValueError(f"Se esperaba HTTP 200, recibido {response.status_code}")
        with temporary.open("wb") as output:
            for block in response.iter_content(1024 * 1024):
                output.write(block)
        expected = response.headers.get("Content-Length")
        if expected and not response.headers.get("Content-Encoding") and temporary.stat().st_size != int(expected):
            raise ValueError(f"Descarga incompleta de {url}")
    temporary.replace(destination)


def prepare_data(directory: Path) -> tuple[Path, Path]:
    """Obtiene el catálogo y extrae solamente el TIFF y su aviso de uso.

    Se usan nombres explícitos, evitando extractall y rutas arbitrarias del ZIP.
    El ZIP global requiere unos 653 MiB y el TIFF unos 2.8 GiB adicionales.
    """
    directory.mkdir(parents=True, exist_ok=True)
    stars = directory / "bsc5-short.json"
    download(STARS_URL, stars)
    atlas = directory / "World_Atlas_2015.tif"
    if not atlas.exists():
        archive = directory / "World_Atlas_2015.zip"
        download(ATLAS_URL, archive)
        with zipfile.ZipFile(archive) as package:
            for member in ["README.txt", "World_Atlas_2015.tif"]:
                target = directory / member
                temporary = target.with_suffix(target.suffix + ".part")
                with package.open(member) as source, temporary.open("wb") as output:
                    shutil.copyfileobj(source, output, 1024 * 1024)
                temporary.replace(target)
    return atlas, stars


def load_stars(path: Path, catalog_limit: float) -> tuple[SkyCoord, np.ndarray]:
    """Lee coordenadas J2000 y magnitud V, limitando el catálogo a V <= 6.5.

    Los componentes catalogados se cuentan individualmente. Las binarias
    no resueltas y estrellas variables son una limitación de este conteo.
    """
    rows = json.loads(path.read_text(encoding="utf-8"))
    magnitudes = np.array([float(row["V"]) for row in rows])
    coordinates = SkyCoord(
        [row["RA"] for row in rows], [row["Dec"] for row in rows],
        unit=(u.hourangle, u.deg), frame="icrs",
    )
    selected = np.isfinite(magnitudes) & (magnitudes <= catalog_limit)
    return coordinates[selected], magnitudes[selected]


def limiting_magnitude(artificial: np.ndarray, natural: float) -> np.ndarray:
    """Convierte mcd/m² artificiales en magnitud límite aproximada.

    Se suma el fondo natural antes de convertir a mag/arcsec². Se emplea
    la relación Schaefer/Knoll recogida por Birriel et al. (2014), ec. 1.
    El cero fotométrico adoptado satisface mu=22 cuando B=0.174 mcd/m².
    """
    brightness = 22.0 - 2.5 * np.log10((artificial + natural) / 0.174)
    return 7.93 - 5.0 * np.log10(10.0 ** (4.316 - brightness / 5.0) + 1.0)


def sample_atlas(atlas: Path, city: dict, config: dict) -> tuple[np.ndarray, dict]:
    """Remuestrea por vecino más cercano a una ventana UTM de tamaño común.

    La celda de salida es 1 km. No se suaviza ni se interpreta el remuestreo
    como ganancia de resolución. Los nodata y negativos se conservan como NaN.
    """
    crs = f"EPSG:{city['epsg']}"
    project = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    center_x, center_y = project.transform(city["lon"], city["lat"])
    size = config["width_km"] * 1000
    resolution = config["cell_m"]
    cells = int(round(size / resolution))
    transform = from_origin(center_x - size / 2, center_y + size / 2, resolution, resolution)
    destination = np.full((cells, cells), np.nan, dtype="float32")
    with rasterio.open(atlas) as source:
        if source.crs is None:
            raise ValueError("El atlas carece de CRS")
        reproject(
            source=rasterio.band(source, 1), destination=destination,
            src_transform=source.transform, src_crs=source.crs,
            src_nodata=source.nodata, dst_transform=transform, dst_crs=crs,
            dst_nodata=np.nan, resampling=Resampling.nearest,
        )
    destination[destination < 0] = np.nan
    if not np.any(np.isfinite(destination)):
        raise ValueError(f"Sin cobertura para {city['name']}")
    return destination, {"crs": crs, "transform": transform}


def visible_distribution(coordinates: SkyCoord, magnitudes: np.ndarray,
                         city: dict, config: dict) -> np.ndarray:
    """Devuelve magnitudes aparentes ordenadas de estrellas altas en el cielo.

    Se calcula la geometría en el centro de cada ventana. Todas sus celdas
    comparten la muestra astronómica para aislar la variación del brillo.
    La extinción k*secz usa un k fijo y editable en las tres ciudades.
    """
    iers.conf.auto_download = False
    location = EarthLocation.from_geodetic(city["lon"] * u.deg, city["lat"] * u.deg,
                                          city["height_m"] * u.m)
    frame = AltAz(obstime=Time(config["utc"]), location=location, pressure=0 * u.hPa)
    horizontal = coordinates.transform_to(frame)
    selected = horizontal.alt.deg >= config["min_altitude_deg"]
    observed = magnitudes[selected] + config["extinction_mag"] * horizontal.secz[selected].value
    return np.sort(observed)


def percentages(distribution: np.ndarray, threshold: np.ndarray,
                dark_threshold: float, offset: float = 0) -> tuple[np.ndarray, int]:
    """Calcula 100*Nvisible/Noscuro con el mismo observador en ambos escenarios.

    offset desplaza ambos umbrales y sirve como sensibilidad determinista,
    sin interpretación probabilística ni de intervalo de confianza.
    """
    denominator = int(np.searchsorted(distribution, dark_threshold + offset, side="right"))
    if denominator == 0:
        raise ValueError("El cielo de referencia no contiene estrellas en esta configuración")
    counts = np.searchsorted(distribution, threshold + offset, side="right")
    result = 100.0 * counts / denominator
    result[~np.isfinite(threshold)] = np.nan
    if np.nanmax(result) > 100.00001:
        raise ValueError("Conteo visible superior a la referencia")
    return result, denominator


def draw_map(results: list[dict], config: dict, output: Path) -> None:
    """Dibuja paneles con extensión y escala cromática comunes, y exporta PNG/PDF."""
    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": "#e7edf3",
                         "axes.labelcolor": "#b2c2d2", "xtick.color": "#b2c2d2",
                         "ytick.color": "#b2c2d2", "font.size": 10})
    figure, axes = plt.subplots(1, 3, figsize=(16, 8), facecolor="#0b1420")
    figure.subplots_adjust(left=.05, right=.96, top=.78, bottom=.27, wspace=.12)
    figure.text(.05, .935, "EL CIELO QUE ALCANZAMOS A VER", fontsize=26, weight="bold")
    figure.text(.05, .88, "Guadalajara · Monterrey · Ciudad de México", fontsize=16, color="#c3d1df")
    figure.text(.05, .832, "Fracción estimada de estrellas de referencia visibles a simple vista · cielo alto", fontsize=12)
    half = config["width_km"] / 2
    palette = plt.get_cmap("cividis").copy()
    palette.set_bad("#55616b")
    for axis, result in zip(axes, results):
        city = result["city"]
        axis.set_facecolor("#0b1420")
        displayed = axis.imshow(result["percentage"], extent=(-half, half, -half, half),
                                cmap=palette, norm=Normalize(0, 100), interpolation="nearest")
        axis.set_title(city["name"], fontsize=15, color="#e7edf3", pad=14)
        axis.scatter([0], [0], s=30, c="white", edgecolors="#142030", zorder=3)
        axis.annotate("Centro", (0, 0), xytext=(5, 6), textcoords="offset points", fontsize=9,
                      bbox={"facecolor": "#0b1420", "alpha": .8, "edgecolor": "none", "pad": 2})
        axis.set_xticks([-40, -20, 0, 20, 40])
        axis.set_yticks([-40, -20, 0, 20, 40])
        axis.set_xlabel("km este / oeste del centro")
        axis.grid(color="white", alpha=.12, linewidth=.5)
        axis.text(.96, .96, "N ↑", transform=axis.transAxes, ha="right", va="top", color="white")
        axis.text(-26, -37, "20 km", ha="center", fontsize=9, color="white")
        # Barra de escala geométrica en coordenadas métricas proyectadas.
        axis.plot([-36, -16], [-32, -32], color="white", linewidth=2)
        axis.text(.025, .96, f"Referencia · {result['dark_count']:,} estrellas",
                  transform=axis.transAxes, ha="left", va="top", fontsize=9,
                  bbox={"facecolor": "#0b1420", "alpha": .85, "edgecolor": "none", "pad": 3})
    axes[0].set_ylabel("km norte / sur del centro")
    bar_axis = figure.add_axes([.30, .17, .40, .022])
    figure.colorbar(displayed, cax=bar_axis, orientation="horizontal", ticks=[0, 20, 40, 60, 80, 100])
    bar_axis.set_xlabel("Estrellas visibles respecto al cielo oscuro de referencia (%)", labelpad=7)
    figure.text(.05, .085, "MODELO HISTÓRICO · Falchi 2016 / VIIRS 2014 · celdas de 1 km · ventanas de 80 × 80 km", fontsize=9)
    figure.text(.05, .058, f"Geometría {config['utc']} UTC · altura ≥ {config['min_altitude_deg']}° · sin Luna ni nubes · brillo cenital uniforme", fontsize=9)
    figure.text(.05, .031, "Yale BSC5 · umbral Schaefer/Knoll · sin obstáculos locales · consulte METODOLOGIA.md", fontsize=9, color="#a1b4c7")
    figure.savefig(output / "comparacion.png", dpi=200, facecolor=figure.get_facecolor())
    figure.savefig(output / "comparacion.pdf", facecolor=figure.get_facecolor())
    plt.close(figure)


def run(config_path: Path, data_dir: Path, output: Path) -> None:
    """Ejecuta descarga, geometría, cálculo, exportación y trazabilidad."""
    config = json.loads(config_path.read_text(encoding="utf-8"))
    if not (60 <= config["min_altitude_deg"] < 90):
        raise ValueError("min_altitude_deg debe estar entre 60 y 90, excluyendo 90")
    if config["natural_mcd_m2"] <= 0 or config["extinction_mag"] < 0:
        raise ValueError("Fondo natural positivo y extinción no negativa requeridos")
    if config["width_km"] != 80 or config["cell_m"] != 1000:
        raise ValueError("Esta composición cartográfica requiere 80 km y celdas de 1000 m")
    if not (0 < config["catalog_limit"] <= 6.5):
        raise ValueError("catalog_limit debe ser positivo y no superar 6.5")
    output.mkdir(parents=True, exist_ok=True)
    atlas, stars = prepare_data(data_dir)
    coordinates, magnitudes = load_stars(stars, config["catalog_limit"])
    dark = float(limiting_magnitude(np.array(0.0), config["natural_mcd_m2"]))
    results, summaries, metadata = [], [], []
    for city in config["cities"]:
        print(f"Calculando {city['name']}", flush=True)
        artificial, geographic = sample_atlas(atlas, city, config)
        distribution = visible_distribution(coordinates, magnitudes, city, config)
        threshold = limiting_magnitude(artificial, config["natural_mcd_m2"])
        percentage, denominator = percentages(distribution, threshold, dark)
        scenarios = [percentages(distribution, threshold, dark, offset)[0] for offset in [-.3, .3]]
        results.append({"city": city, "percentage": percentage, "dark_count": denominator})
        summaries.append({"ciudad": city["name"], "estrellas_referencia": denominator,
                          "min_pct": float(np.nanmin(percentage)), "mediana_pct": float(np.nanmedian(percentage)),
                          "max_pct": float(np.nanmax(percentage)),
                          "mediana_observador_menos_0_3": float(np.nanmedian(scenarios[0])),
                          "mediana_observador_mas_0_3": float(np.nanmedian(scenarios[1])),
                          "celdas_validas": int(np.isfinite(percentage).sum())})
        metadata.append({"city": city["id"], "crs": geographic["crs"],
                         "transform": list(geographic["transform"]), "shape": list(percentage.shape)})
    with (output / "resumen.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(summaries[0]))
        writer.writeheader()
        writer.writerows(summaries)
    draw_map(results, config, output)
    manifest = {"config": config, "grid": metadata, "dark_limiting_magnitude": dark,
                "input_sha256": {atlas.name: sha256(atlas), stars.name: sha256(stars)},
                "sources": {"atlas": ATLAS_URL, "catalog": STARS_URL}}
    (output / "ejecucion.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Resultados en {output.resolve()}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("config.json"))
    parser.add_argument("--data-dir", type=Path, default=Path(__file__).with_name("data"))
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("resultados"))
    arguments = parser.parse_args()
    run(arguments.config, arguments.data_dir, arguments.output)
