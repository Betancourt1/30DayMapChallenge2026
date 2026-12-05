"""
Genera el HTML interactivo de Kepler.gl con:
  - arcos OD de dos colores (origen cian -> destino magenta)
  - puntos de origen y destino
  - filtro único de hora que controla los tres datasets

Salida:
    mapa_viajes.html
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
from keplergl import KeplerGl

BASE = Path(__file__).resolve().parents[1]
DATA = BASE / "datos_procesados"
OUT_HTML = BASE / "mapa_viajes.html"

CIAN = [0, 229, 255]
MAGENTA = [255, 79, 163]
FONDO_PUNTO = [5, 8, 14]

PALETA = {
    "name": "Global Warming",
    "type": "sequential",
    "category": "Uber",
    "colors": ["#4C0035", "#880030", "#B72F15", "#D6610A", "#EF9100", "#FFC300"],
}


def cargar_datos():
    arcos = pd.read_csv(DATA / "arcos_hora.csv", encoding="utf-8")
    origenes = pd.read_csv(DATA / "origenes_hora.csv", encoding="utf-8")
    destinos = pd.read_csv(DATA / "destinos_hora.csv", encoding="utf-8")
    meta = json.loads((DATA / "metadatos.json").read_text(encoding="utf-8"))
    return arcos, origenes, destinos, meta


def capa_arcos(max_viajes: int) -> dict:
    return {
        "id": "flujos_od",
        "type": "arc",
        "config": {
            "dataId": "arcos",
            "label": "Flujos OD · origen → destino",
            "color": CIAN,
            "columns": {
                "lat0": "lat0",
                "lng0": "lon0",
                "lat1": "lat1",
                "lng1": "lon1",
            },
            "isVisible": True,
            "visConfig": {
                "opacity": 0.46,
                "thickness": 1,
                "colorRange": PALETA,
                "sizeRange": [1, 16],
                "targetColor": MAGENTA,
                "targetArrowEnabled": False,
                "targetArrowShape": "chevron",
                "targetArrowSize": 16,
            },
        },
        "visualChannels": {
            "colorField": None,
            "colorScale": "quantile",
            "sizeField": {"name": "viajes", "type": "integer"},
            "sizeScale": "sqrt",
            "sizeDomain": [1, max_viajes],
        },
    }


def capa_puntos(
    layer_id: str,
    data_id: str,
    label: str,
    color: list[int],
    radius_range: list[int],
    max_viajes: int,
    opacity: float,
) -> dict:
    return {
        "id": layer_id,
        "type": "point",
        "config": {
            "dataId": data_id,
            "label": label,
            "color": color,
            "columns": {"lat": "lat", "lng": "lon", "altitude": None},
            "isVisible": True,
            "visConfig": {
                "radius": radius_range[0],
                "fixedRadius": False,
                "opacity": opacity,
                "outline": False,
                "thickness": 1.2,
                "strokeColor": FONDO_PUNTO,
                "colorRange": PALETA,
                "strokeColorRange": PALETA,
                "radiusRange": radius_range,
                "filled": True,
            },
        },
        "visualChannels": {
            "colorField": None,
            "colorScale": "quantile",
            "sizeField": {"name": "viajes", "type": "integer"},
            "sizeScale": "sqrt",
            "sizeDomain": [1, max_viajes],
        },
    }


def construir_config(arcos, origenes, destinos) -> dict:
    max_arcos = int(arcos["viajes"].max())
    max_origenes = int(origenes["viajes"].max())
    max_destinos = int(destinos["viajes"].max())

    return {
        "version": "v1",
        "config": {
            "visState": {
                "filters": [
                    {
                        "id": "filtro_hora",
                        "dataId": ["arcos", "origenes", "destinos"],
                        "name": ["Hora", "Hora", "Hora"],
                        "type": "range",
                        "value": [18, 18],
                        "fieldIdx": [4, 2, 2],
                        "domain": [0, 23],
                        "fixedDomain": True,
                        "step": 1,
                        "plotType": {"type": "histogram"},
                        "view": "side",
                        "enabled": True,
                        "animationWindow": "free",
                        "speed": 1,
                        "isAnimating": False,
                        "yAxis": None,
                        "gpu": False,
                    }
                ],
                # El primer layer de la lista se dibuja encima. Los arcos van al
                # final para que los puntos de estación queden visibles.
                "layers": [
                    capa_puntos(
                        "destinos_puntos",
                        "destinos",
                        "Destinos · llegadas",
                        MAGENTA,
                        [3, 22],
                        max_destinos,
                        0.92,
                    ),
                    capa_puntos(
                        "origenes_puntos",
                        "origenes",
                        "Orígenes · salidas",
                        CIAN,
                        [5, 32],
                        max_origenes,
                        0.82,
                    ),
                    capa_arcos(max_arcos),
                ],
                "interactionConfig": {
                    "tooltip": {
                        "fieldsToShow": {
                            "arcos": [
                                {"name": "des_origen", "format": None},
                                {"name": "des_destino", "format": None},
                                {"name": "viajes", "format": None},
                                {"name": "Hora", "format": None},
                                {"name": "dist_km", "format": None},
                            ],
                            "origenes": [
                                {"name": "nombre", "format": None},
                                {"name": "viajes", "format": None},
                                {"name": "Hora", "format": None},
                            ],
                            "destinos": [
                                {"name": "nombre", "format": None},
                                {"name": "viajes", "format": None},
                                {"name": "Hora", "format": None},
                            ],
                        },
                        "compareMode": False,
                        "compareType": "absolute",
                        "enabled": True,
                    },
                    "brush": {"size": 0.5, "enabled": False},
                    "geocoder": {"enabled": False},
                    "coordinate": {"enabled": False},
                },
                "layerBlending": "normal",
                "splitMaps": [],
                "animationConfig": {"currentTime": None, "speed": 1},
            },
            "mapState": {
                "bearing": 0,
                "dragRotate": False,
                "latitude": 20.6768,
                "longitude": -103.36,
                "pitch": 0,
                "zoom": 12.8,
                "isSplit": False,
            },
            "mapStyle": {
                "styleType": "dark-matter",
                "topo": False,
                "terrain": False,
                "buildings": False,
                "label": True,
                "road": True,
                "showCompass": True,
                "showScale": True,
                "showLegend": True,
                "showPanel": True,
                "showMapStyle": True,
            },
        },
    }


CSS_OVERLAY = r"""
<style>
  #cargando {
    position: fixed; inset: 0; z-index: 99999;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    background: #070b12; color: #dbe6f3;
    font-family: "Segoe UI", system-ui, sans-serif;
    transition: opacity .8s ease;
  }
  #cargando .spinner {
    width: 34px; height: 34px; border-radius: 50%;
    border: 3px solid rgba(0,229,255,.18); border-top-color: #00e5ff;
    animation: girar 1s linear infinite; margin-bottom: 14px;
  }
  @keyframes girar { to { transform: rotate(360deg); } }
  .overlay-html {
    position: fixed; z-index: 9999; pointer-events: none;
    font-family: "Segoe UI", system-ui, sans-serif;
    color: #eaf2fb;
  }
  #titulo-mapa {
    left: 342px; top: 14px;
    background: rgba(7,11,18,.82);
    border: 1px solid rgba(255,255,255,.14);
    border-radius: 12px; padding: 12px 16px 11px;
    box-shadow: 0 8px 28px rgba(0,0,0,.35);
    backdrop-filter: blur(6px);
  }
  #titulo-mapa .titulo { font-size: 19px; font-weight: 650; letter-spacing: .1px; }
  #titulo-mapa .subtitulo { font-size: 12px; color: #9fb2c8; margin-top: 3px; }
  #titulo-mapa .pista { font-size: 11px; color: #7f95ad; margin-top: 7px; }
  #titulo-mapa .pista b { color: #cfe0f2; font-weight: 600; }

  #panel-hora {
    left: calc(50% + 162px); bottom: 16px; transform: translateX(-50%);
    width: min(700px, calc(100vw - 400px));
    pointer-events: auto;
    background: rgba(7,11,18,.88);
    border: 1px solid rgba(255,255,255,.15);
    border-radius: 16px; padding: 11px 18px 10px;
    box-shadow: 0 12px 36px rgba(0,0,0,.45);
    backdrop-filter: blur(8px);
  }
  #panel-hora .fila-hora { display: flex; align-items: center; gap: 13px; }
  #panel-hora .etiqueta {
    font-size: 10px; text-transform: uppercase; letter-spacing: .13em;
    color: #7f95ad; white-space: nowrap;
  }
  #panel-hora .hora-valor {
    font-size: 28px; font-weight: 700; line-height: 1;
    font-variant-numeric: tabular-nums; color: #ffffff;
  }
  #panel-hora .hora-viajes { font-size: 12px; color: #9fb2c8; margin-left: 2px; }
  #panel-hora .btn-play {
    margin-left: auto; width: 38px; height: 38px; border-radius: 50%;
    border: 1px solid rgba(0,229,255,.45); background: rgba(0,229,255,.12);
    color: #00e5ff; font-size: 14px; cursor: pointer;
    display: flex; align-items: center; justify-content: center;
    transition: background .2s ease, transform .2s ease;
  }
  #panel-hora .btn-play:hover { background: rgba(0,229,255,.22); transform: scale(1.04); }
  #slider-hora {
    width: 100%; margin: 9px 0 1px; accent-color: #00e5ff; cursor: pointer;
  }
  #panel-hora .ticks {
    display: flex; justify-content: space-between;
    font-size: 10px; color: #6f849b; margin-top: -1px;
  }
  #panel-hora .leyenda {
    display: flex; align-items: center; gap: 16px;
    margin-top: 8px; padding-top: 8px;
    border-top: 1px solid rgba(255,255,255,.08);
    font-size: 12px; color: #dbe6f3; white-space: nowrap;
  }
  #panel-hora .item { display: inline-flex; align-items: center; gap: 7px; }
  #panel-hora .punto {
    width: 10px; height: 10px; border-radius: 50%; display: inline-block;
    box-shadow: 0 0 0 1px rgba(255,255,255,.25);
  }
  #panel-hora .origen { background: #00e5ff; }
  #panel-hora .destino { background: #ff4fa3; }
  #panel-hora .linea {
    width: 26px; height: 4px; border-radius: 999px; display: inline-block;
    background: linear-gradient(90deg, #00e5ff, #ff4fa3);
  }
  #panel-hora .nota { margin-left: auto; color: #7f95ad; font-size: 10.5px; }
