"""Diseño cartográfico de página completa con tipografía monoespaciada.

Cada panel representa la ventana entera de 80 km. Los límites geoestadísticos
se dibujan por encima del ráster sin alterar los porcentajes calculados.
"""
import json
import textwrap
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, LogNorm
from matplotlib.collections import LineCollection
import matplotlib.patheffects as effects
from pyproj import Transformer
from shapely.geometry import shape, box
from shapely.ops import transform, unary_union

PALETTE=LinearSegmentedColormap.from_list('cielo',['#0b1227','#153c50','#24656c','#5f9790','#adbc9c','#f2db9c'],N=256)
PALETTE.set_bad('#555967')
PALETTE.set_under('#030814')
INK='#f8f3e3'
PRIORITY={'14039','14120','14098','14101','14097','14070','19039','19019','19046','19026','19048','19006','19021','09015','09005','09007','09012','09013','09010','09003','09014'}
SHORT={'San Pedro Tlaquepaque':'Tlaquepaque','Tlajomulco de Zúñiga':'Tlajomulco','San Nicolás de los Garza':'San Nicolás','San Pedro Garza García':'San Pedro','General Escobedo':'Escobedo','General Zuazua':'Zuazua','Ixtlahuacán de los Membrillos':'Ixtlahuacán de los Membrillos','Ixtlahuacán del Río':'Ixtlahuacán del Río','La Magdalena Contreras':'Magdalena Contreras','Cuajimalpa de Morelos':'Cuajimalpa','Ecatepec de Morelos':'Ecatepec','Naucalpan de Juárez':'Naucalpan','Tlalnepantla de Baz':'Tlalnepantla','Atizapán de Zaragoza':'Atizapán','Gustavo A. Madero':'G. A. Madero','Venustiano Carranza':'V. Carranza'}
FILES={'gdl':'guadalajara','mty':'monterrey','cdmx':'ciudad_de_mexico'}


def territory(city: dict) -> list:
    """Lee recortes WGS84 y los proyecta a km relativos al centro del panel."""
    data=json.loads((Path(__file__).with_name('cartografia')/f"{city['id']}.geojson").read_text())
    projection=Transformer.from_crs(4326,city['epsg'],always_xy=True)
    cx,cy=projection.transform(city['lon'],city['lat'])
    def relative(lon,lat,z=None):
        x,y=projection.transform(lon,lat)
        return (np.asarray(x)-cx)/1000,(np.asarray(y)-cy)/1000
    return [(transform(relative,shape(f['geometry'])),f['properties']) for f in data['features']]


def boundaries(axis, polygons: list) -> None:
    """Fusiona líneas compartidas para evitar duplicar el grosor municipal."""
    lines=unary_union([g.boundary for g,p in polygons])
    parts=list(lines.geoms) if hasattr(lines,'geoms') else [lines]
    coordinates=[np.asarray(line.coords) for line in parts if line.geom_type=='LineString']
    axis.add_collection(LineCollection(coordinates,colors='#081522',linewidths=1.6,alpha=.50,zorder=3))
    axis.add_collection(LineCollection(coordinates,colors='#fff8dc',linewidths=.55,alpha=.65,zorder=4))


def labels(axis, polygons: list, size: float) -> None:
    """Selecciona rótulos interiores evitando colisiones y zonas de leyenda.

    Se priorizan algunas demarcaciones urbanas y luego las de mayor superficie.
    La ausencia de rótulo no implica ausencia del límite territorial.
    """
    occupied=[]
    allowed=box(-37,-28,37,24)
    ordered=sorted(polygons,key=lambda item:(item[1]['cvegeo'] not in PRIORITY,-item[0].area))
    for geometry,properties in ordered:
        inside=geometry.intersection(allowed)
        if inside.is_empty or inside.area<15: continue
        point=inside.representative_point()
        name=SHORT.get(properties['nomgeo'],properties['nomgeo'])
        name=textwrap.fill(name.upper(),width=17,break_long_words=False)
        rows=name.splitlines()
        width=max(map(len,rows))*.53+1.5
        height=len(rows)*1.35+1.3
        bounds=box(point.x-width/2,point.y-height/2,point.x+width/2,point.y+height/2)
        if not allowed.covers(bounds) or any(bounds.intersects(previous) for previous in occupied): continue
        occupied.append(bounds)
        axis.text(point.x,point.y,name,ha='center',va='center',fontsize=size,color=INK,
                  linespacing=1.3,zorder=6,path_effects=[effects.withStroke(linewidth=2.5,foreground='#152937',alpha=.8)])


