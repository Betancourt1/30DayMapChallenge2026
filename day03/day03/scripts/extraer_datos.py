#!/usr/bin/env python3
"""Extrae los datos estructurados de las fichas HTML de Inmuebles24.

Lee el objeto JavaScript `avisoInfo` embebido en cada ficha, lo parsea con
json5 y genera un dataset tabular (CSV) y otro JSONL con los campos más
relevantes: precios, ubicación, coordenadas, características, anunciante,
fechas, vistas y fotos.

Uso:
    python scripts/extraer_datos.py
    python scripts/extraer_datos.py --workers 8
    python scripts/extraer_datos.py --limite 100
"""

from __future__ import annotations

import argparse
import base64
import csv
import html as html_mod
import json
import os
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

try:
    import json5
except ImportError:  # pragma: no cover
    sys.exit("Falta la dependencia 'json5'. Instálala con: pip install json5")


BASE = Path(__file__).resolve().parent.parent
HTML_DIR = BASE / "html_renderizado" / "html"
MANIFIESTO = BASE / "html_renderizado" / "manifiesto.jsonl"
SALIDA_CSV = BASE / "datos_fichas.csv"
SALIDA_JSONL = BASE / "datos_fichas.jsonl"
RESUMEN = BASE / "resumen_extraccion.json"

CAMPOS = [
    # Identificación
    "id_aviso",
    "codigo_aviso",
    "url",
    "archivo",
    "estado_descarga",
    "http",
    "titulo_pagina",
    "titulo_anuncio",
    "tipo_anuncio",
    "estado_anuncio",
    "tipo_propiedad",
    "tipo_propiedad_original",
    "tipo_propiedad_id",
    "es_desarrollo",
    "num_unidades",
    "premium",
    "reservado",
    "duplicado",
    # Operación y precios
    "operacion",
    "precio",
    "moneda",
    "precio_texto",
    "precio_renta",
    "moneda_renta",
    "precio_venta",
    "moneda_venta",
    "precio_desde",
    "precio_hasta",
    "precio_m2_renta",
    "precio_m2_venta",
    "mantenimiento_mxn",
    "mantenimiento_incluido",
    # Ubicación
    "direccion",
    "colonia",
    "zona",
    "ciudad",
    "estado",
    "pais",
    "latitud",
    "longitud",
    "url_mapa",
    "map_zoom",
    "visibilidad_direccion",
    # Características
    "recamaras",
    "banos",
    "medios_banos",
    "estacionamientos",
    "m2_construccion",
    "m2_lote",
    "antiguedad_anios",
    "amueblado",
    "caracteristicas",
    "servicios_amenidades",
    # Anunciante
    "anunciante",
    "anunciante_id",
    "anunciante_tipo",
    "anunciante_tipo_id",
    "telefono",
    "telefono_parcial",
    "whatsapp",
    # Publicación
    "fecha_publicacion",
    "antiguedad_texto",
    "dias_publicado",
    "vistas",
    "num_fotos",
    "foto_principal",
    # Contenido
    "descripcion",
    # Diagnóstico
    "alertas",
    "error",
]

TIPOS_PROPIEDAD = {
    "apartamento": "Departamento",
    "departamento": "Departamento",
    "casa": "Casa",
    "terreno": "Terreno",
    "local comercial": "Local comercial",
    "oficina": "Oficina",
    "bodega": "Bodega",
    "edificio": "Edificio",
    "vertical": "Desarrollo vertical",
    "horizontal": "Desarrollo horizontal",
}

TIPOS_ANUNCIANTE = {
    1: "Particular",
    2: "Inmobiliaria",
    3: "Desarrollador",
    4: "Otro",
}

FEATURES_POR_ID = {
    "CFT100": "m2_lote",
    "CFT101": "m2_construccion",
    "CFT2": "recamaras",
    "CFT3": "banos",
    "CFT4": "medios_banos",
    "CFT5": "antiguedad_anios",
    "CFT7": "estacionamientos",
}


