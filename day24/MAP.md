# Day 24 — Network: Motifs urbanos de México

**Fecha:** 24 de noviembre de 2026 (`2026-11-24`).  
**Tema oficial del calendario:** `Network` — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Salida final:** [`output/day24-mexico-urban-motifs.png`](output/day24-mexico-urban-motifs.png)

## Concepto y hallazgos matemáticos

En lugar de dibujar una red vial sin estructura, este mapa compara la **huella topológica exacta** de **6 ciudades mexicanas completas** mediante el censo de todos los **subgrafos inducidos conexos de 3 y 4 nodos (*graphlets*)** sobre la componente conexa mayor de su red vial (`network_type="drive"` simplificada a intersecciones topológicas y construida con `city2graph.segments_to_graph` en `EPSG:6372`):

- **3 nodos (2 *graphlets*):** $P_3$ (camino abierto) y $K_3$ (triángulo).
- **4 nodos (6 *graphlets*):** $P_4$ (camino), $K_{1,3}$ (estrella / *claw*), $C_4$ (ciclo de 4 / cuadra), `paw` ($K_3 + e$), `diamond` ($K_4 - e$) y $K_4$ (clique de 4).

### Resumen cuantitativo exacto (399,272 *graphlets* de 3 nodos y 980,013 de 4 nodos)

| Ciudad | Nodos (LCC) | Aristas | $K_3$ | $C_4$ | `paw` | `diamond` | $K_4$ | Razón $C_4/\text{paw}$ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Mérida** | 38,091 | 58,550 | 1,315 (0.99%) | 10,907 (3.21%) | 5,081 (1.50%) | 55 (0.016%) | **1** | **2.15** |
| **Cancún** | 24,021 | 34,454 | 711 (0.96%) | 5,341 (2.94%) | 2,516 (1.39%) | 45 (0.025%) | 0 | **2.12** |
| **Puebla** | 41,828 | 58,115 | 1,464 (1.20%) | 6,913 (2.31%) | 5,744 (1.92%) | 69 (0.023%) | 0 | **1.20** |
| **Oaxaca de Juárez** | 9,176 | 12,675 | 274 (1.05%) | 1,255 (2.00%) | 1,070 (1.71%) | 6 (0.010%) | 0 | **1.17** |
| **Zacatecas** | 8,193 | 11,977 | 510 (2.04%) | 1,513 (2.57%) | 1,902 (3.24%) | 26 (0.044%) | 0 | **0.80** |
| **Guanajuato** | 8,196 | 10,378 | 461 (2.45%) | 648 (1.68%) | 1,608 (4.17%) | 17 (0.044%) | 0 | **0.40** |

### Principales hallazgos
1. **Inversión topológica (bipartito vs. triangular):** Una retícula ortogonal perfecta es un grafo bipartito (prohíbe ciclos impares). Las ciudades de llanura planificadas (**Mérida**, **Cancún**) tienen más del doble de ciclos $C_4$ que de `paw`; en cambio, las ciudades mineras de cañada (**Guanajuato**, **Zacatecas**) invierten la proporción y triplican los subgrafos con triángulos ($K_3$, `paw`, `diamond`).
2. **Cuasi-planaridad empírica:** En casi un millón de *graphlets* inducidos de 4 nodos a lo largo de 6 ciudades completas, solo aparece **un único $K_4$** (en Mérida).
3. **Verificación exacta:** En todas las ciudades se verificaron al entero las identidades combinatorias $\sum_v \binom{d_v}{2} = |P_3| + 3|K_3|$ y $\sum_v \binom{d_v}{3} = |K_{1,3}| + |\text{paw}| + 2|\text{diamond}| + 4|K_4|$.

## Fuentes, procedencia y reproducción

- **Datos:** OpenStreetMap (`© OpenStreetMap contributors (ODbL)`) vía `osmnx` y `city2graph` (`v1.1.0`), proyectados a `EPSG:6372` (Mexico ITRF2008 / LCC).
- **Caché local:** `day24/data/raw/graphs/<ciudad>/` (ignorado por Git; incluye `nodes.parquet`, `edges.parquet`, `boundary.parquet` y `metadata.json` con fecha UTC de descarga).
- **Resultados procesados:** `day24/data/processed/motifs_summary.json` y `day24/data/processed/motifs/`.
- **Referencias:** Milo et al. (2002), Artzy-Randrup et al. (2004), Barthelemy & Boeing (2024).

```sh
# 1. Descargar y almacenar los 6 grafos completos con city2graph
uv run python day24/build_graphs.py

# 2. Calcular censo exacto de graphlets de 3 y 4 nodos (global, por nodo y por arista)
uv run python day24/compute_motifs.py

# 3. Renderizar el mapa final
uv run python day24/map.py
```
