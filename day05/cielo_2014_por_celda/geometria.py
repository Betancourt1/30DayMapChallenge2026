"""Conteo celeste para cada centro de celda de la cuadrícula proyectada."""
import numpy as np
import astropy.units as u
from astropy.coordinates import EarthLocation, TETE
from astropy.time import Time
from astropy.utils import iers
from pyproj import Transformer
from rasterio.transform import xy


def calculate_per_cell(coordinates, magnitudes, city, config, geographic, threshold, dark_threshold):
    """Calcula altitud y extinción en cada celda usando coordenadas aparentes.

    TETE y tiempo sidéreo aparente comparten el equinoccio verdadero de fecha.
    Se descarta paralaje topocéntrico estelar, mínimo para el catálogo. Se
    calculan bloques de 128 celdas para limitar memoria.
    """
    iers.conf.auto_download = False
    timestamp = Time(config['utc'])
    apparent = coordinates.transform_to(TETE(obstime=timestamp))
    ra = apparent.ra.radian
    dec = apparent.dec.radian
    transformer = Transformer.from_crs(geographic['crs'], 4326, always_xy=True)
    rows, cols = np.indices(threshold.shape)
    x, y = xy(geographic['transform'], rows.ravel(), cols.ravel(), offset='center')
    lon, lat = transformer.transform(np.asarray(x), np.asarray(y))
    locations = EarthLocation.from_geodetic(lon * u.deg, lat * u.deg, city['height_m'] * u.m)
    sidereal = timestamp.sidereal_time('apparent', longitude=locations.lon).radian
    lat = np.radians(lat)
    flat = threshold.ravel()
    numerator = np.zeros(flat.shape, dtype=np.int32)
    denominator = np.zeros(flat.shape, dtype=np.int32)
    min_sine = np.sin(np.radians(config['min_altitude_deg']))
    for start in range(0, len(flat), 128):
        block = slice(start, start + 128)
        sin_alt = (np.sin(lat[block, None]) * np.sin(dec)[None, :] +
                   np.cos(lat[block, None]) * np.cos(dec)[None, :] *
                   np.cos(sidereal[block, None] - ra[None, :]))
        selected = sin_alt >= min_sine
        safe_sine = np.maximum(sin_alt, min_sine)
        visible_magnitude = magnitudes[None, :] + config['extinction_mag'] / safe_sine
        numerator[block] = np.sum(selected & (visible_magnitude <= flat[block, None]), axis=1)
        denominator[block] = np.sum(selected & (visible_magnitude <= dark_threshold), axis=1)
    if np.any(denominator == 0):
        raise ValueError('Referencia oscura sin estrellas en alguna celda')
    result = 100. * numerator / denominator
    result[~np.isfinite(flat)] = np.nan
    return result.reshape(threshold.shape), denominator.reshape(threshold.shape), numerator.reshape(threshold.shape)