def extraer_objeto_js(texto: str, marcador: str) -> str | None:
    """Extrae el objeto `{...}` que sigue al marcador, respetando comillas."""
    pos = texto.find(marcador)
    if pos < 0:
        return None
    inicio = texto.find("{", pos)
    if inicio < 0:
        return None
    profundidad = 0
    comilla = None
    escape = False
    for i in range(inicio, len(texto)):
        c = texto[i]
        if comilla:
            if escape:
                escape = False
            elif c == "\\":
                escape = True
            elif c == comilla:
                comilla = None
            continue
        if c in ("'", '"', "`"):
            comilla = c
        elif c == "{":
            profundidad += 1
        elif c == "}":
            profundidad -= 1
            if profundidad == 0:
                return texto[inicio:i + 1]
    return None


def variable_js(texto: str, nombre: str) -> str | None:
    """Devuelve el valor en crudo de una variable JS const/let/var."""
    m = re.search(
        rf"(?:const|let|var)\s+{re.escape(nombre)}\s*=\s*(['\"`])(.*?)\1",
        texto,
        re.S,
    )
    if m:
        return m.group(2)
    m = re.search(rf"(?:const|let|var)\s+{re.escape(nombre)}\s*=\s*([^;\n]+)", texto)
    if not m:
        return None
    return m.group(1).strip()


def numero(valor) -> int | float | None:
    """Convierte un valor a número manejando separadores y texto monetario."""
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        f = float(valor)
        return int(f) if f.is_integer() else f
    s = str(valor).strip().replace("\u00a0", " ")
    if not s or s.lower() in {"false", "true", "null", "none", "undefined", "n/a", "na", "-"}:
        return None
    m = re.search(r"-?\d[\d.,]*", s)
    if not m:
        return None
    n = m.group()
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})+", n):
        n = n.replace(".", "")
    elif re.fullmatch(r"-?\d{1,3}(,\d{3})+", n):
        n = n.replace(",", "")
    else:
        n = n.replace(",", "")
    try:
        f = float(n)
    except ValueError:
        return None
    return int(f) if f.is_integer() else f


