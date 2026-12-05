import collections
import io
import json
import math
import urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / 'day03' / 'otra-data' / 'defensadelagua-reportes.geojson'
features = json.loads(DATA.read_text(encoding='utf-8'))['features']
reports = [f for f in features if 'Mal olor' in f['properties'].get('problemas', '').split('; ')]
counts = collections.Counter(tuple(f['geometry']['coordinates']) for f in reports)
W, H = 2400, 2600
zoom = 12
scale = 256 * 2 ** zoom

def pixel(lon, lat):
    lat = math.radians(lat)
    return ((lon + 180) / 360 * scale, (1 - math.asinh(math.tan(lat)) / math.pi) / 2 * scale)

left, center_y = pixel(-103.53, 20.63)
right, _ = pixel(-103.13, 20.63)
top = center_y - (right-left) * H / W / 2
bottom = center_y + (right-left) * H / W / 2
x0, y0 = int(left // 256), int(top // 256)
x1, y1 = int(right // 256), int(bottom // 256)
base = Image.new('RGB', ((x1-x0+1)*256, (y1-y0+1)*256))
for x in range(x0, x1+1):
    for y in range(y0, y1+1):
        url = f'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{zoom}/{y}/{x}'
        with urllib.request.urlopen(url, timeout=30) as response:
            tile = Image.open(io.BytesIO(response.read())).convert('RGB')
        base.paste(tile, ((x-x0)*256, (y-y0)*256))
base = base.crop((round(left-x0*256), round(top-y0*256), round(right-x0*256), round(bottom-y0*256)))
base = base.resize((W,H), Image.Resampling.LANCZOS).convert('L')
base = ImageEnhance.Contrast(base).enhance(3.0)
canvas = base.convert('RGBA')
layer = Image.new('RGBA', (W,H))
d = ImageDraw.Draw(layer)
inside = 0
for (lon, lat), n in sorted(counts.items(), key=lambda v: -v[1]):
    x,y = pixel(lon,lat)
    if not (left <= x <= right and top <= y <= bottom):
        continue
    inside += n
    x = (x-left)/(right-left)*W
    y = (y-top)/(bottom-top)*H
    radius = 5 + 2.5 * math.sqrt(n)
    d.ellipse((x-radius,y-radius,x+radius,y+radius), fill=(176,61,47,150), outline=(134,41,31,210), width=2)
canvas = Image.alpha_composite(canvas,layer)
panels = Image.new('RGBA', (W, H))
panel_draw = ImageDraw.Draw(panels)
panel_draw.rectangle((0, 0, W, 360), fill=(245, 244, 239, 185))
panel_draw.rectangle((0, H-310, W, H), fill=(245, 244, 239, 185))
canvas = Image.alpha_composite(canvas, panels)
d = ImageDraw.Draw(canvas)
font = 'C:/Windows/Fonts/'
def f(name,size): return ImageFont.truetype(font+name,size)
# Franjas translúcidas conservan el mapa visible hasta el borde.
d.text((100,68),'30 DAY MAP CHALLENGE  /  DÍA 19 · SMELL',font=f('arialbd.ttf',29),fill='#b34031')
d.text((95,115),'El olor del agua',font=f('georgiab.ttf',108),fill='#21312d')
d.text((100,264),'Denuncias ciudadanas en el área metropolitana de Guadalajara',font=f('arial.ttf',35),fill='#47534f')
d.text((100,H-270),f'{inside:,} reportes en el mapa',font=f('arialbd.ttf',44),fill='#24332e')
d.text((100,H-210),f'{len(reports):,} en total · {len(reports)-inside:,} fuera del encuadre',font=f('arial.ttf',29),fill='#52605a')
d.text((100,H-160),'Cada círculo agrupa reportes en una misma coordenada; su tamaño aumenta con el número de reportes.',font=f('arial.ttf',27),fill='#52605a')
d.text((100,H-105),'Fuente: defensadelagua.org · 23 ago–1 nov 2026 · Reportes ciudadanos, no mediciones',font=f('arial.ttf',25),fill='#52605a')
d.text((100,H-65),'Mapa base: Esri, HERE, Garmin, OpenStreetMap contributors y la comunidad GIS',font=f('arial.ttf',23),fill='#52605a')
canvas.convert('RGB').save(ROOT/'mapa-mal-olor.png', optimize=True)
print(f'reportes={len(reports)} en_mapa={inside} fuera={len(reports)-inside}')
