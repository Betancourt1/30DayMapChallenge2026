# Day 11 — Senses: Sound

**Official challenge date:** November 11, 2026 (`2026-11-11`).  
**Official theme:** Senses: Sound — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Concept:** Topographic Soundscapes · Sonificación del Relieve Terrestre.

Traducción directa de la geomorfología y perfiles de elevación de la corteza terrestre en ondas sonoras físicas, espectros armónicos y síntesis acústica en tiempo real. La superficie del planeta tratada como un osciloscopio cartográfico continuo.

---

## 1. Fundamento Matemático y Acústico

Cualquier transecto o trayectoria continua trazada sobre la Tierra define una función de elevación $z(x)$. Al recorrerla a velocidad constante, el espacio se transpone al dominio temporal $t$, generando una señal acústica audible:

1. **Frecuencia Fundamental y Tono ($f(t)$):**
   Mapeo exponencial de altitud a frecuencia en el rango auditivo humano:
   $$f(t) = f_{\min} \cdot \left(\frac{f_{\max}}{f_{\min}}\right)^{\frac{z(t) - z_{\min}}{z_{\max} - z_{\min}}}$$
   Donde las fosas y valles profundos resuenan en bajos profundos ($110\text{–}130\text{ Hz}$, octavas 2–3) y las cumbres nevadas cantan en agudos cristalinos ($700\text{–}880\text{ Hz}$, octavas 5–6).

2. **Timbre y Aspereza por Gradiente de Pendiente ($|\nabla z|$):**
   La inclinación local $|\frac{dz}{dx}|$ modula la distorsión armónica y sobretonos metálicos mediante modulación en frecuencia (FM):
   $$y(t) = \sin\Big(\phi(t) + I_{\text{FM}}(t) \cdot \sin(2.5\,\phi(t))\Big) + \alpha(t)\sin(2\,\phi(t))$$
   Valles planos suenan como tonos puros o flautas; acantilados y paredes verticales introducen riqueza tímbrica, armónicos impares y aspereza auditiva.

3. **Espectro de Potencia Espacial (FFT) y Entropía Armónica:**
   $$\text{FFT}\{z(x)\} \longrightarrow \text{PSD}(\xi)$$
   - **Centroide tímbrico:** $\bar{\xi} = \frac{\sum \xi \cdot \text{PSD}(\xi)}{\sum \text{PSD}(\xi)}$ (ciclos por kilómetro).
   - **Entropía armónica / Spectral Flatness:** Mide si el relieve se comporta como una onda senoidal suave ($\to 0$) o como ruido fractal rugoso ($\to 1$).

---

## 2. Componentes del Backend (`day11/backend/` y `day11/server.py`)

### 2.1. Motor de Muestreo de Elevación (`elevation_sampler.py`)
- Decodificación en tiempo real de teselas RGB de elevación (*Terrarium Global Elevation Model*, AWS Open Data) mediante interpolación bilineal continua:
  $$\text{altitud (m)} = (R \cdot 256 + G + B / 256) - 32768$$
- Muestreo geodésico a lo largo de cualquier lista de coordenadas `[[lon, lat], ...]`.
- Cálculo del vector de pendientes en grados y rugosidad local ($TRI$).

### 2.2. Motor de Síntesis y Métricas Acústicas (`sound_synthesizer.py`)
- `compute_acoustic_metrics(...)`: cálculo de frecuencias audibles, notas MIDI (e.g. fundamental y de cumbre), centroide espectral y entropía.
- `synthesize_audio(...)`: genera audio PCM WAV a 44.1 kHz (16-bit) y exporta un array normalizado de 256 puntos (*wavetable*) del relieve.

### 2.3. Servidor Web + API REST (`server.py` y `frontend/`)
Servidor HTTP multi-hilo en el puerto 8080 que sirve la estación interactiva **`topo synth — topographic synthesizer`** y los endpoints REST:
- `GET /`: Interfaz interactiva **topo synth** con mapa topográfico global (sombreado analítico + curvas de nivel en tiempo real desde teselas Terrarium DEM), herramientas de navegación/zoom y dibujo de trayectorias libres o polilíneas, perfil de elevación, oscilograma (`WAVEFORM`), espectrograma STFT (`SPECTROGRAM`), sintetizador de 5 perillas (`ALT`, `PEND`, `RUG`, `SPD`, `EXC`) y reproductor/exportador WAV a 48 kHz.
- `GET /api/presets`: lista de rutas precargadas (Guadalajara - Bosque La Primavera, El Teide, Gran Cañón, Monte Fuji, Pirineos Ordesa, Popocatépetl, Matterhorn).
- `POST /api/sonify`: procesa cualquier lista de coordenadas en cualquier nivel de zoom del mundo y entrega el perfil, telemetría y audio WAV a 48 kHz en Base64.
- `GET /api/tile/{z}/{x}/{y}.png`: proxy y caché local de teselas de elevación Terrarium RGB.

---

## 3. Cartografía Estática de Publicación (`day11/output/`)

- `output/day11-topographic-sound.png` (y `.svg`): Lámina editorial de alta resolución (300 DPI) con el oscilograma del Teide, el perfil de gradiente de pendiente, el espectro de potencia espacial FFT y la ficha técnica de telemetría acústica.

---

## 4. Instrucciones de Ejecución

Iniciar el servidor API puro:

```bash
uv run python day11/server.py --port 8080
```

Generar la figura cartográfica:

```bash
uv run python day11/map.py --check
uv run python day11/map.py
```

Comprobación de preparación de datos:

```bash
uv run python day11/prepare_data.py --help
uv run python day11/prepare_data.py
```

---

## 5. Fuentes y Atribución

- **Terrarium Elevation Data:** Mapzen / AWS Open Data Elevation Tiles (cobertura global continua de elevación).
- **Algoritmo de Sonificación:** Implementación propia en Python (`numpy`, `scipy`).
