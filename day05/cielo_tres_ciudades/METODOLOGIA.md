# Metodología y alcance

## Pregunta y unidad espacial

¿Qué fracción de los objetos estelares del catálogo, observables bajo una referencia oscura en la parte alta del cielo, supera el umbral visual estimado desde cada celda de una región urbana?

Se usan tres ventanas cuadradas de 80 km de lado, con coordenadas de centro aproximadas declaradas en config.json. Cada cuadrícula está proyectada en su zona UTM WGS84, 13N para Guadalajara y 14N para Monterrey y Ciudad de México. La celda de trabajo es de 1 km. Las celdas del atlas original son de 30 segundos de arco, aproximadamente 0.84–0.93 km en estas latitudes. El remuestreo usa vecino más cercano. Una cuadrícula métrica uniforme facilita comparar áreas iguales.

## Brillo del cielo

El atlas aporta la componente artificial cenital A en mcd/m². Se agrega un fondo natural B0 = 0.174 mcd/m², siguiendo la referencia adoptada por Falchi. El brillo total B y su equivalente fotométrico μ se calculan así.

```text
B = A + B0
μ = 22 − 2.5 log10(B / 0.174)
```

μ se expresa en mag/arcsec². El cero elegido reproduce exactamente la equivalencia de referencia usada por el atlas. Se excluyen valores nodata, no finitos y negativos. El valor cero de A es un dato válido de ausencia de componente artificial.

## Umbral visual

Se implementa la relación Schaefer/Knoll presentada como ecuación 1 por Birriel et al. (2014).

```text
m_lim = 7.93 − 5 log10(10^(4.316 − μ/5) + 1)
```

La relación aproxima un umbral de visión a simple vista bajo supuestos de adaptación y observador. A B0 corresponde aproximadamente m_lim = 6.62. Esta versión utiliza esa fórmula explícita y trazable. El modelo de Crumey, mencionado durante la exploración, es una alternativa de mayor desarrollo que no está implementada aquí. La diferencia entre modelos constituye una fuente adicional de incertidumbre.

## Selección de estrellas y extinción

Se usa Yale BSC5 mediante un espejo JSON. Su versión abreviada contiene 9,096 entradas con posición J2000 y magnitud V. Se selecciona V ≤ 6.5 para trabajar en el rango brillante del catálogo. Ese corte se aplica idénticamente al numerador y al denominador. El resultado se refiere a la población seleccionada del catálogo. El BSC original usa criterios de selección históricos que no garantizan una selección perfecta por V en el límite.

Astropy transforma las coordenadas al sistema horizontal del centro de cada ciudad. Se usa presión cero para omitir refracción. Se incluyen únicamente objetos con altura h ≥ 60°. Se añade a su magnitud una extinción atmosférica aproximada, común para las tres ciudades.

```text
X = sec(z) = 1 / sin(h)
m_obs = V + k X
k = 0.15 mag por masa de aire
```

A estas alturas, X queda entre 1 y aproximadamente 1.155. k es un escenario de comparación y puede modificarse. Las altitudes terrestres aproximadas se usan para la posición del observador, sin inferir a partir de ellas la transparencia atmosférica. El modelo omite movimiento propio y variabilidad estelar, aceptables como simplificación cartográfica a esta escala aunque relevantes en casos individuales próximos al umbral.

## Porcentaje

Para cada ciudad c se genera la lista de magnitudes observadas de los objetos elegibles S_c. Todas las celdas de esa ventana usan la misma muestra geométrica calculada en su centro. La fecha es 2026-11-06T04:00:00 UTC. El movimiento aparente de los astros se calcula para esa fecha. La Luna se excluye del brillo por construcción del escenario.

```text
N_oscuro(c) = suma sobre s en S_c de [m_obs(s) ≤ m_lim(B0)]
N_visible(x) = suma sobre s en S_c de [m_obs(s) ≤ m_lim(A(x) + B0)]
P(x) = 100 N_visible(x) / N_oscuro(c)
```

La fórmula del código recibe A y B0 por separado. Para la referencia oscura se pasa A = 0. Las listas se ordenan y `numpy.searchsorted(..., side="right")` incluye estrellas exactamente sobre el umbral. Un denominador nulo detiene la ejecución. Los valores ausentes conservan NaN y quedan fuera del resumen.

