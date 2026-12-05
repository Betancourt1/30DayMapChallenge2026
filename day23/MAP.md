# Day 23 — Olor: Dónde huele más a petricor en México

**Fecha:** 23 de noviembre de 2026 (`2026-11-23`).  
**Tema oficial del calendario:** `Senses: Taste` *(nota: el tema oficial de `Senses: Smell` correspondía al Día 19; esta entrega se publicó para el Día 23 sobre olor/petricor).*  
**Salida final:** [`output/day23-mexico-petricor.png`](output/day23-mexico-petricor.png)

## Concepto y definición del índice

El petricor —el aroma a tierra mojada dominado por geosmina y aceites vegetales— no coincide simplemente con los lugares donde más llueve. Siguiendo la física de dispersión de aerosoles por impacto de gotas en suelos porosos (Bear & Thomas, 1964; Joung & Buie, *Nature Communications*, 2015), se calculó un **proxy meteorológico diario** sobre México para el periodo continuo **2021–2025** (1,826 días):

Un día *t* cuenta como evento favorable de petricor en una celda cuando se cumplen simultáneamente:

1. **Racha seca previa:** al menos **4 días consecutivos secos** (`precip < 1.0 mm/día`) inmediatamente anteriores.
2. **Lluvia ligera a moderada:** precipitación diaria entre **1.0 y 20.0 mm** (los aguaceros torrenciales inundan el suelo y suprimen la generación de aerosoles).
3. **Superficie cálida / lluvia líquida:** temperatura máxima diaria **`tmax ≥ 12.0 °C`**.

### Robustez y contraste con la lluvia total

- Correlación espacial en México (704 celdas CPC) frente a variantes de umbral:
  - Racha seca ≥ 3 días: `r = 0.958`
  - Racha seca ≥ 5 días: `r = 0.971`
  - Sin tope superior de lluvia: `r = 0.979`
- Correlación frente a la **precipitación total anual**: **`r = 0.293`** (confirma que el patrón mide intermitencia seco → lluvia, no volumen total de lluvia).

## Fuentes y procedencia

1. **NOAA PSL — CPC Global Unified Gauge-Based Analysis of Daily Precipitation (0.5° × 0.5°)**  
   - Archivos: `precip.2021.nc` – `precip.2025.nc`  
   - URL base: <https://downloads.psl.noaa.gov/Datasets/cpc_global_precip/>
2. **NOAA PSL — CPC Global Unified Temperature (0.5° × 0.5°)**  
   - Archivos: `tmax.2021.nc` – `tmax.2025.nc`  
   - URL base: <https://downloads.psl.noaa.gov/Datasets/cpc_global_temp/>
3. **Natural Earth 1:10m Cultural Vectors**  
   - Estados y fronteras: `ne_10m_admin_1_states_provinces.zip`  
   - Ciudades pobladas: `ne_10m_populated_places.zip`  
   - URL base: <https://naturalearth.s3.amazonaws.com/10m_cultural/>

## Proyección y diseño

- **CRS:** `EPSG:6372` (Mexico ITRF2008 / Lambert Conformal Conic).
- **Simbología:** rejilla NOAA CPC 0.5° remuestreada a una **malla métrica de 20×20 km** sobre México, clasificada en **6 bandas discretas a pasos de 3 días** (`3–6`, `6–9`, `9–12`, `12–15`, `15–18`, `18–21 días/año`), sin contorno entre celdas.
- **Composición:** mapa a lienzo completo (*full-bleed*, 3456×2304 px) con todos los elementos no simbólicos estrictamente en blanco y negro, ciudades clave etiquetadas, leyenda escalonada y anotaciones editoriales que contrastan la vertiente del Golfo/Noreste con el monzón concentrado del Occidente/Pacífico.

## Limitaciones

- Es un **proxy meteorológico**, no una medición directa de geosmina ni de percepción olfativa humana.
- No incorpora textura de suelo, impermeabilización urbana ni vientos locales.
- La resolución nativa de NOAA CPC es 0.5° (~50 km), por lo que microclimas serranos estrechos se suavizan.

## Reproducción

```sh
# 1. Procesar los NetCDF diarios (2021–2025) y generar el dataset en day23/data/processed/
uv run python day23/build_dataset.py

# 2. Verificar entradas y renderizar el mapa final
uv run python day23/map.py --check
uv run python day23/map.py
```
