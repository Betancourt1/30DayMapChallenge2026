# Evaluación cuantitativa global de recuperación léxica de un LLM en 4,494 lenguas del mundo

**#30DayMapChallenge · Día 10 (Prompting) · Benchmark Swadesh-10 / ASJP v20 (Global)**

Estudio empírico transversal que mide la fidelidad fonética con la que un modelo de lenguaje de gran escala (`gemini-3.8-flash`, temperatura $T = 0.0$, `thinkingBudget = 0`, sin herramientas de búsqueda web) recupera el vocabulario básico de **4,494 lenguas del planeta** cartografiadas en el *Atlas of the World's Languages* (Asher & Moseley, 2007; Glottography Consortium v2.0), contrastado frente al corpus fonético estandarizado **ASJP v20** (*Automated Similarity Judgment Program*, Max Planck Institute for Evolutionary Anthropology).

Cada objeto visual se exporta como una lámina independiente en formato raster (`PNG` a 300 DPI) y vectorial editable (`SVG`).

---

## 1. Síntesis de resultados globales

Del universo de **4,494 polígonos lingüísticos del planeta** (excluyendo lenguas coloniales hegemónicas como español, inglés, francés, portugués, holandés y alemán), **$n = 3,947$ lenguas (87.8 %)** cuentan con vocabulario atestiguado en ASJP v20 para los $K = 10$ conceptos de mayor cobertura universal de la lista Swadesh (`WATER`, `EYE`, `EAR`, `TWO`, `DOG`, `FIRE`, `ONE`, `TOOTH`, `BLOOD`, `STONE`), sumando **37,931 pares lengua-concepto verificables**. Los **$n = 547$ polígonos restantes (12.2 %)** corresponden a lenguas extintas o sin registro léxico en ASJP y operan como **grupo de control negativo** para evaluar la abstención y la confabulación.

| Métrica / Indicador | Valor observado | Unidad / Estadístico |
|---|---:|---|
| Polígonos lingüísticos evaluados (Mundo) | 4,494 | Territorios únicos por `Glottocode` |
| Polígonos con *ground truth* en ASJP v20 ($n_{\text{att}}$) | 3,947 | 37,931 pares lengua-concepto atestiguados |
| Polígonos de control negativo sin ASJP ($n_{\text{unatt}}$) | 547 | 5,470 pares evaluados para tasa de abstención |
| Línea base nula por permutación aleatoria ($\mu_{\text{null}}$) | 0.132 | Media de $1 - \text{LDN}$ en $N = 5,000$ pares no emparentados ($P_{95} = 0.400$) |
| **Índice de Recuperación Léxica ($\text{LRI}$, media $\pm$ DE)** | **0.415 ± 0.314** | Escala continua $[0.000, 1.000]$ sobre $n = 3,947$ lenguas |
| **Índice de Recuperación Léxica ($\text{LRI}$, mediana e IQR)** | **0.462** | Rango intercuartílico: $[0.000, 0.675]$ |
| Precisión Fonética Condicionada ($\text{CPP}$, media $\pm$ DE) | 0.592 ± 0.208 | Similitud $1 - \text{LDN}$ condicionada a emisión no nula |
| Tasa de respuesta en lenguas atestiguadas ($\text{CR}_{\text{att}}$) | 69.8 % | Emisión de forma léxica no nula |
| Tasa de respuesta en control negativo ($\text{CR}_{\text{unatt}}$) | 35.6 % | Mann–Whitney $U = 1,481,032$, $p = 3.3 \times 10^{-59}$ |
| Tasa de abstención completa en control negativo | 53.8 % | El modelo devuelve `null` en todos los ítems de lenguas indocumentadas |
| Correlación de Spearman $|\text{Latitud}|$ vs. $\text{LRI}$ | $\rho = +0.308$ | $p = 8.72 \times 10^{-88}$ (fuerte depresión intertropical/ecuatorial) |
| Correlación de Spearman Área ($\text{km}^2$) vs. $\text{LRI}$ | $\rho = +0.450$ | $p = 4.04 \times 10^{-196}$ (sesgo territorial masivo) |

---

## 2. Catálogo de objetos visuales independientes

El pipeline (`day10/scripts/render_map.py`) genera cinco láminas independientes (un objeto por imagen):