def texto_plano(valor) -> str:
    """Convierte HTML/entidades en texto plano de una sola línea."""
    if valor is None:
        return ""
    s = str(valor)
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"</(?:p|div|li|h[1-6])\s*>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html_mod.unescape(s)
    s = re.sub(r"[\u200b-\u200f\ufeff\ufe0f]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def b64_texto(valor) -> str | None:
    if not valor:
        return None
    try:
        return base64.b64decode(str(valor)).decode("utf-8")
    except Exception:
        return None


def b64_numero(valor) -> float | int | None:
    texto = b64_texto(valor)
    return numero(texto) if texto is not None else None


def normalizar_tipo_propiedad(nombre: str | None) -> str | None:
    if not nombre:
        return None
    return TIPOS_PROPIEDAD.get(nombre.strip().lower(), nombre.strip())


def extraer_ubicacion(datos: dict) -> dict:
    loc = datos.get("location") or {}
    niveles: dict[str, str] = {}
    actual = loc
    while isinstance(actual, dict):
        etiqueta = (actual.get("label") or "").upper()
        if etiqueta and actual.get("name"):
            niveles[etiqueta] = actual.get("name")
        actual = actual.get("parent")
    return {
        "colonia": loc.get("name") if isinstance(loc, dict) else None,
        "zona": niveles.get("ZONA"),
        "ciudad": niveles.get("CIUDAD"),
        "estado": niveles.get("PROVINCIA"),
        "pais": niveles.get("PAIS"),
    }


def extraer_precios(datos: dict) -> dict:
    salida = {
        "operacion": "",
        "precio": None,
        "moneda": None,
        "precio_renta": None,
        "moneda_renta": None,
        "precio_venta": None,
        "moneda_venta": None,
    }
    operaciones: list[str] = []
    for op in datos.get("pricesData") or []:
        if not isinstance(op, dict):
            continue
        tipo = ((op.get("operationType") or {}).get("name") or "").strip().lower()
        if tipo:
            operaciones.append(tipo)
        for p in op.get("prices") or []:
            if not isinstance(p, dict):
                continue
            monto = numero(p.get("amount"))
            if monto is None:
                continue
            moneda = p.get("isoCode") or p.get("currency")
            if salida["precio"] is None:
                salida["precio"] = monto
                salida["moneda"] = moneda
            if ("renta" in tipo or "alquiler" in tipo) and salida["precio_renta"] is None:
                salida["precio_renta"] = monto
                salida["moneda_renta"] = moneda
            if "venta" in tipo and salida["precio_venta"] is None:
                salida["precio_venta"] = monto
                salida["moneda_venta"] = moneda

    if salida["precio"] is None and datos.get("price"):
        salida["precio"] = numero(datos.get("price"))
        crudo = str(datos.get("price")).upper()
        if "USD" in crudo or "US$" in crudo:
            salida["moneda"] = "USD"
        elif "MN" in crudo or "MXN" in crudo:
            salida["moneda"] = "MXN"

    salida["operacion"] = ",".join(dict.fromkeys(operaciones))
    return salida


def extraer_precios_desarrollo(desarrollo: dict) -> dict:
    """Obtiene el rango de precios de un desarrollo inmobiliario."""
    montos: list[tuple[int | float, str | None]] = []

    def agregar(obj):
        if isinstance(obj, dict) and "amount" in obj:
            monto = numero(obj.get("amount"))
            if monto is not None:
                montos.append((monto, obj.get("isoCode") or obj.get("currency")))
        elif isinstance(obj, dict):
            for valor in obj.values():
                agregar(valor)
        elif isinstance(obj, list):
            for valor in obj:
                agregar(valor)

    for clave in ("minorPrices", "majorPrices", "prices"):
        agregar(desarrollo.get(clave))
    for grupo in (desarrollo.get("unitGroupsData") or {}).values():
        if isinstance(grupo, dict):
            for unidad in grupo.values():
                if isinstance(unidad, dict):
                    agregar(unidad.get("prices"))

    if not montos:
        return {}

    valores = [m for m, _ in montos]
    moneda = montos[0][1]
    operacion = ""
    for op in desarrollo.get("pricesByOperationType") or []:
        if isinstance(op, dict) and op.get("operationTypeName"):
            operacion = str(op["operationTypeName"]).strip().lower()
            break
    if not operacion:
        for grupo in (desarrollo.get("unitGroupsData") or {}).values():
            if isinstance(grupo, dict):
                for unidad in grupo.values():
                    if isinstance(unidad, dict) and unidad.get("operationTypeId"):
                        operacion = "renta" if str(unidad["operationTypeId"]) == "2" else "venta"
                        break
                if operacion:
                    break

    return {
        "precio": min(valores),
        "precio_desde": min(valores),
        "precio_hasta": max(valores),
        "moneda": moneda,
        "operacion": operacion,
    }


def extraer_caracteristicas(datos: dict) -> tuple[str, str]:
    grupos = datos.get("generalFeatures") or {}
    generales: list[str] = []
    servicios: list[str] = []
    amenidades: list[str] = []
    for categoria, items in grupos.items():
        if not isinstance(items, dict):
            continue
        destino = (
            servicios
            if "servicio" in str(categoria).lower()
            else amenidades
            if "amenidad" in str(categoria).lower()
            else generales
        )
        for f in items.values():
            if isinstance(f, dict):
                etiqueta = (f.get("label") or "").strip()
                valor = f.get("value")
                if valor not in (None, ""):
                    etiqueta = f"{etiqueta}: {valor}"
            else:
                etiqueta = str(f).strip()
            if etiqueta:
                destino.append(etiqueta)

    def unicos(lista: list[str]) -> str:
        return " | ".join(dict.fromkeys(lista))

    return unicos(generales), unicos(servicios + amenidades)


def extraer_main_features(datos: dict) -> dict:
    features = datos.get("mainFeatures") or {}
    valores: dict[str, int | float] = {}
    for clave, f in features.items():
        if isinstance(f, dict):
            etiqueta = (f.get("label") or "").strip().lower()
            valor = numero(f.get("value"))
        else:
            etiqueta = ""
            valor = numero(f)
        if valor is None:
            continue
        destino = FEATURES_POR_ID.get(str(clave).upper())
        if destino is None:
            if "medio" in etiqueta and "ba" in etiqueta:
                destino = "medios_banos"
            elif "ba" in etiqueta and ("ño" in etiqueta or "no" in etiqueta):
                destino = "banos"
            elif "rec" in etiqueta:
                destino = "recamaras"
            elif "estac" in etiqueta:
                destino = "estacionamientos"
            elif "antig" in etiqueta:
                destino = "antiguedad_anios"
            elif "lote" in etiqueta:
                destino = "m2_lote"
            elif "constr" in etiqueta:
                destino = "m2_construccion"
        if destino:
            valores[destino] = valor
    return valores


def extraer_mantenimiento(datos: dict, texto: str, descripcion: str) -> tuple[int | float | None, bool]:
    valor = numero(datos.get("expenses"))
    if valor is not None and valor > 0:
        return valor, False

    m = re.search(
        r'<span[^>]*class="[^"]*price-expenses[^"]*"[^>]*>(.*?)</span>',
        texto,
        re.S | re.I,
    )
    if m:
        valor = numero(m.group(1))
        if valor is not None and valor > 0:
            return valor, False

    busqueda = f"{descripcion} {datos.get('postingTitle') or ''}"
    incluido = bool(
        re.search(
            r"mantenimiento\s+(?:est[aá]\s+)?incluid[oa]"
            r"|cuota\s+de\s+mantenimiento\s+incluid[oa]"
            r"|(?:incluye|incluido|incluida|incluidos|incluidas)\s+(?:el\s+|la\s+)?mantenimiento"
            r"|renta\s+(?:ya\s+)?incluye\s+mantenimiento"
            r"|ya\s+con\s+mantenimiento"
            r"|mantenimiento\s+(?:sin\s+costo|gratis|gratuito)"
            r"|sin\s+costo\s+de\s+mantenimiento",
            busqueda,
            re.I,
        )
    )
    no_incluido = bool(
        re.search(
            r"mantenimiento\s+no\s+incluid[oa]"
            r"|no\s+incluye\s+mantenimiento"
            r"|sin\s+mantenimiento\s+incluido"
            r"|mantenimiento\s+(?:aparte|por\s+separado|adicional)"
            r"|(?:m[aá]s|\+)\s*mantenimiento",
            busqueda,
            re.I,
        )
    )
    if incluido and not no_incluido:
        return 0, True

    # Solo se acepta una cifra si viene pegada a una moneda o a "MN".
    for patron in (
        r"mantenimiento(?:\s+mensual)?\s*[:\-]?\s*(?:MN|\$|MXN)\s*([\d][\d.,]*)",
        r"mantenimiento\s+de\s+(?:MN|\$|MXN)\s*([\d][\d.,]*)",
        r"(?:MN|\$|MXN)\s*([\d][\d.,]*)\s*(?:de\s+)?(?:cuota\s+de\s+)?mantenimiento",
    ):
        m = re.search(patron, busqueda, re.I)
        if m:
            valor = numero(m.group(1))
            if valor is not None and valor > 0:
                return valor, False

    if no_incluido:
        return None, False
    return None, None


def detectar_amueblado(datos: dict, descripcion: str) -> bool | None:
    for items in (datos.get("generalFeatures") or {}).values():
        if not isinstance(items, dict):
            continue
        for f in items.values():
            if isinstance(f, dict) and "amuebl" in (f.get("label") or "").lower():
                return True

    titulo = datos.get("postingTitle") or ""
    busqueda = f"{titulo} {descripcion}".lower()
    if re.search(r"sin\s+amueblar|no\s+amueblad|no\s+se\s+renta\s+amueblad|no\s+incluye\s+muebles", busqueda):
        return False
    if re.search(r"amueblad[oa]s?|amueblar", busqueda):
        return True
    return None


def parsear_antiguedad(antiguedad: str | None) -> int | None:
    if not antiguedad:
        return None
    t = antiguedad.lower()
    if "hoy" in t:
        return 0
    if "ayer" in t:
        return 1
    m = re.search(r"hace\s+(\d+)\s+d[ií]a", t)
    if m:
        return int(m.group(1))
    m = re.search(r"hace\s+(\d+)\s+mes", t)
    if m:
        return int(m.group(1)) * 30
    if "más de 1 año" in t or "mas de 1 año" in t:
        return 365
    m = re.search(r"hace\s+(\d+)\s+año", t)
    if m:
        return int(m.group(1)) * 365
    return None


def calcular_alertas(fila: dict) -> str:
    """Marca valores atípicos o inconsistentes sin modificar los datos."""
    alertas: list[str] = []

    precio = fila.get("precio")
    if precio == 0:
        alertas.append("precio_cero")
    elif isinstance(precio, (int, float)) and precio < 1000:
        alertas.append("precio_muy_bajo")

    if fila.get("operacion") == "renta" and (fila.get("precio_renta") or 0) > 1_000_000:
        alertas.append("posible_venta_como_renta")
    if fila.get("operacion") == "venta" and 0 < (fila.get("precio_venta") or 0) < 100_000:
        alertas.append("posible_renta_como_venta")

    lat, lng = fila.get("latitud"), fila.get("longitud")
    if isinstance(lat, (int, float)) and isinstance(lng, (int, float)):
        if not (18.5 <= lat <= 23.5 and -106.5 <= lng <= -101.0):
            alertas.append("coordenada_fuera_jalisco")

    m2 = fila.get("m2_construccion")
    if isinstance(m2, (int, float)) and (m2 < 10 or m2 > 1000):
        alertas.append("m2_construccion_atipico")
    if (fila.get("estacionamientos") or 0) > 20:
        alertas.append("estacionamientos_atipico")
    if (fila.get("antiguedad_anios") or 0) > 100:
        alertas.append("antiguedad_atipica")
    if fila.get("estado_descarga") == "no_encontrada":
        alertas.append("ficha_410")

    return ";".join(alertas)


def parsear_ficha(tarea: tuple[str, dict, str]) -> dict:
    """Parsea una ficha. Se ejecuta en procesos hijos."""
    archivo_str, registro, base_str = tarea
    archivo = Path(archivo_str)
    base = Path(base_str)

    fila = {campo: None for campo in CAMPOS}
    fila.update(
        {
            "url": registro.get("url"),
            "archivo": registro.get("archivo"),
            "estado_descarga": registro.get("estado"),
            "http": registro.get("http"),
            "titulo_pagina": registro.get("titulo"),
            "error": "",
        }
    )

    try:
        texto = archivo.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:
        fila["error"] = f"lectura: {type(exc).__name__}: {exc}"
        return fila

    bloque = extraer_objeto_js(texto, "const avisoInfo = ")
    if not bloque:
        fila["error"] = "sin avisoInfo"
        return fila

    for nombre in ("mapLatOf", "mapLngOf", "urlMapOf"):
        valor = variable_js(texto, nombre)
        if valor is not None:
            bloque = re.sub(rf"\b{nombre}\b", json5.dumps(valor), bloque)
    bloque = re.sub(r"\bundefined\b", "null", bloque)
    bloque = re.sub(r"\bNaN\b", "null", bloque)
    bloque = re.sub(r"\bInfinity\b", "null", bloque)

    try:
        datos = json5.loads(bloque)
    except Exception as exc:
        fila["error"] = f"json5: {type(exc).__name__}: {exc}"
        return fila

    fila["id_aviso"] = datos.get("idAviso")
    fila["codigo_aviso"] = datos.get("postingCode")
    fila["titulo_anuncio"] = datos.get("postingTitle") or datos.get("generatedTitle")
    fila["tipo_anuncio"] = datos.get("postingType")
    fila["estado_anuncio"] = datos.get("status")
    fila["premium"] = bool(datos.get("premier"))
    fila["reservado"] = str(datos.get("reserved", "")).lower() == "true"
    fila["duplicado"] = bool(datos.get("duplicated"))

    tipo = datos.get("realEstateType") or {}
    if isinstance(tipo, dict):
        fila["tipo_propiedad_original"] = tipo.get("name")
        fila["tipo_propiedad"] = normalizar_tipo_propiedad(tipo.get("name"))
        fila["tipo_propiedad_id"] = tipo.get("realEstateTypeId")

    desarrollo = datos.get("developmentData") or {}
    fila["es_desarrollo"] = bool(desarrollo) or datos.get("postingType") in {"DEVELOPMENT", "UNIT"}
    if isinstance(desarrollo, dict):
        fila["num_unidades"] = numero(desarrollo.get("numberOfUnits"))

    fila.update(extraer_precios(datos))
    fila["precio_texto"] = datos.get("price")
    if fila["precio"] is None and isinstance(desarrollo, dict):
        precios_desarrollo = extraer_precios_desarrollo(desarrollo)
        for clave, valor in precios_desarrollo.items():
            if valor not in (None, ""):
                fila[clave] = valor
        if precios_desarrollo.get("operacion") == "renta":
            fila["precio_renta"] = precios_desarrollo.get("precio")
            fila["moneda_renta"] = precios_desarrollo.get("moneda")
        elif precios_desarrollo.get("operacion") == "venta":
            fila["precio_venta"] = precios_desarrollo.get("precio")
            fila["moneda_venta"] = precios_desarrollo.get("moneda")

    fila.update(extraer_ubicacion(datos))

    direccion = datos.get("address") or {}
    if isinstance(direccion, dict):
        fila["direccion"] = direccion.get("name")
        fila["visibilidad_direccion"] = direccion.get("visibility") or datos.get("visibility")
    else:
        fila["visibilidad_direccion"] = datos.get("visibility")

    fila["latitud"] = b64_numero(datos.get("mapLat"))
    fila["longitud"] = b64_numero(datos.get("mapLng"))
    if isinstance(fila["latitud"], float):
        fila["latitud"] = round(fila["latitud"], 7)
    if isinstance(fila["longitud"], float):
        fila["longitud"] = round(fila["longitud"], 7)
    fila["url_mapa"] = b64_texto(datos.get("urlMap"))
    fila["map_zoom"] = numero(datos.get("mapZoom"))

    fila.update(extraer_main_features(datos))
    fila["caracteristicas"], fila["servicios_amenidades"] = extraer_caracteristicas(datos)

    descripcion = texto_plano(datos.get("description"))
    fila["descripcion"] = descripcion
    fila["amueblado"] = detectar_amueblado(datos, descripcion)
    fila["mantenimiento_mxn"], fila["mantenimiento_incluido"] = extraer_mantenimiento(
        datos, texto, descripcion
    )

    if fila["precio_renta"] and fila["m2_construccion"]:
        fila["precio_m2_renta"] = round(fila["precio_renta"] / fila["m2_construccion"], 2)
    if fila["precio_venta"] and fila["m2_construccion"]:
        fila["precio_m2_venta"] = round(fila["precio_venta"] / fila["m2_construccion"], 2)

    pub = datos.get("publisher") or {}
    if isinstance(pub, dict):
        fila["anunciante"] = pub.get("name")
        fila["anunciante_id"] = pub.get("id") or pub.get("publisherId")
        tipo_id = numero(pub.get("publisherTypeId"))
        fila["anunciante_tipo_id"] = tipo_id
        fila["anunciante_tipo"] = TIPOS_ANUNCIANTE.get(tipo_id) if tipo_id is not None else None

    fila["telefono"] = datos.get("whatsApp")
    fila["whatsapp"] = datos.get("whatsApp")
    fila["telefono_parcial"] = datos.get("partialPhone") or (
        pub.get("partialPhone") if isinstance(pub, dict) else None
    )

    fila["vistas"] = numero(variable_js(texto, "usersViews"))
    fila["fecha_publicacion"] = datos.get("publicationDateFormatted")
    antiguedad = variable_js(texto, "antiquity")
    fila["antiguedad_texto"] = antiguedad
    fila["dias_publicado"] = parsear_antiguedad(antiguedad)

    fotos = [f for f in (datos.get("pictures") or []) if isinstance(f, dict)]
    fila["num_fotos"] = len(fotos)
    for foto in fotos:
        url = next(
            (
                foto.get(clave)
                for clave in ("url1200x1200", "resizeUrl1200x1200", "url730x532", "url", "url360x270")
                if foto.get(clave)
            ),
            None,
        )
        if url:
            fila["foto_principal"] = url
            break

    fila["alertas"] = calcular_alertas(fila)
    return fila


def cargar_manifiesto(ruta: Path) -> list[dict]:
    registros = []
    with ruta.open(encoding="utf-8") as fh:
        for linea in fh:
            linea = linea.strip()
            if linea:
                registros.append(json.loads(linea))
    return registros


def escribir_csv(filas: list[dict], ruta: Path) -> None:
    with ruta.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=CAMPOS, extrasaction="ignore")
        writer.writeheader()
        for fila in filas:
            writer.writerow({k: ("" if v is None else v) for k, v in fila.items()})


