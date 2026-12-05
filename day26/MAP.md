# Day 26 — Water: Conflictos por el agua en México

**Fecha:** 26 de noviembre de 2026 (`2026-11-26`).  
**Tema oficial del calendario:** `Water` — [2026 theme calendar](https://30daymapchallenge.com/2026/).  
**Salida final:** [`output/day26-mexico-water-conflicts.png`](output/day26-mexico-water-conflicts.png)

## Concepto y hallazgo principal

Mapa nacional de las **138 ubicaciones geolocalizadas de extractivismo hídrico** (137 proyectos únicos) documentadas en México por el **Observatorio de Conflictos Socioambientales (OCSA, Universidad Iberoamericana)**, reclasificadas por **tipo de conflicto / disputa** a partir de las afectaciones y demandas documentadas en cada ficha de proyecto (`/api/project/{id}/`), y cruzadas espacialmente con los **653 acuíferos oficiales de CONAGUA** (Disponibilidad Media Anual, DOF noviembre 2023).

El cruce muestra dos geografías diferenciadas del conflicto hídrico:

- **59% de los conflictos (82 de 138)** ocurren sobre **acuíferos en déficit** (`DMA < 0`), pese a que esos 286 acuíferos cubren el 40.7% del territorio. Predominan el **despojo por trasvase (71% en déficit)**, la **sobreexplotación y acaparamiento (65%)** y la **contaminación y aguas residuales (62%)**.
- En contraste, **64% de los conflictos por desplazamiento y alteración de ríos (18 de 28)** se ubican sobre **acuíferos con disponibilidad positiva** en las sierras húmedas del sur, Golfo y Pacífico (Oaxaca, Veracruz, Guerrero, Chiapas, Sinaloa), donde la disputa es por territorio y ríos vivos.

### Distribución por tipo de conflicto

| Tipo de conflicto | Ubicaciones | En acuífero en déficit | % en déficit |
|---|---:|---:|---:|
| Sobreexplotación y acaparamiento *(extracción industrial, pozos, golf y presas locales)* | 65 | 42 | 64.6% |
| Desplazamiento y alteración de ríos *(hidroeléctricas, inundación y desvío de cauces)* | 28 | 10 | 35.7% |
| Despojo por trasvase *(acueductos que llevan agua a otra cuenca o ciudad)* | 24 | 17 | 70.8% |
| Contaminación y aguas residuales *(descargas tóxicas, aguas negras, drenaje y salmuera)* | 21 | 13 | 61.9% |
| **Total** | **138** | **82** | **59.4%** |

Base de clasificación auditable registrada por proyecto en `data/processed/water_conflicts.geojson`: **70** ubicaciones clasificadas directamente a partir de menciones de afectaciones/demandas del OCSA y **68** por respaldo determinista del tipo de proyecto cuando la ficha no contiene texto de afectación específico.

## Fuentes y procedencia

1. **Observatorio de Conflictos Socioambientales (OCSA — Universidad Iberoamericana)**  
   - API pública: <https://apiocsa.yeeko.org/api/project_location/>, <https://apiocsa.yeeko.org/api/catalogs/all/> y `/api/project/{id}/` (137 fichas detalladas).  
   - Archivos crudos: `data/raw/ocsa_project_location.geojson`, `data/raw/ocsa_catalogs.json`, `data/raw/ocsa_water_projects_detail.json`
2. **CONAGUA — Gerencia de Aguas Subterráneas (SIGAGIS)**  
   - Polígonos oficiales de los 653 acuíferos de México y su Disponibilidad Media Anual (DOF noviembre 2023).  
   - URL: <https://sigagis.conagua.gob.mx/gas1/sections/docs/c_acuiferos_09112023.zip>
3. **Natural Earth 1:10m Cultural Vectors**  
   - Estados y fronteras: `data/raw/ne_10m_admin_1_states_provinces.zip`

Los hashes SHA-256 de las instantáneas crudas y las estadísticas verificadas quedan registrados en `data/processed/summary.json`.

## Limitaciones

- El OCSA documenta conflictos visibles en prensa nacional y seguimiento académico; no es un censo exhaustivo de conflictos locales sin cobertura mediática.
- Muchos conflictos hídricos son multidimensionales (p. ej. una presa puede implicar trasvase y desplazamiento a la vez); aquí se asigna la **disputa primaria** mediante reglas explícitas y reproducibles en `build_dataset.py`.
- La disponibilidad de CONAGUA refleja el balance subterráneo por acuífero (DOF nov 2023), no la disponibilidad superficial ni la contaminación química.

## Reproducción

```sh
# 1. Construir el dataset procesado (clasificación de conflicto + cruce con CONAGUA)
uv run python day26/build_dataset.py

# 2. Verificar entradas y renderizar el mapa final
uv run python day26/map.py --check
uv run python day26/map.py
```
