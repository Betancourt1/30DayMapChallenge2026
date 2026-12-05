#!/usr/bin/env python3
"""Descarga el HTML de las fichas almacenadas en data/*.txt.

Estrategia hibrida:
  1. Fase HTTP (rapida y concurrente; por defecto usa todos los nucleos de CPU)
     con cabeceras/ fingerprint de navegador.
     Inmuebles24 entrega el HTML de las fichas ya renderizado en servidor.
  2. Fase de navegador (Playwright) solo para las URLs que fallen, respondan
     un bloqueo/captcha o devuelvan muy poco contenido. Usa Chrome real si esta
     instalado, porque el Chromium de Playwright suele ser detectado.

Caracteristicas:
  * Descubre y deduplica URLs de todos los archivos de texto.
  * Reanuda automaticamente (manifiesto + archivos existentes).
  * Guarda HTML, manifiesto JSONL, resumen CSV y evidencia de bloqueos.
  * Reparte el trabajo con --shard 1/3 para usar varias terminales.
  * Limita la tasa y pausa globalmente si el servidor responde 429.

Instalacion:
    pip install -r requirements.txt
    playwright install chromium        # solo para el respaldo de navegador

Ejemplos:
    python scripts/descargar_html.py --dry-run
    python scripts/descargar_html.py --limit 10
    python scripts/descargar_html.py --workers 4
    python scripts/descargar_html.py --solo-http
    python scripts/descargar_html.py --shard 1/3
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import http.cookiejar
import json
import os
import random
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib import error as urlerror
from urllib import request as urlrequest
from urllib.parse import urlparse

try:
    from curl_cffi import requests as cffi_requests
except ImportError:  # curl_cffi es opcional; se usa urllib como respaldo
    cffi_requests = None


URL_RE = re.compile(r"https?://[^\s<>'\"\)\]]+")
HOST_PERMITIDO = "inmuebles24.com"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/156.0.0.0 Safari/537.36"
)
CABECERAS_URLLIB = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,"
              "image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Language": "es-MX,es;q=0.9,en-US;q=0.8,en;q=0.7",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Referer": "https://www.inmuebles24.com/",
    "Upgrade-Insecure-Requests": "1",
}
CABECERAS_CFFI = {
    "Accept-Language": "es-MX,es;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://www.inmuebles24.com/",
}
MARCAS_BLOQUEO = (
    "no soy un robot",
    "verifica que eres humano",
    "verify you are human",
    "unusual traffic",
    "access denied",
    "request unsuccessful",
    "datadome",
    "pardon our interruption",
    "just a moment",
    "checking your browser",
    "enable javascript and cookies",
    "attention required",
    "sorry, you have been blocked",
    "you are unable to access",
    "cf-error-details",
    "cloudflare ray id",
)
STATUS_BLOQUEO = {403, 429, 503, 520, 521, 522, 523, 524}
ESTADOS_TERMINALES = {"ok", "no_encontrada", "http_error"}

_hilo = threading.local()
_lock_salida = threading.RLock()


def log(mensaje: str) -> None:
    with _lock_salida:
        print(mensaje, flush=True)


# --------------------------------------------------------------------------- #
# Utilidades de archivos y URLs
# --------------------------------------------------------------------------- #
def ahora() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def limpiar_url(url: str) -> str:
    return url.rstrip(".,;:!?)]}\"'")


def descubrir_urls(
    data_dir: Path, patron: str, solo_fichas: bool, urls_file: Path | None
) -> list[str]:
    """Devuelve URLs unicas en orden estable (archivo y linea)."""
    vistos: dict[str, None] = {}
    archivos = [urls_file] if urls_file else sorted(data_dir.glob(patron))

    for archivo in archivos:
        if not archivo or not archivo.is_file():
            continue
        for linea in archivo.read_text(encoding="utf-8", errors="replace").splitlines():
            for cruda in URL_RE.findall(linea):
                url = limpiar_url(cruda)
                host = (urlparse(url).hostname or "").lower()
                if HOST_PERMITIDO not in host:
                    continue
                if solo_fichas and "/propiedades/" not in urlparse(url).path:
                    continue
                vistos.setdefault(url, None)
    return list(vistos)


def nombre_archivo(url: str) -> str:
    """Nombre estable y seguro para Windows a partir del slug de la URL."""
    ruta = urlparse(url).path.rstrip("/")
    slug = ruta.rsplit("/", 1)[-1]
    slug = re.sub(r"\.html?$", "", slug, flags=re.I)
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", slug).strip("-")
    if len(slug) > 130:
        slug = f"{slug[:100]}-{slug[-24:]}"
    if not slug:
        slug = hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]
    return f"{slug}.html"


def archivo_unico(carpeta: Path, nombre: str) -> Path:
    destino = carpeta / nombre
    if not destino.exists():
        return destino
    base, ext = destino.stem, destino.suffix
    for i in range(2, 1000):
        candidato = carpeta / f"{base}-{i}{ext}"
        if not candidato.exists():
            return candidato
    return carpeta / f"{base}-{hashlib.sha1(nombre.encode()).hexdigest()[:8]}{ext}"


def leer_manifiesto(ruta: Path) -> dict[str, dict]:
    registros: dict[str, dict] = {}
    if not ruta.exists():
        return registros
    for linea in ruta.read_text(encoding="utf-8", errors="replace").splitlines():
        linea = linea.strip()
        if not linea:
            continue
        try:
            registro = json.loads(linea)
        except json.JSONDecodeError:
            continue
        if registro.get("url"):
            registros[registro["url"]] = registro
    return registros


def escribir_csv(ruta: Path, registros: dict[str, dict]) -> None:
    campos = [
        "url", "archivo", "estado", "metodo", "http", "titulo",
        "bytes", "segundos", "final_url", "fecha", "error",
    ]
    with ruta.open("w", encoding="utf-8-sig", newline="") as fh:
        escritor = csv.DictWriter(fh, fieldnames=campos, extrasaction="ignore")
        escritor.writeheader()
        for registro in registros.values():
            escritor.writerow(registro)


class Manifiesto:
    """Escritura concurrente y segura del manifiesto JSONL."""

    def __init__(self, ruta: Path):
        self.ruta = ruta
        self.datos = leer_manifiesto(ruta)
        self.lock = threading.Lock()

    def registrar(self, registro: dict) -> None:
        with self.lock:
            with self.ruta.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(registro, ensure_ascii=False) + "\n")
                fh.flush()
            self.datos[registro["url"]] = registro


class Guardador:
    def __init__(self, out_dir: Path):
        self.html_dir = out_dir / "html"
        self.bloqueos_dir = out_dir / "bloqueos"
        self.html_dir.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()

    def guardar(self, url: str, contenido: bytes) -> Path:
        with self.lock:
            destino = self.html_dir / nombre_archivo(url)
            temporal = destino.with_suffix(destino.suffix + ".tmp")
            temporal.write_bytes(contenido)
            temporal.replace(destino)
            return destino

    def guardar_bloqueo(self, url: str, contenido: bytes) -> Path:
        with self.lock:
            self.bloqueos_dir.mkdir(parents=True, exist_ok=True)
            destino = archivo_unico(self.bloqueos_dir, nombre_archivo(url))
            destino.write_bytes(contenido)
            return destino


# --------------------------------------------------------------------------- #
# Analisis de HTML
# --------------------------------------------------------------------------- #
def decodificar(contenido: bytes, content_type: str = "") -> str:
    charset = ""
    coincidencia = re.search(r"charset=[\"']?([\w-]+)", content_type or "", re.I)
    if coincidencia:
        charset = coincidencia.group(1)
    if not charset:
        coincidencia = re.search(
            rb"<meta[^>]+charset=[\"']?([\w-]+)", contenido[:6000], re.I
        )
        if coincidencia:
            charset = coincidencia.group(1).decode("ascii", "ignore")
    for codificacion in (charset, "utf-8", "latin-1"):
        if not codificacion:
            continue
        try:
            return contenido.decode(codificacion)
        except (LookupError, UnicodeDecodeError):
            continue
    return contenido.decode("utf-8", errors="replace")


def extraer_titulo(texto: str) -> str:
    coincidencia = re.search(r"<title[^>]*>(.*?)</title>", texto, re.S | re.I)
    if not coincidencia:
        return ""
    return re.sub(r"\s+", " ", html.unescape(coincidencia.group(1))).strip()


def texto_visible(texto: str) -> str:
    sin_scripts = re.sub(
        r"<(script|style|noscript|template)\b[^>]*>.*?</\1\s*>",
        " ", texto, flags=re.S | re.I,
    )
    sin_scripts = re.sub(r"<!--.*?-->", " ", sin_scripts, flags=re.S)
    sin_etiquetas = re.sub(r"<[^>]+>", " ", sin_scripts)
    return re.sub(r"\s+", " ", html.unescape(sin_etiquetas)).strip()


def es_bloqueo(titulo: str, visible: str) -> bool:
    base = f"{titulo} {visible[:12000]}".lower()
    return any(marca in base for marca in MARCAS_BLOQUEO)


@dataclass
class Resultado:
    url: str
    ok: bool = False
    estado: str = "error"
    metodo: str = "http"
    http: int | None = None
    titulo: str = ""
    final_url: str = ""
    contenido: bytes | None = None
    segundos: float = 0.0
    error: str = ""
    requiere_navegador: bool = False


# --------------------------------------------------------------------------- #
# Fase HTTP
# --------------------------------------------------------------------------- #
class Limitador:
    """Pausa global si el servidor empieza a limitar peticiones."""

    def __init__(self) -> None:
        self.hasta = 0.0
        self.lock = threading.Lock()

    def esperar(self) -> None:
        while True:
            with self.lock:
                falta = self.hasta - time.monotonic()
            if falta <= 0:
                return
            time.sleep(min(falta, 1.0))

    def pausar(self, segundos: float) -> None:
        with self.lock:
            self.hasta = max(self.hasta, time.monotonic() + segundos)


def _sesion_cffi(args: argparse.Namespace):
    sesion = getattr(_hilo, "sesion_cffi", None)
    if sesion is None:
        sesion = cffi_requests.Session(impersonate=args.impersonar)
        sesion.headers.update(CABECERAS_CFFI)
        if args.user_agent:
            sesion.headers["User-Agent"] = args.user_agent
        _hilo.sesion_cffi = sesion
    return sesion


def _opener_urllib(args: argparse.Namespace):
    opener = getattr(_hilo, "opener", None)
    if opener is None:
        manejadores = [urlrequest.HTTPCookieProcessor(http.cookiejar.CookieJar())]
        if args.proxy:
            manejadores.append(
                urlrequest.ProxyHandler({"http": args.proxy, "https": args.proxy})
            )
        opener = urlrequest.build_opener(*manejadores)
        _hilo.opener = opener
    return opener


def _procesar_respuesta(
    url: str, status: int, contenido: bytes, final_url: str,
    content_type: str, segundos: float, args: argparse.Namespace,
) -> Resultado:
    texto = decodificar(contenido, content_type)
    titulo = extraer_titulo(texto)
    visible = texto_visible(texto)

    if status in STATUS_BLOQUEO:
        motivo = f"HTTP {status}"
    elif status >= 500:
        motivo = f"HTTP {status}"
    elif es_bloqueo(titulo, visible):
        motivo = "pagina de bloqueo/captcha"
    elif status < 400 and len(visible) < args.min_texto:
        motivo = f"texto insuficiente ({len(visible)} caracteres)"
    else:
        motivo = ""

    if motivo:
        return Resultado(
            url=url, ok=False, metodo="http", http=status, titulo=titulo,
            final_url=final_url, contenido=contenido, segundos=segundos,
            error=motivo, requiere_navegador=True,
        )

    if status in (404, 410):
        estado, error = "no_encontrada", f"HTTP {status}"
    elif status >= 400:
        estado, error = "http_error", f"HTTP {status}"
    else:
        estado, error = "ok", ""

    return Resultado(
        url=url, ok=True, estado=estado, metodo="http", http=status,
        titulo=titulo, final_url=final_url, contenido=contenido,
        segundos=segundos, error=error,
    )


def descargar_http(
    url: str, args: argparse.Namespace, limitador: Limitador
) -> Resultado:
    inicio = time.monotonic()
    ultimo_error = ""
    intentos = max(1, args.retries)

    for intento in range(1, intentos + 1):
        limitador.esperar()
        try:
            if cffi_requests is not None:
                sesion = _sesion_cffi(args)
                kwargs = {"timeout": args.timeout, "allow_redirects": True}
                if args.proxy:
                    kwargs["proxies"] = {"http": args.proxy, "https": args.proxy}
                respuesta = sesion.get(url, **kwargs)
                status = int(respuesta.status_code)
                contenido = respuesta.content
                final_url = str(respuesta.url)
                content_type = respuesta.headers.get("content-type", "")
            else:
                cabeceras = dict(CABECERAS_URLLIB)
                if args.user_agent:
                    cabeceras["User-Agent"] = args.user_agent
                solicitud = urlrequest.Request(url, headers=cabeceras)
                with _opener_urllib(args).open(solicitud, timeout=args.timeout) as resp:
                    status = int(resp.status)
                    contenido = resp.read()
                    final_url = resp.geturl()
                    content_type = resp.headers.get("Content-Type", "")

            if status in (429, 503):
                limitador.pausar(args.pausa_429)

            return _procesar_respuesta(
                url, status, contenido, final_url, content_type,
                time.monotonic() - inicio, args,
            )

        except urlerror.HTTPError as exc:
            status = int(exc.code)
            contenido = exc.read()
            final_url = exc.geturl() or url
            content_type = exc.headers.get("Content-Type", "") if exc.headers else ""
            if status in (429, 503):
                limitador.pausar(args.pausa_429)
            return _procesar_respuesta(
                url, status, contenido, final_url, content_type,
                time.monotonic() - inicio, args,
            )

        except Exception as exc:  # timeouts, DNS, conexiones cortadas...
            ultimo_error = f"{type(exc).__name__}: {exc}".strip()
            if intento < intentos:
                espera = args.retries_base * (2 ** (intento - 1))
                time.sleep(espera + random.uniform(0, 1.5))

    return Resultado(
        url=url, ok=False, metodo="http", error=ultimo_error,
        segundos=time.monotonic() - inicio, requiere_navegador=True,
    )


def fase_http(
    urls: list[str], args: argparse.Namespace, manifiesto: Manifiesto,
    guardador: Guardador, limitador: Limitador,
) -> tuple[list[Resultado], dict[str, int]]:
    fallidos: list[Resultado] = []
    stats = {"http_ok": 0, "otros": 0}
    total = len(urls)
    contador = {"n": 0}

    def tarea(url: str) -> Resultado | None:
        with _lock_salida:
            contador["n"] += 1
            indice = contador["n"]
        resultado = descargar_http(url, args, limitador)

        if resultado.ok and resultado.contenido is not None:
            ruta = guardador.guardar(url, resultado.contenido)
            manifiesto.registrar({
                "url": url,
                "archivo": str(ruta),
                "estado": resultado.estado,
                "metodo": "http",
                "http": resultado.http,
                "titulo": resultado.titulo,
                "bytes": len(resultado.contenido),
                "segundos": round(resultado.segundos, 2),
                "final_url": resultado.final_url or url,
                "fecha": ahora(),
                "error": resultado.error,
            })
            with _lock_salida:
                if resultado.estado == "ok":
                    stats["http_ok"] += 1
                else:
                    stats["otros"] += 1
                kb = len(resultado.contenido) / 1024
                log(f"[{indice}/{total}] http {resultado.http} {kb:,.0f} KB | "
                    f"{resultado.titulo[:65]}")
            time.sleep(random.uniform(args.min_delay, args.max_delay))
            return None

        with _lock_salida:
            log(f"[{indice}/{total}] -> navegador | {resultado.error}")
        time.sleep(random.uniform(args.min_delay, args.max_delay))
        return resultado

    ejecutor = ThreadPoolExecutor(max_workers=args.workers)
    futuros = {ejecutor.submit(tarea, url): url for url in urls}
    try:
        for futuro in as_completed(futuros):
            try:
                resultado = futuro.result()
            except Exception as exc:
                url = futuros[futuro]
                log(f"x error inesperado en {url}: {type(exc).__name__}: {exc}")
                fallidos.append(Resultado(
                    url=url, error=f"{type(exc).__name__}: {exc}",
                    requiere_navegador=True,
                ))
                continue
            if resultado is not None:
                fallidos.append(resultado)
    except KeyboardInterrupt:
        for futuro in futuros:
            futuro.cancel()
        raise
    finally:
        ejecutor.shutdown(wait=True, cancel_futures=True)

    return fallidos, stats


# --------------------------------------------------------------------------- #
# Fase navegador (solo respaldo)
# --------------------------------------------------------------------------- #
def detectar_canal() -> str | None:
    candidatos = (
        (Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"))
         / "Google/Chrome/Application/chrome.exe", "chrome"),
        (Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"))
         / "Google/Chrome/Application/chrome.exe", "chrome"),
        (Path(os.environ.get("LOCALAPPDATA", ""))
         / "Google/Chrome/Application/chrome.exe", "chrome"),
        (Path(os.environ.get("PROGRAMFILES", r"C:\Program Files"))
         / "Microsoft/Edge/Application/msedge.exe", "msedge"),
        (Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"))
         / "Microsoft/Edge/Application/msedge.exe", "msedge"),
    )
    for ruta, canal in candidatos:
        if ruta.is_file():
            return canal
    return None


class Navegador:
    def __init__(self, args: argparse.Namespace, guardador: Guardador,
                 manifiesto: Manifiesto):
        self.args = args
        self.guardador = guardador
        self.manifiesto = manifiesto
        self._pw = None
        self.context = None
        self.page = None
        self.consecutivos_bloqueados = 0

    def iniciar(self) -> None:
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise SystemExit(
                "Faltan URLs que requieren navegador y Playwright no esta instalado.\n"
                "    pip install playwright\n"
                "    playwright install chromium"
            ) from exc

        self._pw = sync_playwright().start()
        canal = None if self.args.usar_chromium else (self.args.canal or detectar_canal())
        opciones = {
            "user_data_dir": str(self.args.profile),
            "headless": self.args.headless,
            "viewport": {"width": 1366, "height": 900},
            "locale": "es-MX",
            "timezone_id": "America/Mexico_City",
            "slow_mo": self.args.slow_mo,
            "ignore_https_errors": True,
            "args": [
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-first-run",
                "--no-default-browser-check",
            ],
        }
        if canal:
            opciones["channel"] = canal
        if self.args.proxy:
            opciones["proxy"] = {"server": self.args.proxy}
        if self.args.user_agent:
            opciones["user_agent"] = self.args.user_agent

        try:
            self.context = self._pw.chromium.launch_persistent_context(**opciones)
        except Exception as exc:
            if canal:
                log(f"Aviso: no se pudo abrir el canal {canal!r} ({exc}). "
                    "Se usara el Chromium incluido.")
                opciones.pop("channel", None)
                self.context = self._pw.chromium.launch_persistent_context(**opciones)
            else:
                raise

        self.context.set_default_timeout(self.args.timeout * 1000)
        self.context.add_init_script(
            """
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
            Object.defineProperty(navigator, 'languages',
                {get: () => ['es-MX', 'es', 'en-US', 'en']});
            window.chrome = window.chrome || {runtime: {}};
            """
        )
        self.page = self.context.pages[0] if self.context.pages else self.context.new_page()

    def cerrar(self) -> None:
        try:
            if self.context:
                self.context.close()
        except Exception:
            pass
        try:
            if self._pw:
                self._pw.stop()
        except Exception:
            pass

    # -- deteccion ---------------------------------------------------------- #
    def _texto_visible(self, page) -> str:
        try:
            return page.locator("body").inner_text(timeout=5000)
        except Exception:
            return ""

    def _hay_desafio(self, page) -> bool:
        try:
            candidatos = page.locator(
                "iframe[src*='captcha' i], iframe[src*='datadome' i], "
                "iframe[title*='captcha' i], #captcha, .captcha, "
                "[id*='captcha' i], [class*='captcha' i]"
            )
            for i in range(min(candidatos.count(), 10)):
                elemento = candidatos.nth(i)
                try:
                    if not elemento.is_visible():
                        continue
                    src = elemento.get_attribute("src") or ""
                    # reCAPTCHA invisible de paginas normales.
                    if "recaptcha/api2/aframe" in src or "recaptcha/api2/anchor" in src:
                        continue
                    return True
                except Exception:
                    continue
        except Exception:
            pass

        titulo = page.title().lower()
        if any(m in titulo for m in ("attention required", "just a moment",
                                     "access denied", "cloudflare")):
            return True
        texto = self._texto_visible(page)[:8000].lower()
        return any(marca in texto for marca in MARCAS_BLOQUEO)

    def _es_bloqueo_duro(self, page) -> bool:
        titulo = page.title().lower()
        texto = self._texto_visible(page)[:8000].lower()
        base = f"{titulo} {texto}"
        return any(m in base for m in (
            "sorry, you have been blocked",
            "you are unable to access",
            "attention required",
        ))

    def _esperar_contenido(self, page) -> None:
        try:
            page.wait_for_function(
                "min => document.body && document.body.innerText.trim().length >= min",
                arg=800, timeout=min(self.args.timeout * 1000, 25000),
            )
        except Exception:
            pass
        try:
            page.wait_for_load_state("networkidle", timeout=8000)
        except Exception:
            pass

    def _cerrar_banners(self, page) -> None:
        patrones = (
            r"^(aceptar|acepto|entendido|de acuerdo|ok|cerrar|continuar)$",
            r"aceptar (todas|cookies|todo)",
            r"^got it$",
        )
        for patron in patrones:
            try:
                boton = page.get_by_role("button", name=re.compile(patron, re.I)).first
                if boton.count() and boton.is_visible():
                    boton.click(timeout=1500)
                    page.wait_for_timeout(500)
                    return
            except Exception:
                continue

    def _hacer_scroll(self, page) -> None:
        for _ in range(4):
            try:
                page.mouse.wheel(0, 1400)
                page.wait_for_timeout(500)
            except Exception:
                break
        try:
            page.evaluate("window.scrollTo(0, 0)")
        except Exception:
            pass

    def _esperar_captcha_manual(self, page) -> bool:
        if self.args.headless:
            return False
        limite = time.monotonic() + self.args.captcha_timeout
        log("  ! Desafio anti-bot. Resuelvelo en la ventana del navegador.")
        while time.monotonic() < limite:
            page.wait_for_timeout(2000)
            if not self._hay_desafio(page):
                self._esperar_contenido(page)
                return True
        return False

    # -- una URL ------------------------------------------------------------ #
    def navegar(self, url: str) -> Resultado:
        page = self.page
        inicio = time.monotonic()
        http: int | None = None
        ultimo_error = ""
        intentos = max(1, self.args.retries)

        for intento in range(1, intentos + 1):
            try:
                respuesta = page.goto(
                    url, wait_until="domcontentloaded",
                    timeout=self.args.timeout * 1000,
                )
                http = respuesta.status if respuesta else None
                self._cerrar_banners(page)
                self._esperar_contenido(page)
                self._hacer_scroll(page)
                page.wait_for_timeout(random.randint(1000, 2000))

                if self._hay_desafio(page):
                    if self._es_bloqueo_duro(page):
                        contenido = page.content().encode("utf-8")
                        ruta = self.guardador.guardar_bloqueo(url, contenido)
                        return Resultado(
                            url=url, ok=False, estado="bloqueado", metodo="navegador",
                            http=http, titulo=page.title(), final_url=page.url,
                            contenido=contenido, segundos=time.monotonic() - inicio,
                            error=f"bloqueo duro; evidencia en {ruta}",
                        )
                    if not self._esperar_captcha_manual(page):
                        contenido = page.content().encode("utf-8")
                        ruta = self.guardador.guardar_bloqueo(url, contenido)
                        return Resultado(
                            url=url, ok=False, estado="bloqueado", metodo="navegador",
                            http=http, titulo=page.title(), final_url=page.url,
                            contenido=contenido, segundos=time.monotonic() - inicio,
                            error=f"captcha no resuelto; evidencia en {ruta}",
                        )

                contenido_texto = page.content()
                titulo = page.title()
                visible = self._texto_visible(page)
                if self._hay_desafio(page) or len(visible.strip()) < self.args.min_texto:
                    ultimo_error = (
                        f"contenido insuficiente ({len(visible)} caracteres)"
                        if len(visible.strip()) < self.args.min_texto
                        else "sigue el desafio anti-bot"
                    )
                    raise RuntimeError(ultimo_error)

                return Resultado(
                    url=url, ok=True, estado="ok", metodo="navegador", http=http,
                    titulo=titulo, final_url=page.url,
                    contenido=contenido_texto.encode("utf-8"),
                    segundos=time.monotonic() - inicio,
                )

            except KeyboardInterrupt:
                raise
            except Exception as exc:
                ultimo_error = f"{type(exc).__name__}: {exc}".strip()
                if intento < intentos:
                    espera = self.args.retries_base * (2 ** (intento - 1))
                    log(f"  ... reintento {intento}/{intentos} en {espera:.1f}s "
                        f"({ultimo_error})")
                    time.sleep(espera + random.uniform(0, 2))

        return Resultado(
            url=url, ok=False, estado="error", metodo="navegador", http=http,
            error=ultimo_error, segundos=time.monotonic() - inicio,
        )


def fase_navegador(
    resultados: list[Resultado], args: argparse.Namespace,
    manifiesto: Manifiesto, guardador: Guardador,
) -> dict[str, int]:
    stats = {"navegador_ok": 0, "fallos": 0}
    navegador = Navegador(args, guardador, manifiesto)
    total = len(resultados)
    try:
        navegador.iniciar()
        log(f"\nNavegador listo para {total} URLs. "
            "Si aparece un captcha, resolvelo manualmente.\n")
        for indice, fallo in enumerate(resultados, start=1):
            log(f"[{indice}/{total}] navegador | {fallo.url}")
            resultado = navegador.navegar(fallo.url)

            if resultado.ok and resultado.contenido is not None:
                ruta = guardador.guardar(fallo.url, resultado.contenido)
                manifiesto.registrar({
                    "url": fallo.url,
                    "archivo": str(ruta),
                    "estado": "ok",
                    "metodo": "navegador",
                    "http": resultado.http,
                    "titulo": resultado.titulo,
                    "bytes": len(resultado.contenido),
                    "segundos": round(resultado.segundos, 2),
                    "final_url": resultado.final_url or fallo.url,
                    "fecha": ahora(),
                    "error": "",
                })
                stats["navegador_ok"] += 1
                navegador.consecutivos_bloqueados = 0
                log(f"  ok {len(resultado.contenido) / 1024:,.0f} KB en "
                    f"{resultado.segundos:.1f}s | {resultado.titulo[:65]}")
            else:
                stats["fallos"] += 1
                contenido = resultado.contenido
                if contenido is None:
                    try:
                        contenido = navegador.page.content().encode("utf-8")
                    except Exception:
                        contenido = b""
                archivo = ""
                if contenido:
                    try:
                        archivo = str(guardador.guardar_bloqueo(fallo.url, contenido))
                    except Exception:
                        pass
                manifiesto.registrar({
                    "url": fallo.url,
                    "archivo": archivo,
                    "estado": resultado.estado,
                    "metodo": "navegador",
                    "http": resultado.http,
                    "titulo": resultado.titulo,
                    "bytes": len(contenido or b""),
                    "segundos": round(resultado.segundos, 2),
                    "final_url": resultado.final_url or fallo.url,
                    "fecha": ahora(),
                    "error": resultado.error,
                })
                log(f"  x {resultado.estado}: {resultado.error}")
                if resultado.estado == "bloqueado":
                    navegador.consecutivos_bloqueados += 1
                else:
                    navegador.consecutivos_bloqueados = 0
                if navegador.consecutivos_bloqueados >= args.max_bloqueos:
                    log(f"\nSe detuvo tras {navegador.consecutivos_bloqueados} "
                        "bloqueos seguidos.")
                    stats["fallos"] += total - indice
                    break

            if indice < total:
                time.sleep(random.uniform(args.min_delay, args.max_delay))
    finally:
        navegador.cerrar()

    return stats


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Descarga HTML de fichas de Inmuebles24 (HTTP + navegador).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--data-dir", type=Path, default=Path("data"),
                        help="Carpeta con los .txt de URLs.")
    parser.add_argument("--patron", default="*.txt",
                        help="Patron glob dentro de --data-dir.")
    parser.add_argument("--urls-file", type=Path, default=None,
                        help="Archivo alternativo con una URL por linea.")
    parser.add_argument("--out-dir", type=Path, default=Path("html_renderizado"),
                        help="Carpeta de salida.")
    parser.add_argument("--profile", type=Path, default=Path(".perfil_navegador"),
                        help="Perfil persistente de Chrome (cookies/sesion).")
    parser.add_argument("--workers", type=int,
                        default=max(1, os.cpu_count() or 4),
                        help="Peticiones HTTP concurrentes "
                             "(por defecto, todos los nucleos de CPU).")
    parser.add_argument("--timeout", type=int, default=30,
                        help="Timeout por peticion/pagina (segundos).")
    parser.add_argument("--retries", type=int, default=2,
                        help="Intentos por URL ante errores de red.")
    parser.add_argument("--retries-base", type=float, default=3.0,
                        help="Base del backoff exponencial.")
    parser.add_argument("--min-delay", type=float, default=0.3,
                        help="Pausa minima por peticion (segundos).")
    parser.add_argument("--max-delay", type=float, default=0.9,
                        help="Pausa maxima por peticion (segundos).")
    parser.add_argument("--pausa-429", type=float, default=30.0,
                        help="Pausa global al recibir HTTP 429/503.")
    parser.add_argument("--min-texto", type=int, default=800,
                        help="Texto visible minimo para aceptar una pagina.")
    parser.add_argument("--limit", type=int, default=0,
                        help="Maximo de URLs a procesar (0 = todas).")
    parser.add_argument("--offset", type=int, default=0,
                        help="Salta las primeras N URLs.")
    parser.add_argument("--shard", default=None, metavar="I/N",
                        help="Procesa solo el shard I de N, p. ej. 1/3.")
    parser.add_argument("--force", action="store_true",
                        help="Vuelve a descargar aunque ya exista.")
    parser.add_argument("--solo-http", action="store_true",
                        help="No usa navegador; lista pendientes en un .txt.")
    parser.add_argument("--solo-navegador", action="store_true",
                        help="Omite HTTP y procesa todo con el navegador.")
    parser.add_argument("--headless", action="store_true",
                        help="Navegador sin ventana (no permite captcha manual).")
    parser.add_argument("--captcha-timeout", type=int, default=300,
                        help="Espera maxima para captcha manual (segundos).")
    parser.add_argument("--max-bloqueos", type=int, default=3,
                        help="Bloqueos seguidos antes de detener el navegador.")
    parser.add_argument("--canal", default=None,
                        help="Canal de Playwright: chrome, msedge... "
                             "(por defecto se autodetecta).")
    parser.add_argument("--usar-chromium", action="store_true",
                        help="Usa el Chromium de Playwright en vez de Chrome real.")
    parser.add_argument("--impersonar", default="chrome",
                        help="Perfil TLS de curl_cffi (chrome, chrome136, safari...).")
    parser.add_argument("--proxy", default=None,
                        help="Proxy HTTP/SOCKS, p. ej. http://host:8080.")
    parser.add_argument("--user-agent", default=None,
                        help="User-Agent personalizado.")
    parser.add_argument("--slow-mo", type=int, default=0,
                        help="Ralentiza cada accion de Playwright (ms).")
    parser.add_argument("--solo-fichas", action="store_true", default=True,
                        help="Solo URLs cuyo path contenga /propiedades/.")
    parser.add_argument("--cualquier-url", dest="solo_fichas", action="store_false",
                        help="Acepta cualquier URL de inmuebles24.com.")
    parser.add_argument("--dry-run", action="store_true",
                        help="Solo lista URLs y nombres de archivo, sin descargar.")
    return parser


def main() -> int:
    args = construir_parser().parse_args()
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    if args.workers < 1:
        print("--workers debe ser >= 1.", file=sys.stderr)
        return 2
    if args.solo_http and args.solo_navegador:
        print("--solo-http y --solo-navegador son excluyentes.", file=sys.stderr)
        return 2

    urls = descubrir_urls(args.data_dir, args.patron, args.solo_fichas, args.urls_file)
    if not urls:
        print("No se encontraron URLs.", file=sys.stderr)
        return 1

    sufijo = ""
    if args.shard:
        try:
            shard, total_shards = (int(x) for x in args.shard.split("/", 1))
            if not 1 <= shard <= total_shards:
                raise ValueError
        except ValueError:
            print("Formato de --shard invalido; usa I/N (p. ej. 1/3).", file=sys.stderr)
            return 2
        urls = [u for i, u in enumerate(urls) if i % total_shards == shard - 1]
        sufijo = f"-shard-{shard}de{total_shards}"
        args.profile = args.profile.with_name(args.profile.name + sufijo)

    if args.offset:
        urls = urls[args.offset:]
    if args.limit:
        urls = urls[: args.limit]

    args.out_dir.mkdir(parents=True, exist_ok=True)
    manifiesto_ruta = args.out_dir / f"manifiesto{sufijo}.jsonl"
    resumen_ruta = args.out_dir / f"resumen{sufijo}.csv"

    print(f"URLs seleccionadas: {len(urls)}")
    print(f"Workers HTTP: {args.workers}")
    print(f"HTML: {args.out_dir / 'html'}")
    print(f"Manifiesto: {manifiesto_ruta}")

    if args.dry_run:
        for i, url in enumerate(urls, start=1):
            print(f"{i:5d}  {nombre_archivo(url)}  <-  {url}")
        return 0

    manifiesto = Manifiesto(manifiesto_ruta)
    guardador = Guardador(args.out_dir)

    ya = 0
    if not args.force:
        pendientes: list[str] = []
        for url in urls:
            registro = manifiesto.datos.get(url)
            if registro and registro.get("estado") in ESTADOS_TERMINALES:
                archivo = Path(registro.get("archivo", ""))
                if archivo.is_file() and archivo.stat().st_size > 0:
                    ya += 1
                    continue
            esperado = guardador.html_dir / nombre_archivo(url)
            if esperado.is_file() and esperado.stat().st_size > 1000:
                ya += 1
                continue
            pendientes.append(url)
        urls = pendientes
        print(f"Ya descargadas: {ya} | Pendientes: {len(urls)}")
        if not urls:
            print("Nada por hacer.")
            escribir_csv(resumen_ruta, manifiesto.datos)
            return 0

    if cffi_requests is None and not args.solo_navegador:
        print("Aviso: curl_cffi no esta instalado; se usara urllib como respaldo.")

    limitador = Limitador()
    stats = {"http_ok": 0, "otros": 0, "navegador_ok": 0, "fallos": 0}
    fallidos: list[Resultado] = []
    inicio = time.monotonic()

    try:
        if not args.solo_navegador:
            log(f"\nFase HTTP con {args.workers} workers...")
            fallidos, stats_http = fase_http(
                urls, args, manifiesto, guardador, limitador
            )
            stats.update(stats_http)
        else:
            fallidos = [Resultado(url=u, error="forzado a navegador",
                                  requiere_navegador=True) for u in urls]

        if fallidos:
            log(f"\nRequieren navegador: {len(fallidos)}")
            if args.solo_http:
                pendientes_ruta = args.out_dir / f"pendientes_navegador{sufijo}.txt"
                pendientes_ruta.write_text(
                    "\n".join(r.url for r in fallidos) + "\n", encoding="utf-8"
                )
                log(f"Pendientes guardados en {pendientes_ruta}")
                stats["fallos"] = len(fallidos)
            else:
                try:
                    stats_nav = fase_navegador(
                        fallidos, args, manifiesto, guardador
                    )
                    stats.update(stats_nav)
                except SystemExit as exc:
                    print(exc, file=sys.stderr)
                    stats["fallos"] += len(fallidos)

    except KeyboardInterrupt:
        log("\nInterrumpido por el usuario. El avance queda guardado.")
    finally:
        escribir_csv(resumen_ruta, manifiesto.datos)

    transcurrido = time.monotonic() - inicio
    print(
        f"\nResumen de esta ejecucion: {stats['http_ok']} por HTTP, "
        f"{stats['navegador_ok']} por navegador, "
        f"{stats['otros']} sin ficha/error HTTP, "
        f"{stats['fallos']} fallos, {transcurrido / 60:.1f} min."
    )
    if ya:
        print(f"Ya existentes de antes: {ya}")
    print(f"CSV: {resumen_ruta}")
    return 0 if stats["fallos"] == 0 else 3


if __name__ == "__main__":
    raise SystemExit(main())
