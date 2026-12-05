# Metodología · cálculo celda por celda

## Insumos y periodo

El World Atlas of Artificial Night Sky Brightness de Falchi et al. aporta el brillo artificial cenital en mcd/m². Se basa en VIIRS de 2014 y se publicó en 2016. No representa directamente la iluminación de 2025 o 2026. El proyecto recorta tres ventanas de 80 × 80 km a resolución de trabajo de 1 km, con vecino más cercano. Los límites geoestadísticos de INEGI son de diciembre de 2025 y se usan solo como referencia cartográfica.

El cielo astronómico se fija al 5 de noviembre de 2026 a las 22:00, hora del centro de México, que corresponde al 6 de noviembre a las 04:00 UTC. Se usa el catálogo Yale BSC5 hasta V ≤ 6.5. En cada celda se calculan individualmente las coordenadas terrestres de su centro, la posición horizontal de las estrellas y los números visibles y de referencia.

## Brillo y magnitud límite

Con A el brillo artificial cenital y B0 = 0.174 mcd/m², el brillo total y magnitud superficial se aproximan por:

```text
B = A + B0
μ = 22 − 2.5 log10(B / 0.174)
m_lim = 7.93 − 5 log10(10^(4.316 − μ / 5) + 1)
```

La última expresión es la relación Schaefer/Knoll presentada por Birriel et al. (2014). El cielo de referencia usa A = 0. La aplicación a visibilidad humana es aproximada.

## Geometría para cada celda

El centro de cada cuadrícula se transforma de UTM a longitud y latitud geodésicas. Astropy transforma el catálogo ICRS a coordenadas aparentes TETE de la fecha. El tiempo sidéreo aparente local se calcula para la longitud de cada celda. Para cada estrella se usa:

```text
H = tiempo sidéreo aparente local − ascensión recta aparente
sin(h) = sin(latitud) sin(declinación) + cos(latitud) cos(declinación) cos(H)
m_obs = V + k / sin(h), con k = 0.15
```

Se incluyen estrellas con altura h ≥ 60°. El código procesa bloques de 128 celdas. Se omite paralaje topocéntrico estelar y refracción. Se toma la altitud aproximada del centro urbano para la ubicación terrestre, sin modelar relieve ni cambios locales de extinción. La transformación numérica se contrastó con AltAz directo de Astropy en nueve puntos.

## Porcentaje por celda

Para cada celda se cuentan las estrellas de la zona seleccionada con m_obs ≤ m_lim local. El denominador cuenta, para esa misma celda y fecha, estrellas con m_obs ≤ m_lim del fondo oscuro. Se usa el cociente multiplicado por 100. Los denominadores cambian entre celdas cuando una estrella cruza el borde del casquete o el umbral oscuro. Los NPZ guardan numerador y denominador por separado.

## Diseño

Los mapas usan `LogNorm` en porcentajes de 1 a 100, paleta común y marcas 1, 2, 5, 10, 20, 50 y 100. Ceros se identifican con el color inferior de rango y faltantes con gris. Las zonas bajo velos de texto están oscurecidas para legibilidad. La cuadrícula de cálculo conserva sus valores originales, sin convertirlos a logaritmos. Cada imagen ocupa la totalidad del lienzo, con etiquetas monoespaciadas y límites de INEGI superpuestos.

## Limitaciones

El cálculo usa el brillo cenital como aproximación del brillo en todo el casquete de 30° alrededor del cenit. La selección de estrellas es una fracción del cielo y del catálogo, no un porcentaje de todas las estrellas del universo. Se supone cielo despejado, adaptación a la oscuridad y sin Luna, deslumbramiento, edificios, árboles o terreno que impidan la visión. El atlas puede infrarrepresentar cambios espectrales, especialmente el componente azul LED. Los conteos individuales de componentes múltiples o estrellas variables pueden diferir de lo que una persona distinga.

Los recortes de 80 km incluyen zonas rurales y no están ponderados por población. Sus medianas no describen la experiencia de la persona promedio. Usar geometría independiente por celda mejora la coherencia espacial del conteo, pero no actualiza el modelo de luz ni garantiza mayor exactitud del brillo. La conversión de magnitud límite y el fondo natural son supuestos físicos.

El modelo nuevo solicitado con VIIRS 2025 queda pendiente. Se requiere un ráster numérico anual accesible y una calibración del modelo de dispersión. Un mapa coloreado por clases no conserva la misma precisión que el ráster continuo.
