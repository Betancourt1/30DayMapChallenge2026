"""Lámina editorial exportable PNG/SVG. Sin panel analítico: mapa, leyenda y atribución."""
from pathlib import Path
import numpy as np, geopandas as gpd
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
fig=plt.figure(figsize=(17,10),facecolor=BG)
def text(x,y,s,size=11,**kw):return fig.text(x,y,s,fontsize=size,**kw)
text(.038,.945,'#30DayMapChallenge  /  09 · URBAN / RURAL  /  MÉXICO',10,color=MUTED)
text(.038,.862,'Campo, ciudad y agua',36,weight='bold')
text(.038,.818,'Ruralidad demográfica × vulnerabilidad municipal a inundaciones',12)
# Main map
ax=fig.add_axes([.025,.155,.700,.620],facecolor=BG)
g.plot(ax=ax,color=g.color,edgecolor=BG,linewidth=.10,zorder=2)
states.boundary.plot(ax=ax,color='#697b77',linewidth=.40,alpha=.75,zorder=3)
ax.set_xlim(g.total_bounds[[0,2]]+np.array([-50000,50000]));ax.set_ylim(g.total_bounds[[1,3]]+np.array([-30000,30000]));ax.set_axis_off()
# Geographic inset, in Pacific whitespace
ins=fig.add_axes([.045,.168,.300,.255],facecolor=BG)
x0,y0=tr.transform(-103,15);x1,y1=tr.transform(-94,22.4)
g.plot(ax=ins,color=g.color,edgecolor=BG,linewidth=.15,zorder=2)
states.boundary.plot(ax=ins,color='#697b77',linewidth=.45,zorder=3)
ins.set_xlim(x0,x1);ins.set_ylim(y0,y1);ins.set_xticks([]);ins.set_yticks([]);ins.set_xlabel('');ins.set_ylabel('')
for spine in ins.spines.values():spine.set_color(LINE);spine.set_linewidth(.7)
ins.text(.025,.96,'DETALLE · CENTRO-SUR',transform=ins.transAxes,va='top',fontsize=9,bbox={'facecolor':BG,'edgecolor':'none','pad':4},zorder=5)
ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fill=False,edgecolor=INK,linewidth=.6,linestyle=(0,(3,3)),zorder=5))
# Quiet scale in main map
bx,by=tr.transform(-117.2,26.4)
ax.plot([bx,bx+500000],[by,by],color=INK,lw=1.5,zorder=6)
ax.text(bx+250000,by+50000,'500 km',ha='center',fontsize=8,zorder=6)
# Legend only: classes and denominators of reading the color
lx=.775
text(lx,.770,'LEYENDA',11,weight='bold')
text(lx,.735,'Vulnerabilidad a inundaciones',9,color=MUTED)
lax=fig.add_axes([lx+.085,.520,.125,.160]);lax.set_xlim(0,3);lax.set_ylim(0,3);lax.set_axis_off()
for v in range(3):
 for r in range(3):lax.add_patch(Rectangle((r,v),1,1,facecolor=PALETTE[v,r],edgecolor=BG,linewidth=2))
for y,label in [(0.5,'Muy baja\n/ baja'),(1.5,'Media'),(2.5,'Alta /\nmuy alta')]:lax.text(-.15,y,label,ha='right',va='center',fontsize=8)
for r,label in enumerate(['<25%','25–75%','>75%']):lax.text(r+.5,-.1,label,ha='center',va='top',fontsize=8)
text(lx,.430,'% de población en localidades',9)
text(lx,.410,'menores de 2,500 hab.',9)
# Divider and attribution strip
fig.add_artist(plt.Line2D([.038,.965],[.115,.115],transform=fig.transFigure,color=LINE,linewidth=.6))
text(.038,.082,'FUENTE  INEGI · Censo y Marco Geoestadístico 2020 (CENAPRED). INECC · ANVCC, capa completa de inundaciones. Consulta: 09 nov 2026.',8)
text(.038,.052,'ALCANCE  Proxy por tamaño de localidad · Vulnerabilidad ≠ daños observados.',8,color=MUTED)
for suffix in ['png','svg']:
 fig.savefig(OUT/('campo_ciudad_agua.'+suffix),dpi=220,facecolor=BG)
plt.close(fig)
print(OUT/'campo_ciudad_agua.png')
