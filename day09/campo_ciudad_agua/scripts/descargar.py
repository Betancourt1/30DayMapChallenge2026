"""Descarga y cachea fuentes oficiales; no sustituye datos ausentes.
El ZIP entregado incluye los originales usados y permite regenerar sin conexión.
"""
from pathlib import Path
import json,requests,zipfile,concurrent.futures
ROOT=Path(__file__).resolve().parents[1]; RAW=ROOT/'data/raw';RAW.mkdir(parents=True,exist_ok=True)
ITER='https://www.inegi.org.mx/contenidos/programas/ccpv/2020/datosabiertos/iter/iter_00_cpv2020_csv.zip'
GEO='https://anr.cenapred.unam.mx/server/rest/services/INEGI/Marco_Geoestad%C3%ADstico_Municipios_2020/FeatureServer/7'
WFS='https://atlasvulnerabilidad.inecc.gob.mx/geoserver/ows'
LAYER='geonode:vulnerabilidad_inundacion_completa'
FIELDS=['cvegeo','cve_ent','nom_ent','nom_mun','clase_vulnerabilidad_actual','vulnerabilidad_actual','exposicion_actual','sensibilidad','capacidad_adaptativa']
def get(url,p=None):
 r=requests.get(url,params=p,timeout=(20,120));r.raise_for_status();j=r.json()
 if 'error' in j:raise RuntimeError(j['error'])
 return j

def main():
 p=RAW/'iter_2020.zip'
 if not p.exists():
  r=requests.get(ITER,stream=True,timeout=(20,180));r.raise_for_status()
  temp=p.with_suffix('.part')
  with temp.open('wb') as f:
   for part in r.iter_content(1024*1024):f.write(part)
  assert zipfile.is_zipfile(temp);temp.replace(p)
 p=RAW/'inecc_inundacion_completa.json'
 if not p.exists():
  params={'service':'WFS','version':'2.0.0','request':'GetFeature','typeNames':LAYER,'outputFormat':'application/json','propertyName':','.join(FIELDS),'count':3000,'sortBy':'cvegeo'}
  j=get(WFS,params)
  assert len(j['features'])==j['numberMatched']==2469,'Cobertura INECC inesperada; revisar antes de continuar'
  p.write_text(json.dumps(j,ensure_ascii=False))
  meta=get('https://atlasvulnerabilidad.inecc.gob.mx/api/v2/resources/1')['resource']
  (RAW/'inecc_resource_metadata.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2))
 p=RAW/'municipios_2020_simplificado.geojson'
 if not p.exists():
  meta=get(GEO,{'f':'json'});(RAW/(p.name+'.metadata.json')).write_text(json.dumps(meta))
  ids=get(GEO+'/query',{'where':'1=1','returnIdsOnly':'true','f':'json'})['objectIds']
  assert len(ids)==2469
  def block(ii):
   j=get(GEO+'/query',{'objectIds':','.join(map(str,ii)),'outFields':'cvegeo,cve_ent,cve_mun,nomgeo','returnGeometry':'true','f':'geojson','outSR':4326,'maxAllowableOffset':.003})
   assert len(j['features'])==len(ii),'Bloque municipal incompleto'
   return j['features']
  fs=[]
  with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
   for part in ex.map(block,[ids[i:i+100] for i in range(0,len(ids),100)]):fs+=part
  assert len(fs)==2469 and len({f['properties']['cvegeo'] for f in fs})==2469
  p.write_text(json.dumps({'type':'FeatureCollection','features':fs},ensure_ascii=False))
 print('Fuentes disponibles: ITER, municipios 2020 e INECC nacional completo.')
if __name__=='__main__':main()
