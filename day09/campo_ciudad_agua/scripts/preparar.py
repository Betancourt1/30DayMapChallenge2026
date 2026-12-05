"""Join uno-a-uno de fuentes nacionales, auditoría y comparación descriptiva."""
from pathlib import Path
import pandas as pd, geopandas as gpd, numpy as np, json
from scipy.stats import spearmanr
ROOT=Path(__file__).resolve().parents[1];RAW=ROOT/'data/raw';PRO=ROOT/'data/processed';OUT=ROOT/'outputs'
from ruralidad import rurality_from_iter
rural=rurality_from_iter(RAW/'iter_2020.zip')
rural.to_parquet(PRO/'ruralidad_municipal_2020.parquet',index=False)
a=json.loads((RAW/'inecc_inundacion_completa.json').read_text())
v=pd.DataFrame([f['properties'] for f in a['features']]);v['cvegeo']=v.cvegeo.str.strip().str.zfill(5)
g=gpd.read_file(RAW/'municipios_2020_simplificado.geojson');g['cvegeo']=g.cvegeo.astype(str).str.zfill(5)
invalid_geometries=int((~g.geometry.is_valid).sum())
g['geometry']=g.geometry.make_valid()
assert g.geometry.is_valid.all() and not g.geometry.is_empty.any()
for d in [rural,v,g]:assert d.cvegeo.is_unique and d.cvegeo.str.fullmatch(r'\d{5}').all()
assert set(rural.cvegeo)==set(v.cvegeo)==set(g.cvegeo)
df=g[['cvegeo','geometry']].merge(rural,on='cvegeo',validate='one_to_one').merge(v.drop(columns='fid'),on='cvegeo',validate='one_to_one')
assert len(df)==2469 and df.poblacion_total.sum()==126014024
assert df.pct_rural.between(0,100).all() and df.geometry.notna().all()
order={'Muy bajo':0,'Bajo':0,'Medio':1,'Alto':2,'Muy alto':2}
assert set(df.clase_vulnerabilidad_actual)<=set(order)
df['vul_grupo']=df.clase_vulnerabilidad_actual.map(order)
df['rural_grupo']=np.select([df.pct_rural.lt(25),df.pct_rural.le(75)],[0,1],default=2)
df['alta_muy_alta']=df.vul_grupo.eq(2)
# No se cambia la clasificación oficial ni se construye índice propio.
# rural_grupo=0: <25; 1:25-75 inclusivo; 2:>75. Es una proxy demográfica.
rows=[]
for k,part in df.groupby('rural_grupo'):
 rows.append({'grupo':int(k),'municipios':len(part),'alta_muy_alta_n':int(part.alta_muy_alta.sum()),'porcentaje_alta_muy_alta':100*part.alta_muy_alta.mean(),'poblacion_total':int(part.poblacion_total.sum()),'poblacion_en_municipios_alta_muy_alta':int(part.loc[part.alta_muy_alta,'poblacion_total'].sum())})
stats=pd.DataFrame(rows);stats.to_csv(OUT/'comparacion_ruralidad.csv',index=False)
quality={'geometrias_reparadas':invalid_geometries,'municipios_censo':len(rural),'municipios_inecc':len(v),'municipios_geometria':len(g),'municipios_cruzados':len(df),'cobertura_pct':100.,'poblacion_2020':int(df.poblacion_total.sum()),'poblacion_localidades_lt2500':int(df.poblacion_rural.sum()),'clases_inecc':df.clase_vulnerabilidad_actual.value_counts().to_dict(),'alta_muy_alta_n':int(df.alta_muy_alta.sum()),'correlacion_spearman_ruralidad_indice':float(spearmanr(df.pct_rural,df.vulnerabilidad_actual).statistic),'grupos':rows,'licencia_capa_inecc':'not_specified','fecha_consulta_local':'2026-11-09','version_inecc':'categoría Población (2023), metadatos de publicación 2024-09-03, actualización 2024-09-26','advertencia':'El portal avisa revisión metodológica. Actual es el nombre del campo, no una medición en 2026. Cruce ecológico y transversal; no mide daños ni atribución climática. Proxy por tamaño de localidad, sin regla de cabeceras. No se trata a cada habitante municipal como afectado.'}
(PRO/'auditoria_inundaciones.json').write_text(json.dumps(quality,ensure_ascii=False,indent=2))
df.drop(columns='geometry').to_csv(PRO/'municipios_inundaciones_ruralidad_2020.csv',index=False)
df.to_parquet(PRO/'municipios_inundaciones_ruralidad_2020.parquet',index=False)
print(json.dumps(quality,ensure_ascii=False,indent=2))