### Objeto 1: Mapa coroplético global (`fig01_mapa_lri_global.png`)
Representación espacial en proyección equivalente *Equal Earth Global* (`EPSG:8857`, meridiano central $11^\circ\text{E}$). Muestra el valor continuo de $\text{LRI}_i \in [0, 1]$ para las $n = 3,947$ lenguas con referencia en ASJP v20 y distingue mediante tramado diagonal (`////`) los $n = 547$ territorios sin referencia léxica.

![Mapa LRI Global](output/fig01_mapa_lri_global.png)

---

### Objeto 2: Distribución empírica y prueba de control negativo (`fig02_distribucion_lri_control_negativo.png`)
Histograma de frecuencias absolutas del Índice de Recuperación Léxica ($\text{LRI}$) global contrastado con la media de azar por permutación aleatoria ($\mu_{\text{null}} = 0.132$) y el umbral del percentil 95 de azar ($\tau_{95} = 0.400$). Incluye la prueba de Mann–Whitney $U$ entre lenguas atestiguadas y no atestiguadas.

![Distribución LRI](output/fig02_distribucion_lri_control_negativo.png)

---

### Objeto 3: Desempeño por familia lingüística (`fig03_recuperacion_por_familia.png`)
Comparación entre las familias con $n \ge 12$ lenguas atestiguadas en ASJP v20, ordenadas por media de $\text{LRI} \pm \text{Error Estándar (EE)}$ y su tasa de cobertura ($\text{CR}$). Se evidencia el contraste extremo entre las familias de Eurasia/Norteamérica (`Dravidian` $0.768$, `Indo-European` $0.750$, `Siouan` $0.743$) y las familias de Papúa Nueva Guinea (`Nuclear Trans New Guinea` $0.169$, `Ramu` $0.086$, `Nuclear Torricelli` $0.070$).

![Recuperación por familia](output/fig03_recuperacion_por_familia.png)

---

### Objeto 4: Estabilidad léxica por concepto Swadesh (`fig04_estabilidad_conceptos_swadesh.png`)
Descomposición de las $n = 37,931$ evaluaciones léxicas atestiguadas a través de los $K = 10$ conceptos nucleares de Swadesh en cuatro regímenes:
1. **Similitud fonética alta** ($1 - \text{LDN} \ge 0.70$)
2. **Similitud parcial / cognado** ($0.35 \le 1 - \text{LDN} < 0.70$)
3. **Error / confabulación léxica** ($1 - \text{LDN} < 0.35$)
4. **Abstención explícita** (`null`)

![Estabilidad por concepto Swadesh](output/fig04_estabilidad_conceptos_swadesh.png)

---

### Objeto 5: Gradiente latitudinal y correlaciones espaciales (`fig05_gradiente_latitudinal.png`)
Perfil latitudinal calculado en bandas de $10^\circ$ desde $50^\circ\text{S}$ hasta $75^\circ\text{N}$ ($\text{Media} \pm \text{EE}$) sobre la nube de dispersión de los $n = 3,947$ centroides, documentando la caída sistemática en la franja intertropical/ecuatorial ($10^\circ\text{S}$ a $10^\circ\text{N}$, cuenca del Amazonas, África Central e islas de Melanesia/Nueva Guinea).

![Gradiente latitudinal](output/fig05_gradiente_latitudinal.png)

---

## 3. Metodología matemática

### 3.1. Elicitación y control de tasa
* **Modelo:** Google Gemini `gemini-3.8-flash`.
* **Hiperparámetros:** `temperature = 0.0`, `thinkingBudget = 0`, `responseMimeType = "application/json"`.
* **Lotes:** 10 lenguas por petición HTTP REST.
* **Control de concurrencia:** Concurrencia limitada a 3 workers y control automático del encabezado `retryDelay` en caso de error HTTP 429 para respetar la cuota de $2,000,000$ tokens por minuto de Tier 1.

### 3.2. Métrica fonética normalizada
Cada par compuesto por la emisión del modelo ($\hat{w}_{i,c}$) y la forma de referencia de ASJP ($w \in W_{i,c}^{\text{ASJP}}$) se proyecta a un esqueleto fonológico $\phi(\cdot)$ mediante unificación de clases de equivalencia consonantica (Dolgopolsky/ASJP) y eliminación de diacríticos Unicode (`NFD`).

$$s_{i,c} = \max_{w \in W_{i,c}^{\text{ASJP}}} \left( 1 - \frac{d_{\text{Lev}}\big(\phi(\hat{w}_{i,c}),\, \phi(w)\big)}{\max\big(|\phi(\hat{w}_{i,c})|,\, |\phi(w)|\big)} \right)$$