def panel(figure, rectangle: list, result: dict, config: dict, compact=False) -> None:
    """Crea un panel a sangre con cabecera y leyenda superpuestas al mapa."""
    axis=figure.add_axes(rectangle)
    values = np.where(result['percentage'] == 0, 0.5, result['percentage'])
    axis.imshow(values,extent=(-40,40,-40,40),cmap=PALETTE,norm=LogNorm(vmin=1,vmax=100),interpolation='nearest',zorder=1)
    polygons=territory(result['city'])
    boundaries(axis,polygons)
    labels(axis,polygons,5.6 if compact else 8.2)
    # Velos de transparencia graduales mejoran el contraste sin recortar el mapa.
    veil=np.zeros((256,2,4)); veil[:,:,:3]=[.025,.055,.09]
    veil[:,:,3]=np.linspace(0,.92,256)[:,None]
    axis.imshow(veil,extent=(-40,40,24,40),origin='lower',aspect='auto',zorder=7)
    axis.imshow(veil[::-1],extent=(-40,40,-40,-28),origin='lower',aspect='auto',zorder=7)
    title=result['city']['name'].upper()
    axis.text(.045,.955,'05 / SIGHT     EL CIELO QUE ALCANZAMOS A VER',transform=axis.transAxes,
              fontsize=5.5 if compact else 8,color='#cfdbc9',zorder=8)
    axis.text(.045,.910,title,transform=axis.transAxes,fontsize=15 if compact else 25,weight='bold',zorder=8,color=INK)
    axis.text(.045,.876,'ESTRELLAS VISIBLES / CIELO OSCURO DE REFERENCIA',transform=axis.transAxes,
              fontsize=5.5 if compact else 8,color=INK,zorder=8)
    axis.text(.945,.936,'N\n↑',ha='center',va='top',transform=axis.transAxes,fontsize=9 if compact else 12,color=INK,zorder=8)
    # Escala métrica de 10 km, sobre la misma proyección que el campo rasterizado.
    axis.plot([24,34],[-32,-32],color=INK,linewidth=1.8,zorder=9)
    axis.text(29,-30.8,'10 km',ha='center',fontsize=6 if compact else 8,color=INK,zorder=9)
    axis.set_xlim(-40,40); axis.set_ylim(-40,40); axis.set_aspect('equal'); axis.set_axis_off()
    left,bottom,width,height=rectangle
    coloraxis=figure.add_axes([left+.045*width,bottom+.075*height,.48*width,.012*height],zorder=10)
    bar=figure.colorbar(plt.cm.ScalarMappable(norm=LogNorm(vmin=1,vmax=100),cmap=PALETTE),cax=coloraxis,orientation='horizontal',ticks=[1,2,5,10,20,50,100])
    bar.outline.set_visible(False)
    coloraxis.set_xticklabels(['1','2','5','10','20','50','100'])
    coloraxis.tick_params(labelsize=5 if compact else 7,colors=INK,length=2,pad=2)
    axis.text(.045,.104,'ESTRELLAS VISIBLES (%) · ESCALA LOGARÍTMICA',transform=axis.transAxes,fontsize=6 if compact else 8,color=INK,zorder=9)
    axis.text(.045,.025,'VIIRS 2014 · INEGI 2025 · 1 km/celda',transform=axis.transAxes,
              fontsize=5 if compact else 7,color='#d6ded8',zorder=9)
    axis.text(.955,.025,'h ≥ 60° · SIN LUNA',ha='right',transform=axis.transAxes,fontsize=5 if compact else 7,color='#d6ded8',zorder=9)


def draw_map(results: list, config: dict, output: Path) -> None:
    """Exporta tres PNG cuadrados a 2000 px y la composición conjunta PNG/PDF."""
    plt.rcParams['font.family']='DejaVu Sans Mono'
    for result in results:
        figure=plt.figure(figsize=(10,10),facecolor='#0b1227')
        panel(figure,[0,0,1,1],result,config)
        figure.savefig(output/f"{FILES[result['city']['id']]}.png",dpi=200,pad_inches=0)
        plt.close(figure)
    figure=plt.figure(figsize=(18,6),facecolor='#0b1227')
    for index,result in enumerate(results):
        panel(figure,[index/3,0,1/3,1],result,config,compact=True)
    figure.savefig(output/'comparacion.png',dpi=200,pad_inches=0)
    figure.savefig(output/'comparacion.pdf',pad_inches=0)
    plt.close(figure)
