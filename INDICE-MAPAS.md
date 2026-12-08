# 30DayMapChallenge 2026 · Índice de mapas

Cada proyecto vive en la carpeta de su día de noviembre. Usa este índice para abrir directamente los mapas y entregables de cada día.

| Día | Proyecto | Dónde abrirlo |
| --- | --- | --- |
| 01 · Points | Bibliotecas públicas de México | [Mapa](day01/bibliotecas.png) · [metodología](day01/MAP.md) · [dataset](day01/DATASET.md) |
| 02 · Lines | Viajes de MiBici por hora, septiembre de 2026 | [Código, instrucciones y datos](day02/mibici-septiembre/). [Video original de Codex](day02/mibici-septiembre/video_viajes_por_hora.mp4), conservado solo localmente por tamaño. [HTML de Kepler.gl](day02/mibici-septiembre/mapa_viajes.html) regenerado localmente a partir de los datos agregados; no es el HTML original. |
| 03 · Polygons | Expansión urbana | [Chihuahua](day03/output/day03-chihuahua-expansion.png) · [CDMX](day03/output/day03-cdmx.png) · [GDL](day03/output/day03-gdl.png) · [Torreón](day03/output/day03-torreon.png) · [comparador HTML](day03/output/day03-expansion-urbana.html) |
| 05 · Sight | Estrellas visibles en Guadalajara, Monterrey y CDMX | [Comparación](day05/cielo_2014_por_celda/resultados/comparacion.png) · [proyecto por celda](day05/cielo_2014_por_celda/) |
| 09 · Urban–rural | Campo, ciudad y agua | [Mapa](day09/campo_ciudad_agua/outputs/campo_ciudad_agua.png) · [proyecto](day09/campo_ciudad_agua/) |
| 10 · Prompting only | El silencio de los tokens | [Mapa](day10/output/fig01_mapa_lri_global.png) · [metodología](day10/MAP.md) |
| 11 · Sound | Topo synth | [Sitio guardado v3](day11/sites/topo-synth-work-v3/dist/index.html) · [salidas estáticas](day11/output/) · [sitio publicado](https://sonidomap.fbetancourt.work/) |
| 12 · Power | Invisibilidad | [Mapa de países](day12/output/day12-world-invisibility-countries.png) · [variantes](day12/output/) |
| 13 · Interactions | Flujos de residuos | [Mapa](day13/output/day13-all-waste-flows.png) · [animación](day13/output/day13-all-waste-flows.gif) |
| 17 · Light & dark | Pérdida de arbolado en el área metropolitana de Monterrey | [Atlas HTML](day17/arbolado-monterrey/Atlas_de_arbolado.html) · [PNG recuperado](day17/arbolado-monterrey/Perdida_de_arbolado.png) · [conversación de Work](https://chatgpt.com/c/6afd1014-85ec-83e8-8e8a-6912a070f82a). No se encontró el script original que procesó los datos. |
| 18 · NULL | Vacíos de salidas Tor | [Mapa](day18/output/day18-tor-exit-voids.png) · [comparación](day18/output/day18-tor-visible-vs-null.png) |
| 19 · Smell | El olor del agua | [PNG original](day19/mapa-mal-olor.png) · [script original](day19/mapa.py) · [notas para reproducir en Mac](day19/IMPORTACION.md) |
| 20 · Hexagons | Restricciones en anuncios de renta | [Mapa](day20/output/day20-01-indice-restricciones.png) · [desgloses](day20/output/) |
| 22 · Projections | Equicosto | [Proyecciones](day22/output/day22-projections.png) · [mapas por ciudad](day22/output/) |
| 23 · Taste | Petricor | [Mapa](day23/output/day23-mexico-petricor.png) |
| 24 · Network | Motivos urbanos | [Mapa](day24/output/day24-mexico-urban-motifs.png) |
| 25 · Is this a map? | La ciudad en alquiler | [Sitio guardado v32](day25/la-ciudad-en-alquiler/web/dist/index.html) · [modelo de NetLogo 7](day25/la-ciudad-en-alquiler/La_ciudad_en_alquiler.nlogox) · [sitio publicado](https://rentas.fbetancourt.work/) |
| 26 · Water | Conflictos por el agua en México | [Mapa](day26/output/day26-mexico-water-conflicts.png) |

Para el simulador web del día 25, sirve la carpeta `dist` en lugar de abrir el HTML como archivo directo, ya que importa módulos JavaScript:

```sh
python3 -m http.server 8025 --bind 127.0.0.1 --directory day25/la-ciudad-en-alquiler/web/dist
```

Después abre [localhost:8025](http://127.0.0.1:8025/). Detén el servidor con Ctrl+C. El mapa del día 11 también se puede servir del mismo modo con su propio directorio.

## De dónde salió lo importado

- **Descargas y recuperación:** se conservaron las versiones finales de los días 02, 03, 05 (`cielo_2014_por_celda`), 09 (`campo_ciudad_agua`) y 19.
- **ChatGPT Work:** [Bibliotecas](https://chatgpt.com/c/6a9d9efa-d33c-83e8-96d3-3bd0421b24e8), [Cielo](https://chatgpt.com/c/6aed56e7-a988-83e8-8b9f-b4538b8ea11d), [Campo, ciudad y agua](https://chatgpt.com/c/6af2a158-940c-83e8-8c9d-767e6fec415d), [Topo synth](https://chatgpt.com/c/6af5cdfc-5f54-83e8-bae5-c55bc059415e), [Arbolado](https://chatgpt.com/c/6afd1014-85ec-83e8-8e8a-6912a070f82a) y [La ciudad en alquiler](https://chatgpt.com/c/6b08797c-52f4-83e8-b2bc-ef3148c406f8).

Los insumos crudos pesados o sensibles se conservan solo localmente y permanecen excluidos de Git mediante `.gitignore`.