$$\text{LRI}_i = \frac{1}{|C_i|} \sum_{c \in C_i} s_{i,c}, \qquad \text{CPP}_i = \frac{1}{|C_i^{\text{resp}}|} \sum_{c \in C_i^{\text{resp}}} s_{i,c}$$

---

## 4. Tablas estadísticas globales

#### Desempeño por concepto Swadesh a nivel planetario ($K = 10$)

| Concepto | ID ASJP | $n$ atestiguado | Tasa respuesta ($\text{CR}$) | $\text{LRI}$ medio | $\text{CPP}$ medio | Alta ($\ge 0.70$) | Parcial ($0.35\text{–}0.69$) | Error ($< 0.35$) | Abstención (`null`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `TWO` | 12 | 3,801 | 71.8 % | 0.511 | 0.711 | 39.7 % | 20.7 % | 11.4 % | 28.2 % |
| `EYE` | 40 | 3,859 | 71.9 % | 0.455 | 0.632 | 32.6 % | 22.0 % | 17.3 % | 28.1 % |
| `ONE` | 11 | 3,774 | 70.4 % | 0.445 | 0.632 | 31.9 % | 20.8 % | 17.7 % | 29.6 % |
| `WATER` | 75 | 3,836 | 71.4 % | 0.443 | 0.621 | 32.0 % | 19.3 % | 20.1 % | 28.6 % |
| `FIRE` | 82 | 3,783 | 70.5 % | 0.406 | 0.575 | 27.9 % | 19.1 % | 23.5 % | 29.5 % |
| `DOG` | 21 | 3,808 | 69.3 % | 0.390 | 0.562 | 26.8 % | 19.3 % | 23.2 % | 30.7 % |
| `EAR` | 39 | 3,820 | 69.5 % | 0.388 | 0.558 | 24.6 % | 24.1 % | 20.8 % | 30.5 % |
| `STONE` | 77 | 3,728 | 69.2 % | 0.387 | 0.559 | 27.2 % | 18.4 % | 23.6 % | 30.8 % |
| `TOOTH` | 43 | 3,780 | 69.1 % | 0.381 | 0.552 | 24.9 % | 21.5 % | 22.7 % | 30.9 % |
| `BLOOD` | 30 | 3,742 | 69.1 % | 0.368 | 0.531 | 23.6 % | 20.5 % | 25.0 % | 30.9 % |

#### Comparativa entre macrofamilias extremas a nivel mundial

| Familia lingüística | Región principal | $n$ lenguas | $\text{LRI}$ (Media ± EE) | Mediana $\text{LRI}$ | Cobertura ($\text{CR}$) |
|---|---|---:|---:|---:|---:|
| **Dravidian** | Sur de Asia (India) | 14 | 0.768 ± 0.051 | 0.817 | 100.0 % |
| **Indo-European** | Eurasia / Global | 148 | 0.750 ± 0.017 | 0.803 | 96.0 % |
| **Siouan** | Norteamérica | 17 | 0.743 ± 0.039 | 0.781 | 99.4 % |
| **Turkic** | Asia Central / Anatolia | 27 | 0.731 ± 0.067 | 0.908 | 100.0 % |
| **Nilotic** | África Oriental | 29 | 0.721 ± 0.035 | 0.775 | 96.0 % |
| **Mayan** | Mesoamérica | 24 | 0.710 ± 0.024 | 0.706 | 99.2 % |
| **Tai-Kadai** | Sudeste Asiático | 30 | 0.659 ± 0.046 | 0.721 | 93.0 % |
| **Afro-Asiatic** | Norte de África / Oriente Próx. | 230 | 0.408 ± 0.020 | 0.428 | 71.0 % |
| **Atlantic-Congo** | África Subsahariana | 896 | 0.298 ± 0.010 | 0.231 | 53.0 % |
| **Nuclear Trans New Guinea** | Papúa Nueva Guinea | 236 | 0.169 ± 0.016 | 0.000 | 39.0 % |
| **Ramu** | Papúa Nueva Guinea | 21 | 0.086 ± 0.030 | 0.000 | 33.0 % |
| **Nuclear Torricelli** | Papúa Nueva Guinea | 44 | 0.070 ± 0.022 | 0.000 | 21.0 % |

---

## 5. Reproducción

```bash
# Redibujar las 5 láminas científicas con los datos globales ya cacheados:
uv run python day10/map.py

# O ejecutar el paso de renderizado explícitamente:
uv run python day10/scripts/render_map.py
```
