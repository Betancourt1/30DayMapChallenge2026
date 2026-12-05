"""Lámina editorial exportable PNG/SVG. No usa cartografía decorativa externa."""
from pathlib import Path
import json,numpy as np,pandas as pd,geopandas as gpd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from pyproj import Transformer
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'outputs';PRO=ROOT/'data/processed'
BG='#f7f3e9';INK='#183b49';MUTED='#586970';LINE='#c9c9bb'
PALETTE=np.array([['#d9e6e9','#e2e4d5','#efddbf'],['#8db7c8','#a9b59d','#d4a269'],['#286a8f','#687f69','#a6542e']])
plt.rcParams.update({'font.family':'DejaVu Sans Mono','text.color':INK,'axes.labelcolor':INK,'xtick.color':MUTED,'ytick.color':INK,'svg.fonttype':'none'})
df=gpd.read_parquet(PRO/'municipios_inundaciones_ruralidad_2020.parquet')
assert df.geometry.is_valid.all()
crs='+proj=aea +lat_1=17.5 +lat_2=29.5 +lat_0=12 +lon_0=-102 +datum=WGS84 +units=m +no_defs'
g=df.to_crs(crs);states=g.dissolve(by='cve_ent');g['color']=[PALETTE[v,r] for v,r in zip(g.vul_grupo,g.rural_grupo)]
tr=Transformer.from_crs(4326,crs,always_xy=True)
fig=plt.figure(figsize=(18,13),facecolor=BG)
def text(x,y,s,size=11,**kw):return fig.text(x,y,s,fontsize=size,**kw)
text(.045,.955,'#30DayMapChallenge  /  09 · URBAN / RURAL  /  MÉXICO',10,color=MUTED)
text(.045,.901,'Campo, ciudad y agua',34,weight='bold')
text(.045,.862,'Ruralidad demográfica × vulnerabilidad de asentamientos humanos a inundaciones',12)
# Main map
ax=fig.add_axes([.025,.276,.752,.568],facecolor=BG)
g.plot(ax=ax,color=g.color,edgecolor=BG,linewidth=.10,zorder=2)
states.boundary.plot(ax=ax,color='#697b77',linewidth=.40,alpha=.75,zorder=3)
ax.set_xlim(g.total_bounds[[0,2]]+np.array([-50000,50000]));ax.set_ylim(g.total_bounds[[1,3]]+np.array([-30000,30000]));ax.set_axis_off()
# Geographic inset, in Pacific whitespace
ins=fig.add_axes([.048,.285,.335,.235],facecolor=BG)
x0,y0=tr.transform(-103,15);x1,y1=tr.transform(-94,22.4)
g.plot(ax=ins,color=g.color,edgecolor=BG,linewidth=.15,zorder=2)
states.boundary.plot(ax=ins,color='#697b77',linewidth=.45,zorder=3)
ins.set_xlim(x0,x1);ins.set_ylim(y0,y1);ins.set_xticks([]);ins.set_yticks([]);ins.set_xlabel('');ins.set_ylabel('')
for spine in ins.spines.values():spine.set_color(LINE);spine.set_linewidth(.7)
ins.text(.025,.96,'DETALLE · CENTRO-SUR',transform=ins.transAxes,va='top',fontsize=9,bbox={'facecolor':BG,'edgecolor':'none','pad':4},zorder=5)
# Rectangle shows projected inset bounds precisely (not a geodesic box)
ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fill=False,edgecolor=INK,linewidth=.6,linestyle=(0,(3,3)),zorder=5))
# Quiet scale in main map
bx,by=tr.transform(-117.2,26.5)
ax.plot([bx,bx+500000],[by,by],color=INK,lw=1.5,zorder=6)
ax.text(bx+250000,by+50000,'500 km',ha='center',fontsize=8,zorder=6)
# Sidebar
text(.788,.793,'CÓMO LEER EL COLOR',11,weight='bold')
text(.788,.756,'Vulnerabilidad evaluada',9,color=MUTED)
lax=fig.add_axes([.855,.568,.115,.154]);lax.set_xlim(0,3);lax.set_ylim(0,3);lax.set_axis_off()
for v in range(3):
 for r in range(3):lax.add_patch(Rectangle((r,v),1,1,facecolor=PALETTE[v,r],edgecolor=BG,linewidth=2))
for y,label in [(0.5,'Muy baja\n/ baja'),(1.5,'Media'),(2.5,'Alta /\nmuy alta')]:lax.text(-.15,y,label,ha='right',va='center',fontsize=8)
for r,label in enumerate(['<25%','25–75%','>75%']):lax.text(r+.5,-.1,label,ha='center',va='top',fontsize=8)
text(.788,.519,'Población en localidades',9)
text(.788,.501,'de menos de 2,500 hab.',9)
text(.788,.443,'COBERTURA COMPLETA',10,weight='bold')
text(.788,.410,'2,469 / 2,469',18,weight='bold')
text(.788,.388,'municipios de 2020',9,color=MUTED)
text(.788,.345,'848',24,weight='bold')
text(.788,.321,'con vulnerabilidad alta',9)
text(.788,.302,'o muy alta a inundaciones',9)
# Compare municipalities, not area, and show each denominator
text(.045,.243,'¿QUÉ PROPORCIÓN DE MUNICIPIOS TIENE VULNERABILIDAD ALTA O MUY ALTA?',11,weight='bold')
summary=pd.read_csv(OUT/'comparacion_ruralidad.csv')
bar=fig.add_axes([.245,.112,.36,.109],facecolor=BG)
labels=['Menos de 25%','Entre 25 y 75%','Más de 75%']
for i,row in summary.iterrows():
 y=2-i;val=row.porcentaje_alta_muy_alta
 bar.barh(y,100,color='#e9e7dd',height=.46,zorder=1)
 bar.barh(y,val,color=PALETTE[2,i],height=.46,zorder=2)
 bar.text(val+1.5,y,f'{val:.1f}%',va='center',fontsize=12,weight='bold')
 bar.text(-4,y,labels[i],ha='right',va='center',fontsize=10)
 bar.text(107,y,f'{int(row.alta_muy_alta_n):,} / {int(row.municipios):,} municipios',va='center',fontsize=9,color=MUTED)
bar.set_ylim(-.55,2.55);bar.set_xlim(0,100);bar.axis('off')
text(.045,.093,'Grupos según el % de población en localidades <2,500 habitantes. Cada municipio pesa igual.',8.5,color=MUTED)
# Divider and method strip
fig.add_artist(plt.Line2D([.045,.965],[.077,.077],transform=fig.transFigure,color=LINE,linewidth=.6))
text(.045,.057,'FUENTES  INEGI · Censo y Marco Geoestadístico 2020 (CENAPRED). INECC · ANVCC, capa completa de inundaciones.',8)
text(.045,.041,'VERSIÓN  INECC: categoría Población (2023), publicación 2024. Consulta: 09 nov 2026. Portal en revisión metodológica.',8,color=MUTED)
text(.045,.025,'ALCANCE  Proxy por tamaño de localidad; no aplica la excepción de cabeceras. Vulnerabilidad evaluada ≠ daños ni atribución climática.',8,color=MUTED)
for suffix in ['png','svg']:
 fig.savefig(OUT/('campo_ciudad_agua.'+suffix),dpi=220,facecolor=BG)
plt.close(fig)
print(OUT/'campo_ciudad_agua.png')
