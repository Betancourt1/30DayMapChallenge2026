"""Web & REST API server for Topographic Soundscapes (Day 11: Senses: Sound)."""

from __future__ import annotations

import argparse
import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import sys
from urllib.parse import urlparse

# Ensure repository root is on sys.path
DAY_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = DAY_DIR / "frontend"
REPO_ROOT = DAY_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from day11.backend.elevation_sampler import ElevationSampler
from day11.backend.presets import PRESETS
from day11.backend.sound_synthesizer import compute_acoustic_metrics, synthesize_audio

sampler = ElevationSampler(zoom=11)


class SoundscapeAPIHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api":
            self.send_json_response({
                "service": "Topographic Soundscapes API (topo synth)",
                "day": 11,
                "theme": "Senses: Sound",
                "endpoints": {
                    "GET /": "Interfaz interactiva topo synth",
                    "GET /api/presets": "Lista de trayectorias emblemáticas precargadas",
                    "POST /api/sonify": "Muestreo de elevación, análisis acústico y síntesis WAV",
                    "GET /api/tile/{z}/{x}/{y}.png": "Proxy y caché local de teselas Terrarium RGB"
                }
            })
            return

        if path == "/api/presets":
            self.send_json_response(PRESETS)
            return

        if path.startswith("/api/tile/"):
            parts = path.strip("/").split("/")
            if len(parts) == 5 and parts[4].endswith(".png"):
                try:
                    z = int(parts[2])
                    x = int(parts[3])
                    y = int(parts[4].replace(".png", ""))
                    sampler.get_tile(z, x, y)
                    n_tiles = 1 << z
                    x_norm = x % n_tiles
                    y_norm = max(0, min(n_tiles - 1, y))
                    tile_file = sampler.cache_dir / f"{z}_{x_norm}_{y_norm}.png"
                    if tile_file.exists():
                        data = tile_file.read_bytes()
                        self.send_response(200)
                        self.send_header("Content-Type", "image/png")
                        self.send_header("Content-Length", str(len(data)))
                        self.send_header("Cache-Control", "public, max-age=86400")
                        self.send_header("Access-Control-Allow-Origin", "*")
                        self.end_headers()
                        self.wfile.write(data)
                        return
                except Exception as exc:
                    self.send_error(400, f"Invalid tile request: {exc}")
                    return
            self.send_error(404, "Tile not found")
            return

        # Serve static frontend files
        rel_path = "index.html" if path in ("/", "/index.html") else path.lstrip("/")
        target_file = (FRONTEND_DIR / rel_path).resolve()
        if str(target_file).startswith(str(FRONTEND_DIR.resolve())) and target_file.is_file():
            content = target_file.read_bytes()
            mime_type, _ = mimetypes.guess_type(str(target_file))
            self.send_response(200)
            self.send_header("Content-Type", f"{mime_type or 'application/octet-stream'}; charset=utf-8" if (mime_type or "").startswith("text/") or str(target_file).endswith((".js", ".css", ".html", ".svg")) else (mime_type or "application/octet-stream"))
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(content)
            return

        self.send_error(404, "Not found")

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/sonify":
            length = int(self.headers.get("Content-Length", 0))
            if length == 0:
                self.send_error(400, "Empty payload")
                return

            try:
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                coordinates = body.get("coordinates", [])
                if len(coordinates) < 2:
                    self.send_error(400, "At least 2 coordinate points are required: [[lon, lat], ...]")
                    return

                num_samples = int(body.get("samples", 300))
                duration = float(body.get("duration", 8.0))
                mode = str(body.get("mode", "scan"))
                req_zoom = body.get("zoom")
                synth_params = body.get("synth_params") or {}

                # Sample elevation profile
                profile = sampler.sample_path(
                    coordinates,
                    num_samples=num_samples,
                    zoom=int(req_zoom) if req_zoom is not None else None,
                )

                # Compute acoustic metrics
                metrics = compute_acoustic_metrics(
                    profile["distances_km"],
                    profile["elevations_m"],
                    profile["slopes_deg"],
                    profile["roughness"],
                )

                # Synthesize audible audio
                wav_bytes, wavetable = synthesize_audio(
                    profile["distances_km"],
                    profile["elevations_m"],
                    profile["slopes_deg"],
                    duration_sec=duration,
                    mode=mode,
                    roughness=profile["roughness"],
                    synth_params=synth_params,
                )

                audio_base64 = "data:audio/wav;base64," + base64.b64encode(wav_bytes).decode("ascii")

                response_payload = {
                    "profile": profile,
                    "metrics": metrics,
                    "audio_base64": audio_base64,
                    "wavetable": wavetable,
                }
                self.send_json_response(response_payload)
            except Exception as exc:
                self.send_error(500, f"Error processing trajectory: {exc}")
            return

        self.send_error(404, "Unknown endpoint")

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def send_json_response(self, data: object, status: int = 200):
        body = json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        sys.stdout.write(f"[SoundscapeAPI] {args[0]} {args[1]} -> {args[2]}\n")
        sys.stdout.flush()


def run_server(port: int = 8080, host: str = "127.0.0.1"):
    ThreadingHTTPServer.allow_reuse_address = True
    server_address = (host, port)
    httpd = ThreadingHTTPServer(server_address, SoundscapeAPIHandler)
    print(f"\n=======================================================")
    print(f"🎵 Topographic Soundscape API Server running at:")
    print(f"   http://{host}:{port}/api")
    print(f"=======================================================\n")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping API server...")
        httpd.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Topographic Soundscape Pure API Server")
    parser.add_argument("--port", type=int, default=8080, help="Port to listen on (default: 8080)")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host to bind (default: 127.0.0.1)")
    args = parser.parse_args()
    run_server(port=args.port, host=args.host)
