"""Iconic topographic trajectories for acoustic sonification."""

PRESETS = [
    {
        "id": "gdl",
        "code": "GDL",
        "name": "Guadalajara: Sierra de Cerro Viejo — Cumbre Norte",
        "region": "Jalisco, México",
        "description": "Ascenso continuo por las cañadas y aristas del Área Estatal de Protección Hidrológica Cerro Viejo al sur de Guadalajara (20.677° N, 103.347° W), desde los 1,615 m hasta los 2,411 m.",
        "center": [20.376, -103.447],
        "display_coords": "GDL — 20.677° N, 103.347° W",
        "zoom": 13,
        "coordinates": [
            [-103.481, 20.352],
            [-103.475, 20.365],
            [-103.469, 20.376],
            [-103.460, 20.391],
            [-103.448, 20.391],
            [-103.437, 20.389],
            [-103.426, 20.385],
            [-103.413, 20.382],
        ],
    },
    {
        "id": "teide",
        "code": "TFS",
        "name": "El Teide: Del Océano a la Caldera y la Cumbre",
        "region": "Tenerife, Islas Canarias, España",
        "description": "Travesía completa desde la orilla atlántica de Puerto de la Cruz (0 m), ascendiendo por bosques de laurisilva y pinar canario hasta el borde colosal de Las Cañadas y el pico volcánico del Teide (3,715 m).",
        "center": [28.272, -16.642],
        "display_coords": "TFS — 28.272° N, 16.642° W",
        "zoom": 11,
        "coordinates": [
            [-16.550, 28.415],  # Puerto de la Cruz (Costa Norte)
            [-16.575, 28.360],  # La Orotava (Pinar)
            [-16.605, 28.305],  # Portillo / Entrada Caldera
            [-16.642, 28.272],  # Cima del Teide (3715 m)
            [-16.685, 28.200],  # Llano de Ucanca / Roques de García
            [-16.717, 28.052],  # Los Cristianos (Costa Sur)
        ],
    },
    {
        "id": "grand_canyon",
        "code": "GCN",
        "name": "Gran Cañón del Colorado: North Rim a South Rim",
        "region": "Arizona, Estados Unidos",
        "description": "Descenso vertiginoso desde la meseta boscosa del North Rim (~2,500 m) cruzando los estratos geológicos del Paleozoico hasta las aguas rugientes del Río Colorado en Phantom Ranch (~750 m), y reascendiendo al South Rim (~2,150 m).",
        "center": [36.125, -112.095],
        "display_coords": "GCN — 36.107° N, 112.090° W",
        "zoom": 12,
        "coordinates": [
            [-112.052, 36.213],  # North Rim
            [-112.091, 36.140],  # Roaring Springs
            [-112.090, 36.100],  # Phantom Ranch / Río Colorado
            [-112.095, 36.080],  # Indian Garden
            [-112.143, 36.058],  # South Rim / Bright Angel Trailhead
        ],
    },
    {
        "id": "fuji",
        "code": "FUJ",
        "name": "Monte Fuji: De la Bahía de Suruga al Cráter",
        "region": "Honshu, Japón",
        "description": "El estratovolcán sagrado de Japón. Una silueta de simetría armónica casi perfecta que se eleva directamente desde el nivel del mar en la bahía de Suruga hasta la cumbre nevada a 3,776 m.",
        "center": [35.360, 138.727],
        "display_coords": "FUJ — 35.360° N, 138.727° E",
        "zoom": 11,
        "coordinates": [
            [138.650, 35.150],  # Bahía de Suruga (Nivel del mar)
            [138.685, 35.250],  # Fujinomiya 5th Station
            [138.727, 35.360],  # Cráter del Monte Fuji (3,776 m)
            [138.765, 35.450],  # Lago Kawaguchi (830 m)
        ],
    },
    {
        "id": "ordesa",
        "code": "ORD",
        "name": "Pirineos: Cañón de Añisclo y Monte Perdido",
        "region": "Huesca, Pirineo Aragonés, España",
        "description": "Una de las mayores fracturas kársticas de Europa: desde el fondo del desfiladero de Añisclo hasta la cima caliza del macizo de Monte Perdido (3,355 m) y el Valle de Ordesa.",
        "center": [42.655, 0.005],
        "display_coords": "ORD — 42.675° N, 0.034° E",
        "zoom": 12,
        "coordinates": [
            [0.055, 42.560],   # Entrada Desfiladero de Añisclo
            [0.045, 42.630],   # Fuen Blanca
            [0.034, 42.675],   # Cumbre Monte Perdido (3,355 m)
            [-0.055, 42.655],  # Circo de Soaso / Cola de Caballo
            [-0.100, 42.625],  # Pradera de Ordesa
        ],
    },
    {
        "id": "popocatepetl",
        "code": "POP",
        "name": "Eje Neovolcánico: Paso de Cortés y Popocatépetl",
        "region": "Puebla / Estado de México, México",
        "description": "El collado mítico entre las dos grandes cumbres del centro de México: del valle de Amecameca (~2,480 m), ascendiendo al Paso de Cortés (~3,700 m) y flanqueando el coloso activo Don Goyo (5,426 m).",
        "center": [19.045, -98.640],
        "display_coords": "POP — 19.022° N, 98.627° W",
        "zoom": 11,
        "coordinates": [
            [-98.765, 19.125],  # Amecameca
            [-98.647, 19.087],  # Paso de Cortés
            [-98.627, 19.022],  # Cráter del Popocatépetl (5,426 m)
            [-98.540, 18.960],  # Faldas orientales hacia Puebla
        ],
    },
    {
        "id": "matterhorn",
        "code": "ZMT",
        "name": "Alpes Peninos: Zermatt al Cervino (Matterhorn)",
        "region": "Valais, Suiza / Italia",
        "description": "Ascenso alpino desde el valle glaciar de Zermatt (~1,608 m) pasando por Hörnlihütte hasta la arista piramidal del Matterhorn (4,478 m).",
        "center": [45.988, 7.695],
        "display_coords": "ZMT — 45.976° N, 7.658° E",
        "zoom": 12,
        "coordinates": [
            [7.749, 46.020],
            [7.715, 45.995],
            [7.676, 45.982],
            [7.658, 45.976],
            [7.625, 45.945],
        ],
    },
]

