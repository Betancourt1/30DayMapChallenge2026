"""
Genera un video MP4 de la evolución horaria de los viajes.

1. Abre mapa_viajes.html en Chrome headless (Playwright).
2. Oculta el panel y los controles de Kepler.
3. Cambia el filtro de hora (0-23) y captura un giro continuo a 30 fps.
4. Compone cada frame con título, hora, total de viajes, leyenda y barra.
5. Codifica el video con ffmpeg.

Salida:
    video_viajes_por_hora.mp4
    video_frames/final/giro_0000.png ... (2560 x 1440)
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

BASE = Path(__file__).resolve().parents[1]
HTML = BASE / "video_frames" / "mapa_frames.html"
DATA = BASE / "datos_procesados" / "frames"
FRAMES_RAW = BASE / "video_frames" / "raw"
FRAMES_FINAL = BASE / "video_frames" / "final"
VIDEO = BASE / "video_viajes_por_hora.mp4"

ANCHO, ALTO = 1280, 720
SEGUNDOS_POR_HORA = 1.6
SEGUNDOS_HORA_VACIA = 0.7
SEGUNDOS_HORA_CASI_VACIA = 1.0
FPS = 30
HORAS_SERVICIO = list(range(5, 24)) + [0, 1]

CIAN = (0, 229, 255)
MAGENTA = (255, 79, 163)
BLANCO = (234, 242, 251)
GRIS = (159, 178, 200)
GRIS_OSCURO = (127, 149, 173)
FONDO_PANEL = (7, 11, 18, 218)
BORDE_PANEL = (255, 255, 255, 28)

FUENTE_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
FUENTE_REGULAR = r"C:\Windows\Fonts\segoeui.ttf"


def fuente(ruta: str, tam: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(ruta, tam)


def gradiente(w: int, h: int, desde: int, hasta: int) -> Image.Image:
    """Overlay negro con alfa vertical."""
    alfa = np.linspace(desde, hasta, h, dtype=np.uint8)
    canal = np.tile(alfa[:, None], (1, w))
    capa = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    capa.putalpha(Image.fromarray(canal, mode="L"))
    return capa


def texto(draw, xy, txt, font, fill, ancla=None):
    draw.text(xy, txt, font=font, fill=fill, anchor=ancla)


def componer_frame(raw_path: Path, salida: Path, hora: int, viajes: int, meta: dict):
    base = Image.open(raw_path).convert("RGBA")
    # Texto a resolucion nativa; solo los bordes reciben un degradado tenue.
    base.alpha_composite(gradiente(base.width, 160, 170, 0), (0, 0))
    base.alpha_composite(gradiente(base.width, 110, 0, 160), (0, base.height - 110))
    draw = ImageDraw.Draw(base)
    texto(draw, (40, 26), "GUADALAJARA · EN BICICLETA", fuente(FUENTE_BOLD, 30), BLANCO)
    texto(draw, (40, 65), "Septiembre 2026", fuente(FUENTE_REGULAR, 23), GRIS)
    texto(draw, (base.width - 40, 22), f"{int((5 * 3600 + hora * 75600 / 990) % 86400) // 3600:02d}:{int((5 * 3600 + hora * 75600 / 990) % 3600) // 60:02d}", fuente(FUENTE_BOLD, 46), BLANCO, "ra")
    texto(draw, (base.width - 40, 78), f"{viajes:,} viajes", fuente(FUENTE_REGULAR, 24), GRIS, "ra")
    y = base.height - 64
    texto(draw, (40, y), "Origen", fuente(FUENTE_REGULAR, 22), CIAN)
    texto(draw, (130, y), "→", fuente(FUENTE_REGULAR, 22), GRIS)
    texto(draw, (165, y), "Destino", fuente(FUENTE_REGULAR, 22), MAGENTA)
    texto(draw, (300, y), "Intervalos de 76 s | Todos los viajes",
          fuente(FUENTE_REGULAR, 20), GRIS)
    texto(draw, (base.width - 40, y), "© OpenStreetMap · © CARTO", fuente(FUENTE_REGULAR, 18), GRIS, "ra")
    x0, x1 = 40, base.width - 40
    draw.line((x0, base.height - 20, x1, base.height - 20), fill=(55, 65, 75), width=3)
    avance = (hora + 1) / 990
    draw.line((x0, base.height - 20, x0 + (x1-x0)*avance, base.height - 20), fill=CIAN, width=3)
    base.convert("RGB").save(salida)


def capturar_frames(meta: dict, preview: bool = False) -> None:
    FRAMES_RAW.mkdir(parents=True, exist_ok=True)
    FRAMES_FINAL.mkdir(parents=True, exist_ok=True)

    viajes_por_hora = {int(k): int(v) for k, v in meta["viajes_por_hora"].items()}

    with sync_playwright() as p:
        navegador = p.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--enable-unsafe-swiftshader"],
        )
        contexto = navegador.new_context(
            viewport={"width": ANCHO, "height": ALTO},
            device_scale_factor=2,
        )
        pagina = contexto.new_page()
        pagina.goto(HTML.as_uri(), wait_until="load", timeout=90_000)

        pagina.wait_for_function(
            "window.__store && window.__store.getState().keplerGl.map && "
            "window.__store.getState().keplerGl.map.visState.filters.length > 0",
            timeout=60_000,
        )

        # Ocultar toda la interfaz de Kepler y nuestros overlays.
        pagina.add_style_tag(
            content="""
            .side-panel--container, .side-bar, .map-control,
            .mapboxgl-ctrl, .maplibregl-ctrl, .maplibre-attribution-container,
            .map-scale, .mapboxgl-ctrl-scale, .maplibregl-ctrl-scale,
            .overlay-html, .notification-panel { display: none !important; }
            html, body { background: #070b12 !important; }
            """
        )

        # Dar tiempo a que carguen el estilo y los tiles del basemap.
        try:
            pagina.wait_for_load_state("networkidle", timeout=30_000)
        except Exception:
            pass
        pagina.wait_for_timeout(12_000)

        pagina.evaluate("""() => {
            const store = window.__store, k = window.__kepler;
            store.dispatch(k.updateMap({pitch: 55, bearing: -35, zoom: 12.5}));
            const layer = store.getState().keplerGl.map.visState.layers.find(l => l.id === 'flujos_od');
            store.dispatch(k.layerVisConfigChange(layer, {opacity: 0.22, thickness: 0.65}));
        }""")
        total = 990
        for indice in ([613] if preview else range(total)):
            bearing = -35 + 90 * indice / (total - 1)
            pagina.evaluate(f"""() => {{
                window.__store.dispatch(window.__kepler.setFilter(0, 'value', [{indice}, {indice}]));
                window.__store.dispatch(window.__kepler.updateMap({{bearing: {bearing}}}));
            }}""")
            pagina.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
            raw = FRAMES_RAW / "actual.png"
            pagina.screenshot(path=str(raw))
            salida = BASE / "video_frames" / "preview.png" if preview else FRAMES_FINAL / f"giro_{indice:04d}.png"
            componer_frame(raw, salida, indice, viajes_por_hora.get(indice, 0), meta)
            if indice % 30 == 0:
                print(f"  {indice + 1}/{total} frames", flush=True)

        navegador.close()


def duracion_hora(viajes: int) -> float:
    """Las horas sin servicio se muestran menos tiempo para no cortar el ritmo."""
    if viajes == 0:
        return SEGUNDOS_HORA_VACIA
    if viajes < 100:
        return SEGUNDOS_HORA_CASI_VACIA
    return SEGUNDOS_POR_HORA


def codificar_video(viajes_por_hora: dict[int, int]) -> None:
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg no está disponible en PATH")

    duracion = 33.0
    comando = [
        "ffmpeg",
        "-y",
        "-framerate",
        str(FPS),
        "-i",
        str(FRAMES_FINAL / "giro_%04d.png"),
        "-vf",
        f"fps={FPS},format=yuv420p,fade=t=in:st=0:d=0.6,"
        f"fade=t=out:st={duracion - 0.8:.2f}:d=0.8",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "16",
        "-movflags",
        "+faststart",
        # Recortar a la duracion del servicio.
        "-t",
        f"{duracion:.3f}",
        str(VIDEO),
    ]
    print("Codificando video con ffmpeg ...")
    subprocess.run(comando, check=True)
    print(f"Video guardado en {VIDEO}")


def main() -> None:
    meta = json.loads((DATA / "metadatos.json").read_text(encoding="utf-8"))
    viajes_por_hora = {int(k): int(v) for k, v in meta["viajes_por_hora"].items()}
    print("Capturando giro 3D ...")
    preview = "--preview" in sys.argv
    capturar_frames(meta, preview=preview)
    if not preview:
        codificar_video(viajes_por_hora)


if __name__ == "__main__":
    main()
