# Day 01 — Points

**Fecha del reto:** 2026-11-01.  
**Diseño elegido:** 05, sin contorno territorial.  
**Título:** Bibliotecas públicas registradas en México.

## Código

`map.py` conserva únicamente el diseño elegido. Genera HTML/SVG autocontenido,
sin dependencias externas, red, capa base ni variantes.

- Un punto de tamaño uniforme por registro cartografiable.
- Coordenadas coincidentes intactas; no se agregan ni desplazan.
- Fondo gris muy claro (`oklch(0.98 0 0)`) y puntos oscuros, sin límites,
  retícula ni ampliaciones.
- Tipografía monoespaciada del sistema en todo el mapa, sin fuentes remotas.
- Título, leyenda, fuente, fechas y recuentos. Se eliminó el último renglón de
  advertencia visual por decisión del usuario; las limitaciones siguen vigentes
  y se documentan abajo.
- Lambert cónica conforme esférica: paralelos 17.5°/29.5°, origen 24° N / 102° O.
  Encuadre: −119.5 a −85.5 de longitud, 13.7 a 33.8 de latitud.

No se conservan HTML generados en el proyecto. Al ejecutarlo explícitamente,
el código escribe `output/day01-bibliotecas.html`.

Imagen guardada por solicitud del usuario: [`bibliotecas.png`](bibliotecas.png),
2480 × 1675 px. Exportada con Chrome a escala 2× y recortada al mapa, sin marco
ni sombra exterior. El HTML intermedio no se conserva.

## Uso

```sh
# Reconstrucción offline del dataset desde la caché original verificada.
uv run --locked python day01/build_dataset.py

# Generar el mapa elegido desde data/processed; no necesita caché raw ni base.
uv run --locked python day01/map.py

# Solo estructura/procedencia del CSV original; no renderiza.
uv run --locked python day01/map.py --check

# Si falta la fuente original: descarga explícita.
uv run --locked python day01/prepare_data.py --download --source libraries

uv run --locked python -m unittest discover -s tests -v
```

Los paths por defecto son relativos a `day01`. El renderer verifica los hashes
de los cuatro archivos de datos, el recuento y la identidad/geometría de los
puntos antes de escribir. Un error no reemplaza una exportación anterior válida.
La preparación y el significado de los campos están en [DATASET.md](DATASET.md).

## Fuente y límites

Fuente: Secretaría de Cultura, Sistema de Información Cultural / Red Nacional
de Bibliotecas Públicas (SIC/RNBP).

- [Página de descarga](https://sic.cultura.gob.mx/datos.php?table=rnbp).
- [CSV original](https://sic.cultura.gob.mx/opendata/d/0_rnbp_directorio.csv).
- Original y procedencia: `data/raw/`, ignorados por Git; respaldar por separado.
- Derivados y manifiesto: `data/processed/`, conservados e intactos.

Este directorio no es un censo de todas las bibliotecas ni prueba de operación
actual. Las modificaciones de registros de 2022–2023 no verifican su estado en
2026. No se infiere acceso, demanda o capacidad de los puntos o sus vacíos.

El supuesto WGS84 de la fuente y la licencia específica de reutilización SIC
**siguen sin confirmar**. Ocultar la advertencia en el mapa no los valida.
También siguen pendientes la verificación de las sedes, los 12 registros sin
coordenadas válidas y los 25 grupos con coordenadas compartidas.

Contrato: [SPEC.md](SPEC.md). No hay restricción especial adicional para Points.