def escribir_jsonl(filas: list[dict], ruta: Path) -> None:
    with ruta.open("w", encoding="utf-8") as fh:
        for fila in filas:
            fh.write(json.dumps(fila, ensure_ascii=False) + "\n")


def calcular_resumen(filas: list[dict], segundos: float) -> dict:
    def presente(valor) -> bool:
        if valor is None or valor == "":
            return False
        if isinstance(valor, bool) and not valor:
            return False
        return True

    cobertura = {
        campo: sum(1 for f in filas if presente(f.get(campo)))
        for campo in CAMPOS
        if campo not in {"error", "archivo", "url", "alertas"}
    }
    errores = [f for f in filas if f.get("error")]
    conteo_alertas: dict[str, int] = {}
    for f in filas:
        for alerta in (f.get("alertas") or "").split(";"):
            if alerta:
                conteo_alertas[alerta] = conteo_alertas.get(alerta, 0) + 1
    return {
        "total_fichas": len(filas),
        "por_estado_descarga": {
            estado: sum(1 for f in filas if f.get("estado_descarga") == estado)
            for estado in sorted({f.get("estado_descarga") for f in filas})
        },
        "con_error": len(errores),
        "errores": [
            {
                "archivo": f.get("archivo"),
                "id_aviso": f.get("id_aviso"),
                "error": f.get("error"),
            }
            for f in errores
        ],
        "cobertura": cobertura,
        "alertas": dict(sorted(conteo_alertas.items(), key=lambda x: -x[1])),
        "segundos": round(segundos, 2),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifiesto", type=Path, default=MANIFIESTO)
    parser.add_argument("--salida-csv", type=Path, default=SALIDA_CSV)
    parser.add_argument("--salida-jsonl", type=Path, default=SALIDA_JSONL)
    parser.add_argument("--resumen", type=Path, default=RESUMEN)
    parser.add_argument(
        "--workers",
        type=int,
        default=os.cpu_count() or 1,
        help="Procesos en paralelo (por defecto: todos los núcleos)",
    )
    parser.add_argument(
        "--limite",
        type=int,
        default=0,
        help="Procesar solo las primeras N fichas (0 = todas)",
    )
    args = parser.parse_args()

    if not args.manifiesto.exists():
        print(f"No existe el manifiesto: {args.manifiesto}", file=sys.stderr)
        return 1

    registros = cargar_manifiesto(args.manifiesto)
    if args.limite > 0:
        registros = registros[: args.limite]

    tareas = []
    for registro in registros:
        archivo = Path(registro["archivo"])
        if not archivo.is_absolute():
            archivo = BASE / archivo
        tareas.append((str(archivo), registro, str(BASE)))

    total = len(tareas)
    workers = max(1, args.workers)
    print(f"Fichas a procesar: {total}")
    print(f"Workers: {workers}")
    print(f"Manifiesto: {args.manifiesto}")

    inicio = time.time()
    filas: list[dict] = []
    with ProcessPoolExecutor(max_workers=workers) as executor:
        for i, fila in enumerate(executor.map(parsear_ficha, tareas, chunksize=8), 1):
            filas.append(fila)
            if i % 250 == 0 or i == total:
                transcurrido = time.time() - inicio
                velocidad = i / transcurrido if transcurrido else 0
                print(f"  {i}/{total} fichas ({velocidad:.1f}/s)", flush=True)

    segundos = time.time() - inicio
    escribir_csv(filas, args.salida_csv)
    escribir_jsonl(filas, args.salida_jsonl)
    resumen = calcular_resumen(filas, segundos)
    args.resumen.write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\nListo en {segundos:.1f}s")
    print(f"CSV:    {args.salida_csv}")
    print(f"JSONL:  {args.salida_jsonl}")
    print(f"Resumen: {args.resumen}")
    print(f"Errores: {resumen['con_error']}")
    if resumen["con_error"]:
        for e in resumen["errores"][:10]:
            print(f"  - {e['archivo']}: {e['error']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
