"""Descarga límites INEGI y prepara recortes WGS84 reproducibles por ciudad.

Los recortes ya se incluyen en el ZIP. Ejecute este script para actualizarlos.
La fecha del servicio puede cambiar; cada recorte conserva metadatos y huellas.
"""
import json
from pathlib import Path
from datetime import datetime, timezone
from pyproj import Transformer
from shapely.geometry import shape, mapping, box
from shapely.ops import transform
from shapely import make_valid
from mapa import download, sha256

STATES = {'gdl':['14'], 'mty':['19','05'], 'cdmx':['09','15','17','13','21','29']}


def prepare(cache: Path, destination: Path, config: dict) -> None:
    """Recorta en UTM, simplifica 35 m y conserva atributos de identificación."""
    destination.mkdir(parents=True, exist_ok=True)
    for city in config['cities']:
        forward=Transformer.from_crs(4326,city['epsg'],always_xy=True)
        inverse=Transformer.from_crs(city['epsg'],4326,always_xy=True)
        x,y=forward.transform(city['lon'],city['lat'])
        half=config['width_km']*500
        window=box(x-half,y-half,x+half,y+half)
        features, sources=[],[]
        for state in STATES[city['id']]:
            path=cache/f'{state}.geojson'
            url=f'https://gaia.inegi.org.mx/wscatgeo/v2/geo/mgem/{state}'
            download(url,path)
            data=json.loads(path.read_text())
            if not data.get('features'): raise ValueError(f'Sin polígonos en {url}')
            sources.append({'url':url,'sha256':sha256(path),'metadatos':data.get('metadatos',{})})
            for feature in data['features']:
                geometry=make_valid(transform(forward.transform,shape(feature['geometry'])))
                if not geometry.intersects(window): continue
                clipped=geometry.intersection(window).simplify(35,preserve_topology=True)
                if clipped.area<1000: continue
                properties={k:feature['properties'][k] for k in ['cvegeo','cve_ent','nomgeo']}
                features.append({'type':'Feature','properties':properties,'geometry':mapping(transform(inverse.transform,clipped))})
        result={'type':'FeatureCollection','metadata':{'sources':sources,'retrieved_utc':datetime.now(timezone.utc).isoformat(),'simplification_m':35},'features':features}
        (destination/f"{city['id']}.geojson").write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
        print(city['id'],len(features),'polígonos')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache',type=Path,default=Path(__file__).with_name('data')/'limites')
    args=parser.parse_args()
    root=Path(__file__).parent
    prepare(args.cache,root/'cartografia',json.loads((root/'config.json').read_text()))
