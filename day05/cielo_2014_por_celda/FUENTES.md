# Fuentes y atribuciones

## Atlas de brillo artificial

Falchi, F. et al. (2016). Supplement to The New World Atlas of Artificial Night Sky Brightness. GFZ Data Services. DOI 10.5880/GFZ.1.4.2016.001.

https://doi.org/10.5880/GFZ.1.4.2016.001

https://datapub.gfz-potsdam.de/download/10.5880.GFZ.1.4.2016.001/World_Atlas_2015.zip

Falchi, F. et al. (2016). The new world atlas of artificial night sky brightness. Science Advances 2(6), e1600377. DOI 10.1126/sciadv.1600377.

https://pmc.ncbi.nlm.nih.gov/articles/PMC4928945/

El README incluido por el proveedor pide citar tanto el dataset como el artículo. Su aviso fechado el 15 de junio de 2016 señala restricciones generales a la redistribución de los archivos y al uso comercial, y remite a la página de acceso para actualizaciones. Este paquete entrega código y representaciones analíticas generadas. Obtiene los archivos originales desde el proveedor al ejecutarse. Las condiciones de los datos siguen correspondiendo a sus autores.

## Catálogo estelar

Hoffleit, D. y Warren, W. H., Jr. Bright Star Catalogue, 5th Revised Ed., VizieR V/50. El registro principal de VizieR contiene 9,110 filas. La versión abreviada utilizada contiene 9,096 entradas con campos RA, Dec y V.

https://vizier.cfa.harvard.edu/viz-bin/VizieR?-source=V%2F50

Espejo y transformación JSON de Bretton Wade, repositorio YaleBrightStarCatalog. El repositorio declara licencia MIT para su contenido. Se descarga bsc5-short.json y se registra su huella para identificar la versión usada.

https://github.com/brettonw/YaleBrightStarCatalog

https://raw.githubusercontent.com/brettonw/YaleBrightStarCatalog/master/bsc5-short.json

## Relación de brillo y magnitud límite

Birriel, J. J. et al. (2014). Analysis of Seven Years of Globe at Night Data. JAAVSO 42, 219 y siguientes. Sección 2, ecuación 1, relación derivada de Schaefer (1990) y mediciones de Knoll et al. (1946). La ecuación presupone visión binocular, pupilas naturales y ausencia de absorción atmosférica en esa conversión. Aquí se aplica una corrección separada a las magnitudes estelares.

https://www.aavso.org/sites/default/files/jaavso/v42n1/219.pdf

Crumey, A. (2014). Human contrast threshold and astronomical visibility. MNRAS 442, 2600–2619. Referencia de ampliación para un modelo alternativo de umbral visual.

https://doi.org/10.1093/mnras/stu992

## Software

Astropy calcula transformaciones celestes. Rasterio/GDAL lee y remuestrea el atlas. PyProj transforma coordenadas terrestres. NumPy calcula conteos. Matplotlib genera la composición. Requests gestiona las descargas. Sus respectivas licencias se conservan en las distribuciones instaladas por pip.

## División territorial

INEGI. Marco Geoestadístico, diciembre de 2025. Servicio Web del Catálogo Único de Claves Geoestadísticas, recurso vectorial `geo/mgem/{cve_ent}`. Consultado el 5 de noviembre de 2026. Se conservaron nombres y claves geoestadísticas. Cada GeoJSON incluido registra las URL exactas, edición declarada por el servicio y huellas de los archivos originales.

https://www.inegi.org.mx/servicios/catalogounico/

https://gaia.inegi.org.mx/wscatgeo/v2/geo/mgem/09

La edición cartográfica de los límites es posterior al insumo lumínico de 2014. La superposición aporta orientación territorial al modelo histórico. Los recortes y su simplificación cartográfica son elaboraciones de este proyecto a partir de la información de INEGI.

## Fuentes de 2025 investigadas

Earth Observation Group, Annual VNL v2.2. La descarga oficial redirigió a autenticación durante esta ejecución. https://eogdata.mines.edu/products/vnl/

Harvard Dataverse, doi:10.7910/DVN/YGIVCD. El acceso automatizado a la API respondió HTTP 403. https://doi.org/10.7910/DVN/YGIVCD

David Lorenz, Light Pollution Atlas 2025. Presenta el modelo como imágenes clasificadas. https://djlorenz.github.io/astronomy/lp/
