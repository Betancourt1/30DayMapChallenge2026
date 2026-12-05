"""Acoustic metrics and sound synthesis engine for topographic profiles."""

from __future__ import annotations

import io
import math
from typing import Any

import numpy as np
from scipy import fft, signal
from scipy.io import wavfile
from scipy.interpolate import interp1d

SAMPLE_RATE = 48000
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
MUSICAL_KEYS = ["A min", "D min", "E min", "G maj", "C maj", "F# min", "B min", "C min"]


def freq_to_note_name(freq_hz: float) -> str:
    """Convert frequency in Hz to nearest musical note name (e.g. A4, C#3)."""
    if freq_hz <= 0:
        return "N/A"
    # A4 = 440 Hz is MIDI note 69
    midi = 69 + 12 * math.log2(freq_hz / 440.0)
    midi_round = int(round(midi))
    octave = (midi_round // 12) - 1
    note_idx = midi_round % 12
    cents = int(round((midi - midi_round) * 100))
    cents_str = f"{cents:+d}¢" if abs(cents) > 5 else ""
    return f"{NOTE_NAMES[note_idx]}{octave} ({round(freq_hz, 1)} Hz{f' {cents_str}' if cents_str else ''})"


def compute_acoustic_metrics(
    distances_km: list[float],
    elevations_m: list[float],
    slopes_deg: list[float],
    roughness: list[float],
) -> dict[str, Any]:
    """Compute mathematical, spatial-frequency, and acoustic metrics from profile."""
    z = np.array(elevations_m, dtype=np.float64)
    d = np.array(distances_km, dtype=np.float64)
    total_km = float(d[-1]) if len(d) > 0 else 1.0

    z_min = float(np.min(z))
    z_max = float(np.max(z))
    relief = z_max - z_min
    z_mean = float(np.mean(z))
    z_std = float(np.std(z))

    # Cumulative positive elevation gain (smoothed slightly to avoid DEM quantization noise)
    if len(z) >= 5:
        kernel = np.array([0.15, 0.2, 0.3, 0.2, 0.15])
        smooth_z = np.convolve(z, kernel, mode="valid")
        diffs = np.diff(smooth_z)
    else:
        diffs = np.diff(z)
    elevation_gain_m = float(np.sum(diffs[diffs > 0]))

    # Spatial FFT
    n = len(z)
    sampling_interval_km = total_km / max(1, n - 1)
    # Detrend for spectral analysis
    z_detrend = z - np.linspace(z[0], z[-1], n)
    z_fft = fft.rfft(z_detrend * np.hanning(n))
    freqs = fft.rfftfreq(n, d=sampling_interval_km)  # cycles per km
    psd = np.abs(z_fft) ** 2

    # Skip zero-frequency DC
    if len(freqs) > 1:
        psd_active = psd[1:]
        freqs_active = freqs[1:]
        sum_psd = np.sum(psd_active)
        if sum_psd > 0:
            spectral_centroid = float(np.sum(freqs_active * psd_active) / sum_psd)
            # Spectral flatness / entropy (Wiener entropy)
            log_mean = np.mean(np.log(psd_active + 1e-12))
            arith_mean = np.mean(psd_active) + 1e-12
            flatness = float(np.clip(np.exp(log_mean) / arith_mean, 0.0, 1.0))
        else:
            spectral_centroid = 0.0
            flatness = 0.0
        dom_idx = int(np.argmax(psd_active))
        dominant_spatial_freq = float(freqs_active[dom_idx])
        dominant_wavelength_km = float(1.0 / dominant_spatial_freq) if dominant_spatial_freq > 0 else total_km
    else:
        spectral_centroid = 0.0
        flatness = 0.0
        dominant_spatial_freq = 0.0
        dominant_wavelength_km = total_km

    # Equivalent audible frequency mapping
    # 0 m -> 110 Hz (A2), 4000 m -> 880 Hz (A5)
    f_audible_base = 110.0 * (2.0 ** (np.clip(z_mean, 0, 4000) / 1000.0 * 0.75))
    f_audible_peak = 110.0 * (2.0 ** (np.clip(z_max, 0, 4000) / 1000.0 * 0.75))

    # Estimate rhythmic BPM from terrain undulation and mean slope
    mean_slope = float(np.mean(slopes_deg)) if slopes_deg else 5.0
    estimated_bpm = int(np.clip(round(58 + mean_slope * 1.45 + spectral_centroid * 8.5), 52, 148))

    # Determine musical key from mean elevation and relief character
    if 1500 <= z_mean <= 2200 and 500 <= relief <= 1100:
        musical_key = "A min"
    else:
        key_idx = int(round(z_mean / 350.0 + relief / 500.0)) % len(MUSICAL_KEYS)
        musical_key = MUSICAL_KEYS[key_idx]

    return {
        "min_elevation_m": round(z_min, 1),
        "max_elevation_m": round(z_max, 1),
        "relief_delta_m": round(relief, 1),
        "elevation_gain_m": round(elevation_gain_m, 1),
        "mean_elevation_m": round(z_mean, 1),
        "std_elevation_m": round(z_std, 1),
        "total_distance_km": round(total_km, 2),
        "max_slope_deg": round(float(np.max(slopes_deg)), 1) if slopes_deg else 0.0,
        "mean_slope_deg": round(mean_slope, 1),
        "mean_roughness": round(float(np.mean(roughness)), 2) if roughness else 0.0,
        "dominant_spatial_freq_cycles_per_km": round(dominant_spatial_freq, 3),
        "dominant_wavelength_km": round(dominant_wavelength_km, 2),
        "spectral_centroid_cycles_per_km": round(spectral_centroid, 3),
        "spectral_flatness": round(flatness, 3),
        "estimated_bpm": estimated_bpm,
        "musical_key": musical_key,
        "sample_rate_khz": 48,
        "timbre_description": (
            "Fractal / Rugoso (Alta presencia de crestas y armónicos)"
            if flatness > 0.35 or spectral_centroid > 1.5
            else "Resonante / Suave (Ondulación topográfica sinusoidal dominante)"
        ),
        "fundamental_note": freq_to_note_name(f_audible_base),
        "peak_note": freq_to_note_name(f_audible_peak),
    }


def synthesize_audio(
    distances_km: list[float],
    elevations_m: list[float],
    slopes_deg: list[float],
    duration_sec: float = 8.0,
    mode: str = "scan",
    f_min_hz: float = 110.0,   # A2
    f_max_hz: float = 659.25,  # E5
    roughness: list[float] | None = None,
    synth_params: dict[str, float] | None = None,
) -> tuple[bytes, list[float]]:
    """
    Synthesize audible 16-bit PCM WAV at 48 kHz.
    Modes:
      - 'scan': sweeping playhead along the path with altitude-pitch, slope-FM, roughness-texture & excitation.
      - 'wavetable': repeating cycle of the normalized terrain shape at fundamental tone.
    Returns: (wav_bytes, normalized_wavetable_256)
    """
    params = synth_params or {}
    p_alt = float(np.clip(params.get("alt", 0.58), 0.05, 1.0))
    p_pend = float(np.clip(params.get("pend", 0.50), 0.0, 1.0))
    p_rug = float(np.clip(params.get("rug", 0.42), 0.0, 1.0))
    p_spd = float(np.clip(params.get("spd", 0.50), 0.1, 1.0))
    p_exc = float(np.clip(params.get("exc", 0.60), 0.0, 1.0))

    # Adjust effective duration based on speed parameter if synth_params provided
    if synth_params and "spd" in synth_params and "duration" not in synth_params:
        duration_sec = float(np.clip(duration_sec * (1.45 - 0.9 * p_spd), 2.5, 20.0))

    z = np.array(elevations_m, dtype=np.float64)
    n_points = len(z)
    z_min, z_max = float(np.min(z)), float(np.max(z))
    relief = max(1.0, z_max - z_min)
    z_norm = (z - z_min) / relief  # [0, 1]

    # Generate 256-point normalized single-cycle wavetable for client-side Web Audio
    if n_points > 1:
        x_orig = np.linspace(0, 1, n_points)
        x_target = np.linspace(0, 1, 256)
        interpolator = interp1d(x_orig, z_norm * 2.0 - 1.0, kind="linear")
        wavetable_256 = [float(round(v, 4)) for v in interpolator(x_target)]
    else:
        wavetable_256 = [0.0] * 256

    total_samples = int(duration_sec * SAMPLE_RATE)
    t = np.linspace(0, duration_sec, total_samples, endpoint=False)

    if mode == "wavetable":
        f_fund = 110.0 * (2.0 ** (p_alt * 1.5))
        phase = (t * f_fund) % 1.0
        wave_cycle = np.array(wavetable_256)
        idx_float = phase * (len(wave_cycle) - 1)
        idx_int = idx_float.astype(int)
        frac = idx_float - idx_int
        audio = (1.0 - frac) * wave_cycle[idx_int] + frac * wave_cycle[np.minimum(idx_int + 1, len(wave_cycle) - 1)]
        env = np.sin(np.pi * np.linspace(0, 1, total_samples)) ** 0.25
        audio = audio * env * 0.78
    else:
        # 'scan' mode: playhead travels the terrain
        x_norm = np.linspace(0, 1, total_samples)
        pts_norm = np.linspace(0, 1, n_points)
        interp_z = interp1d(pts_norm, z_norm, kind="linear")(x_norm)

        # Interpolate slope for FM modulation
        slopes = np.array(slopes_deg, dtype=np.float64) if slopes_deg else np.zeros(n_points)
        interp_slope = interp1d(pts_norm, slopes, kind="linear")(x_norm)
        slope_norm = np.clip(interp_slope / 35.0, 0.0, 1.0)

        # Interpolate roughness for texture / granular wind modulation
        rough_arr = np.array(roughness, dtype=np.float64) if roughness else np.std(z) * np.ones(n_points) * 0.05
        rough_max = max(5.0, float(np.max(rough_arr)))
        interp_rough = interp1d(pts_norm, np.clip(rough_arr / rough_max, 0.0, 1.0), kind="linear")(x_norm)

        # Altitude pitch curve controlled by ALT knob
        base_f_min = f_min_hz * (0.75 + 0.65 * p_alt)
        span_octaves = 1.2 + 2.2 * p_alt
        freq_curve = base_f_min * (2.0 ** (interp_z * span_octaves))

        # Subtle topographic vibrato (faster on rugged ridges)
        lfo_rate = 4.5 + 3.5 * interp_rough * p_rug
        lfo_phase = 2.0 * np.pi * np.cumsum(lfo_rate) / SAMPLE_RATE
        freq_modulated = freq_curve * (1.0 + 0.012 * p_rug * interp_rough * np.sin(lfo_phase))

        # Phase integration
        instantaneous_phase = 2.0 * np.pi * np.cumsum(freq_modulated) / SAMPLE_RATE

        # FM modulation driven by slope & PEND knob
        fm_index = (0.15 + 1.85 * p_pend) * (0.2 + 0.8 * slope_norm)
        fm_mod = fm_index * np.sin(instantaneous_phase * 2.0 + 0.4 * np.sin(instantaneous_phase * 3.0))

        # Multi-harmonic synthesis driven by EXC (excitation) and PEND
        h1 = np.sin(instantaneous_phase + fm_mod)
        h2 = (0.18 + 0.45 * p_exc) * (0.3 + 0.7 * slope_norm) * np.sin(2.0 * instantaneous_phase + 0.5 * fm_mod)
        h3 = (0.08 + 0.35 * p_exc) * (0.2 + 0.8 * interp_rough) * np.sin(3.0 * instantaneous_phase)
        h4 = (0.04 + 0.25 * p_exc * p_pend) * np.sin(4.0 * instantaneous_phase)
        fifth = (0.12 + 0.22 * p_exc) * np.sin(1.4983 * instantaneous_phase)  # Musical fifth (A-E)
        sub = (0.28 + 0.22 * (1.0 - p_alt)) * np.sin(0.5 * instantaneous_phase) * (1.0 - 0.5 * interp_z)

        # Filtered topographic noise / wind texture controlled by RUG knob
        rng = np.random.default_rng(42)
        white = rng.standard_normal(total_samples)
        b_filt, a_filt = signal.butter(2, [180.0 / (SAMPLE_RATE / 2), 2400.0 / (SAMPLE_RATE / 2)], btype="band")
        band_noise = signal.lfilter(b_filt, a_filt, white)
        noise_layer = (0.02 + 0.22 * p_rug) * (0.25 + 0.75 * interp_rough) * band_noise

        # Dynamic amplitude contour from terrain micro-undulations and slope energy
        amp_mod = 0.62 + 0.28 * slope_norm + 0.10 * np.sin(2.0 * np.pi * x_norm * 14.0) * interp_rough

        raw_audio = (h1 + h2 + h3 + h4 + fifth + sub + noise_layer) * amp_mod

        # Soft saturation / excitation drive
        drive = 1.0 + 1.6 * p_exc
        raw_audio = np.tanh(raw_audio * drive)

        # Simple acoustic Comb/Delay reflection for topographic canyon resonance
        delay_samples = int(0.065 * SAMPLE_RATE)
        if total_samples > delay_samples:
            delayed = np.zeros_like(raw_audio)
            delayed[delay_samples:] = raw_audio[:-delay_samples] * (0.18 + 0.22 * p_exc)
            raw_audio = raw_audio + delayed

        # Attack and release envelope to prevent pops
        attack_samples = int(0.04 * SAMPLE_RATE)
        release_samples = int(0.08 * SAMPLE_RATE)
        env = np.ones(total_samples)
        if attack_samples > 0:
            env[:attack_samples] = np.linspace(0, 1, attack_samples) ** 2
        if release_samples > 0:
            env[-release_samples:] = np.linspace(1, 0, release_samples) ** 2

        audio = raw_audio * env
        max_val = np.max(np.abs(audio))
        if max_val > 0:
            audio = audio / max_val * 0.86

    audio_int16 = (audio * 32767).astype(np.int16)
    buf = io.BytesIO()
    wavfile.write(buf, SAMPLE_RATE, audio_int16)
    return buf.getvalue(), wavetable_256