</style>
"""


def construir_overlay(meta: dict) -> str:
    viajes_js = json.dumps(meta["viajes_por_hora"], ensure_ascii=False)
    min_flujo = meta["min_viajes_por_flujo_hora"]
    return f"""
<div id="cargando" class="overlay-html">
  <div class="spinner"></div>
  <div style="font-size:14px;color:#9fb2c8">Cargando mapa de viajes…</div>
</div>

<div id="titulo-mapa" class="overlay-html">
  <div class="titulo">Viajes en bicicleta · Guadalajara</div>
  <div class="subtitulo">Septiembre 2026 · 489,298 viajes · 468 estaciones</div>
  <div class="pista">Mueve la línea de tiempo o presiona <b>play</b> para recorrer el día</div>
</div>

<div id="panel-hora" class="overlay-html">
  <div class="fila-hora">
    <span class="etiqueta">Hora del día</span>
    <span id="hora-valor" class="hora-valor">18:00</span>
    <span id="hora-viajes" class="hora-viajes"></span>
    <button id="btn-play" class="btn-play" title="Reproducir el día">▶</button>
  </div>
  <input id="slider-hora" type="range" min="0" max="23" step="1" value="18">
  <div class="ticks"><span>00</span><span>06</span><span>12</span><span>18</span><span>23</span></div>
  <div class="leyenda">
    <span class="item"><span class="punto origen"></span>Origen</span>
    <span class="item"><span class="punto destino"></span>Destino</span>
    <span class="item"><span class="linea"></span>Arco origen → destino</span>
    <span class="nota">Flujos con ≥ {min_flujo} viajes/hora</span>
  </div>
