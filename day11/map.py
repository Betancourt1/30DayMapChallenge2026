"""Render static publication-grade cartography for Day 11: Topographic Soundscapes."""

from __future__ import annotations

from pathlib import Path
import sys

import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import numpy as np
from PIL import Image

DAY_DIR = Path(__file__).resolve().parent
REPO_ROOT = DAY_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from day11.backend.elevation_sampler import ElevationSampler
from day11.backend.presets import PRESETS
from day11.backend.sound_synthesizer import compute_acoustic_metrics, synthesize_audio


def render(raw_dir: Path, output_dir: Path) -> None:
    """Render high-resolution cartographic figure and waveform for Topographic Soundscapes."""
    output_dir.mkdir(parents=True, exist_ok=True)
    sampler = ElevationSampler()

    # Select iconic Teide transect
    preset = next((p for p in PRESETS if p["id"] == "teide"), PRESETS[0])
    coords = preset["coordinates"]

    # Sample profile with high density
    profile = sampler.sample_path(coords, num_samples=500)
    metrics = compute_acoustic_metrics(
        profile["distances_km"],
        profile["elevations_m"],
        profile["slopes_deg"],
        profile["roughness"]
    )

    distances = np.array(profile["distances_km"])
    elevations = np.array(profile["elevations_m"])
    slopes = np.array(profile["slopes_deg"])

    # Configure editorial layout
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["axes.edgecolor"] = "#CBD5E1"
    plt.rcParams["axes.linewidth"] = 0.8

    fig = plt.figure(figsize=(14, 10), facecolor="#0B0F17", dpi=300)
    gs = gridspec.GridSpec(3, 2, height_ratios=[1.1, 1.0, 0.7], width_ratios=[1.3, 1.0], hspace=0.35, wspace=0.25)

    # 1. Main Topographic Waveform Panel (Top Span)
    ax_wave = fig.add_subplot(gs[0, :])
    ax_wave.set_facecolor("#030712")

    # Gradient fill under curve
    ax_wave.fill_between(distances, elevations, color="#0EA5E9", alpha=0.25)
    ax_wave.fill_between(distances, elevations, color="#38BDF8", alpha=0.15)
    # Waveform stroke
    ax_wave.plot(distances, elevations, color="#38BDF8", linewidth=2.2, label="Perfil de Elevación $z(x)$ [Forma de Onda]")

    # Highlight peak
    peak_idx = int(np.argmax(elevations))
    ax_wave.scatter([distances[peak_idx]], [elevations[peak_idx]], color="#F43F5E", s=80, zorder=5, label=f"Cima del Teide ({elevations[peak_idx]:.0f} m)")
    ax_wave.annotate(
        f"Cumbre del Teide\n{elevations[peak_idx]:.0f} m · {metrics['peak_note']}",
        xy=(distances[peak_idx], elevations[peak_idx]),
        xytext=(distances[peak_idx] + 2, elevations[peak_idx] - 300),
        color="#F8FAFC",
        fontsize=10,
        fontweight="bold",
        arrowprops=dict(arrowstyle="->", color="#F43F5E", lw=1.5),
        bbox=dict(boxstyle="round,pad=0.4", fc="#1E293B", ec="#F43F5E", lw=1)
    )

    # Key landmark annotations
    ax_wave.annotate("Océano Atlántico\n(Puerto de la Cruz, 0 m)", xy=(0, elevations[0]), xytext=(1.5, 600),
                     color="#94A3B8", fontsize=8.5,
                     arrowprops=dict(arrowstyle="->", color="#94A3B8", lw=1))

    ax_wave.annotate("Costa Sur\n(Los Cristianos, 0 m)", xy=(distances[-1], elevations[-1]), xytext=(distances[-1] - 8, 700),
                     color="#94A3B8", fontsize=8.5,
                     arrowprops=dict(arrowstyle="->", color="#94A3B8", lw=1))

    ax_wave.set_title("OSCILOGRAMA TOPOGRÁFICO CONTINUO · TRANSECTO DE TENERIFE: COSTA NORTE → CUMBRE DEL TEIDE → COSTA SUR",
                      color="#F8FAFC", fontsize=12, fontweight="bold", pad=12, loc="left")
    ax_wave.set_xlabel("Distancia acumulada sobre la superficie terrestre (km)", color="#94A3B8", fontsize=10)
    ax_wave.set_ylabel("Altitud / Amplitud Acústica (m)", color="#94A3B8", fontsize=10)
    ax_wave.tick_params(colors="#94A3B8", labelsize=9)
    ax_wave.grid(True, linestyle="--", alpha=0.15, color="#FFFFFF")
    ax_wave.legend(facecolor="#0F172A", edgecolor="#334155", labelcolor="#F8FAFC", loc="upper left", fontsize=9)

    # 2. Gradient / Slope Analysis (Middle Left)
    ax_slope = fig.add_subplot(gs[1, 0])
    ax_slope.set_facecolor("#030712")
    ax_slope.fill_between(distances, slopes, color="#F59E0B", alpha=0.3)
    ax_slope.plot(distances, slopes, color="#F59E0B", linewidth=1.5)
    ax_slope.set_title("MODULACIÓN TÍMBRICA: GRADIENTE PENDIENTE |dz/dx| (Aspereza / FM)",
                       color="#F8FAFC", fontsize=10, fontweight="bold", pad=8, loc="left")
    ax_slope.set_xlabel("Distancia (km)", color="#94A3B8", fontsize=9)
    ax_slope.set_ylabel("Inclinación (°)", color="#94A3B8", fontsize=9)
    ax_slope.tick_params(colors="#94A3B8", labelsize=8.5)
    ax_slope.grid(True, linestyle="--", alpha=0.15, color="#FFFFFF")

    # 3. Spatial Power Spectrum / FFT (Middle Right)
    ax_fft = fig.add_subplot(gs[1, 1])
    ax_fft.set_facecolor("#030712")
    n = len(elevations)
    d_km = distances[-1] / (n - 1)
    z_detrend = elevations - np.linspace(elevations[0], elevations[-1], n)
    fft_vals = np.abs(np.fft.rfft(z_detrend * np.hanning(n))) ** 2
    fft_freqs = np.fft.rfftfreq(n, d=d_km)

    # Plot first 30 harmonics
    limit = min(40, len(fft_freqs))
    ax_fft.stem(fft_freqs[1:limit], fft_vals[1:limit] / np.max(fft_vals), linefmt="#818CF8", markerfmt="o", basefmt=" ")
    ax_fft.set_title("ESPECTRO DE POTENCIA ESPACIAL (FFT) · ARMÓNICOS DEL RELIEVE",
                     color="#F8FAFC", fontsize=10, fontweight="bold", pad=8, loc="left")
    ax_fft.set_xlabel("Frecuencia espacial (ciclos / km)", color="#94A3B8", fontsize=9)
    ax_fft.set_ylabel("Densidad espectral normalizada", color="#94A3B8", fontsize=9)
    ax_fft.tick_params(colors="#94A3B8", labelsize=8.5)
    ax_fft.grid(True, linestyle="--", alpha=0.15, color="#FFFFFF")

    # 4. Telemetry and Theoretical Synthesis Panel (Bottom Span)
    ax_meta = fig.add_subplot(gs[2, :])
    ax_meta.set_facecolor("#0F172A")
    ax_meta.axis("off")

    meta_text = (
        f"PARÁMETROS CUANTIFICADOS DEL PAISAJE SONORO (EPSG:4326 / Terrarium Global Elevation Model):\n"
        f"• Distancia total: {profile['total_distance_km']} km  |  • Desnivel pico a pico (Δz): {metrics['relief_delta_m']} m  |  • Cota máxima: {metrics['max_elevation_m']} m\n"
        f"• Tono fundamental equivalente: {metrics['fundamental_note']}  |  • Frecuencia en cumbre: {metrics['peak_note']}\n"
        f"• Centroide tímbrico espacial: {metrics['spectral_centroid_cycles_per_km']} ciclos/km  |  • Entropía armónica: {metrics['spectral_flatness']} (Régimen {metrics['timbre_description']})\n"
        f"• Mapeo auditivo: f(t) = f_base · 2^(k · z(t)), con modulación FM indexada a la pendiente local |dz/dx|.\n"
        f"#30DayMapChallenge 2026 · Día 11: Senses: Sound · Plataforma Interactiva Topographic Soundscapes"
    )
    ax_meta.text(0.02, 0.5, meta_text, color="#CBD5E1", fontsize=9.5, fontfamily="monospace",
                 va="center", ha="left", linespacing=1.6)

    # Save outputs
    out_png = output_dir / "day11-topographic-sound.png"
    out_svg = output_dir / "day11-topographic-sound.svg"
    out_compat = output_dir / "day11-barcelona-sound.png"

    fig.savefig(out_png, dpi=300, bbox_inches="tight", facecolor=fig.get_facecolor())
    fig.savefig(out_svg, bbox_inches="tight", facecolor=fig.get_facecolor())
    fig.savefig(out_compat, dpi=300, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)

    print(f"Rendered: {out_png}")
    print(f"Rendered: {out_svg}")


def main() -> int:
    import runpy
    day_dir = Path(__file__).resolve().parent
    helper = runpy.run_path(str(day_dir.parent / "scripts" / "daily_starter.py"))
    return helper["map_main"](day_dir, render)



if __name__ == "__main__":
    raise SystemExit(main())