100 % significa que todos los objetos de la referencia elegida pasan el umbral. El universo de referencia se restringe al catálogo, la fecha y el casquete celeste seleccionado. Los denominadores de las tres ciudades pueden diferir debido a su latitud y longitud. Las diferencias entre ciudades combinan iluminación local y composición de ese cielo de referencia.

## Sensibilidad

Se repite el cálculo desplazando los umbrales visuales en −0.3 y +0.3 magnitudes, tanto en la celda como en la referencia oscura. Se guardan sus medianas separadas en el CSV. Estos dos escenarios muestran sensibilidad al observador. No constituyen intervalos de confianza, ni cubren todos los errores del atlas, de la atmósfera y del catálogo. Tampoco tienen por qué ordenar los porcentajes de forma monótona porque cambia también el denominador.

## Límites de interpretación

El brillo artificial procede de seis meses de VIIRS de 2014 y de un modelo de propagación atmosférica publicado en 2016. Las capas no describen el alumbrado de 2026. La fecha astronómica de 2026 solo fija las posiciones aparentes usadas en el conteo.

El atlas estima brillo en el cenit. Se aproxima ese brillo como uniforme dentro de un casquete de 30° de radio alrededor del cenit. El corte de altura reduce el error direccional, pero no lo elimina. Las estrellas próximas al horizonte quedan fuera de la pregunta cuantificada.

La geometría se mantiene constante dentro de cada ventana. En una región de 80 km algunas estrellas cercanas al corte de 60° pueden entrar o salir de la muestra real según el punto de observación. Esto requiere recalcular AltAz por celda si se busca más precisión.

Se supone cielo despejado, adaptación a la oscuridad y ausencia de luz lunar y deslumbramiento directo. No se modelan edificios, árboles, cerros que obstruyen la vista, luces inmediatas, aerosoles específicos del día ni diferencias individuales de agudeza visual. El atlas original considera curvatura terrestre y altitud del terreno, pero omite el apantallamiento montañoso de la propagación. Esto es especialmente pertinente para Monterrey.

Los registros del catálogo pueden representar componentes de sistemas múltiples que el ojo no separa. Por ello, el conteo se interpreta como objetos catalogados potencialmente visibles y el porcentaje es un indicador aproximado. La completitud y las magnitudes también introducen incertidumbre.

Las ventanas incluyen áreas rurales de distinta configuración. La mediana de una ventana depende de ese recorte. No debe usarse para ordenar la experiencia de la población sin incorporar límites urbanos y ponderaciones demográficas.

## Validación incluida

`verificar.py` comprueba la conversión del fondo natural, la disminución del umbral con brillo creciente, la inclusión del umbral exacto, el mantenimiento de nodata, el caso de 100 % oscuro y el rechazo de referencias vacías. La ejecución real verifica cobertura y porcentajes ≤ 100. El manifiesto registra configuración, proyección, transformación afín y huellas SHA-256 de los insumos.

## Contexto territorial y diseño de la segunda edición

Se superpone el Marco Geoestadístico de INEGI, diciembre de 2025, obtenido del servicio oficial por entidad. Se incluyen todos los polígonos que intersectan las tres ventanas. Los límites geoestadísticos sirven de referencia estadística y cartográfica. El color corresponde a la celda de brillo modelado, no a un agregado municipal.

Se reproyectan las geometrías a UTM, se recortan y simplifican con tolerancia de 35 m para facilitar su visualización. Los recortes se guardan en WGS84 junto con los metadatos del proveedor, URLs y huellas SHA-256. Hay 25 polígonos en Guadalajara, 26 en Monterrey y 90 en Ciudad de México y su entorno. La densidad de nombres depende del espacio disponible.

La tipografía es monoespaciada. La escala sigue siendo 0–100 % en los tres paneles. Los velos oscuros de cabecera y pie mejoran la legibilidad del texto y modifican visualmente los colores bajo esas anotaciones. Para comparar valores usa el área central despejada. El modelo y los valores numéricos son los mismos que en la primera edición.