</div>

<script>
  (function () {{
    var viajesPorHora = {viajes_js};
    var slider = document.getElementById("slider-hora");
    var horaValor = document.getElementById("hora-valor");
    var horaViajes = document.getElementById("hora-viajes");
    var btn = document.getElementById("btn-play");
    var timer = null;

    function fmt(n) {{
      return Number(n || 0).toLocaleString("es-MX");
    }}

    function setHour(h, dispatch) {{
      h = Math.max(0, Math.min(23, Number(h)));
      slider.value = h;
      horaValor.textContent = String(h).padStart(2, "0") + ":00";
      horaViajes.textContent = fmt(viajesPorHora[h]) + " viajes";
      if (dispatch && window.__store && window.__kepler) {{
        try {{
          window.__store.dispatch(window.__kepler.setFilter(0, "value", [h, h]));
        }} catch (e) {{ console.warn(e); }}
      }}
    }}

    slider.addEventListener("input", function (e) {{
      setHour(e.target.value, true);
    }});

    btn.addEventListener("click", function () {{
      if (timer) {{
        clearInterval(timer);
        timer = null;
        btn.textContent = "▶";
        return;
      }}
      btn.textContent = "❚❚";
      timer = setInterval(function () {{
        var h = (Number(slider.value) + 1) % 24;
        setHour(h, true);
      }}, 1100);
    }});

    window.addEventListener("load", function () {{
      setTimeout(function () {{ setHour(slider.value, false); }}, 1600);
      setTimeout(function () {{
        var el = document.getElementById("cargando");
        if (!el) return;
        el.style.opacity = "0";
        setTimeout(function () {{ el.remove(); }}, 900);
      }}, 6500);
    }});
  }})();
