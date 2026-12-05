# 30DayMapChallenge 2026 · Índice de mapas

Los proyectos están en su día de noviembre. Los `MAP.md` y `day.json` originales se conservan: a veces describen una idea inicial distinta del mapa resultante. Para ver lo que sí tiene un archivo, usa este índice.

| Día | Proyecto | Dónde abrirlo |
| --- | --- | --- |
| 01 · Points | Bibliotecas públicas de México | [Mapa del repo](day01/bibliotecas.png) · [paquete de Work con mapa, datos y extractor](day01/versiones-importadas/bibliotecas-work/) |
| 02 · Lines | Viajes de MiBici por hora, septiembre de 2026 | [Código, instrucciones y datos](day02/mibici-septiembre/). Video original de Codex (`day02/mibici-septiembre/video_viajes_por_hora.mp4`, conservado solo localmente por tamaño). No se recuperó el HTML. |
| 03 · Polygons | Expansión urbana | [Chihuahua](day03/output/day03-chihuahua-expansion.png) · [comparador HTML](day03/output/day03-expansion-urbana.html) · [extracción de rentas y otros datos conservados aparte](day03/day03/diccionario_datos.md) |
| 05 · Sight | Estrellas visibles en Guadalajara, Monterrey y CDMX | [Versión por celda](day05/cielo_2014_por_celda/resultados/comparacion.png) · [revisión visual anterior](day05/cielo_tres_ciudades/) · [primer ZIP](day05/versiones-importadas/cielo-primera-edicion/) |
| 09 · Urban–rural | Campo, ciudad y agua | [Mapa del repo](day09/campo_ciudad_agua/outputs/campo_ciudad_agua.png) · [versión completa de Work descargada en ZIP](day09/versiones-importadas/campo-ciudad-agua/campo_ciudad_agua/) |
| 10 · Prompting only | El silencio de los tokens | [Mapa](day10/output/el_silencio_de_los_tokens.png) · [metodología](day10/README.md) |
| 11 · Sound | Topo synth | [Sitio guardado v3](day11/sites/topo-synth-work-v3/dist/index.html) · [versión local anterior](day11/sites/topo-synth/) · [sitio publicado](https://sonidomap.fbetancourt.work/) |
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

- **Descargas:** `30-day-map-challenge.zip` (días 02, 03 y 19), `day03.zip` (idéntico a archivos ya presentes, sin duplicar), los tres paquetes de cielo del día 05 y el paquete de Campo, ciudad y agua del día 09. La versión del día 09 tenía cinco archivos distintos; se guardó por separado y con sus dependencias originales para que funcione por sí sola.
- **ChatGPT Work:** [Bibliotecas](https://chatgpt.com/c/6a9d9efa-d33c-83e8-96d3-3bd0421b24e8), [Cielo](https://chatgpt.com/c/6aed56e7-a988-83e8-8b9f-b4538b8ea11d), [Campo, ciudad y agua](https://chatgpt.com/c/6af2a158-940c-83e8-8c9d-767e6fec415d), [Topo synth](https://chatgpt.com/c/6af5cdfc-5f54-83e8-bae5-c55bc059415e), [Arbolado](https://chatgpt.com/c/6afd1014-85ec-83e8-8e8a-6912a070f82a) y [La ciudad en alquiler](https://chatgpt.com/c/6b08797c-52f4-83e8-b2bc-ef3148c406f8).
- **Sólo ideas, no entregables recuperados:** [Utopía caminable, día 08](https://chatgpt.com/c/6af143d9-3784-83e8-968c-681b916c1177) y [centros de datos entre lo urbano y lo rural, alternativa para el día 09](https://chatgpt.com/c/6af20af2-d528-83e8-b341-cde6c3f40d16).

El [registro de importación](IMPORTACIONES-MAPAS.json) indica el origen y SHA-256 de los archivos comparados e incorporados. No se publicaron archivos ni se sustituyeron mapas previos. Los ZIP originales siguen en Descargas. Antes de compartir datos crudos, en especial HTML de anuncios y registros con coordenadas, revisa licencias y privacidad. Parte de esos insumos se conserva sólo localmente (excluidos de Git).