</script>
"""


def main() -> None:
    global DATA, OUT_HTML
    por_frame = "--frames" in sys.argv
    if por_frame:
        DATA = DATA / "frames"
        OUT_HTML = BASE / "video_frames" / "mapa_frames.html"
    arcos, origenes, destinos, meta = cargar_datos()
    print(
        f"Datos: {len(arcos):,} arcos, {len(origenes):,} orígenes, "
        f"{len(destinos):,} destinos"
    )

    mapa = KeplerGl(height=900)
    mapa.add_data(data=arcos, name="arcos")
    mapa.add_data(data=origenes, name="origenes")
    mapa.add_data(data=destinos, name="destinos")
    config = construir_config(arcos, origenes, destinos)
    if por_frame:
        filtro = config["config"]["visState"]["filters"][0]
        filtro["domain"] = [0, 989]
        filtro["value"] = [0, 0]
    mapa.config = config

    mapa.save_to_html(file_name=str(OUT_HTML), read_only=False)

    html = OUT_HTML.read_text(encoding="utf-8")

    # El HTML generado hace fitBounds automático y sobrescribe el zoom.
    html = html.replace("centerMap: true", "centerMap: false")

    # Exponer el store para poder cambiar la hora desde Playwright (video).
    html = html.replace(
        "      /** END STORE **/",
        "      window.__store = store; window.__kepler = KeplerGl;\n"
        "      /** END STORE **/",
    )

    # Abrir el panel de filtros por defecto.
    html = html.replace(
        "uiState: {\n              readOnly: false,\n              currentModal: null\n            }",
        "uiState: {\n              readOnly: false,\n              currentModal: null,\n              activeSidePanel: \"layer\"\n            }",
    )

    # Título de la pestaña.
    html = html.replace(
        "<title>kepler.gl embedded map</title>",
        "<title>Viajes en bicicleta · Guadalajara · Septiembre 2026</title>",
    )

    # Inyectar estilos y overlay antes de cerrar el body.
    html = html.replace("</head>", CSS_OVERLAY + "</head>")
    html = html.replace("</body>", construir_overlay(meta) + "\n</body>")

    OUT_HTML.write_text(html, encoding="utf-8")

    print(f"HTML guardado en {OUT_HTML}")
    print(
        f"Cobertura de arcos: {meta['cobertura_arcos_pct']}% de los viajes "
        f"(>= {meta['min_viajes_por_flujo_hora']} viajes/hora)"
    )


if __name__ == "__main__":
    main()
