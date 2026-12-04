"""Mapa de fundo próprio para uma área fora das regiões do kit: Blue Marble + luzes das cidades (NASA GIBS).
Uso: mapa.py lon0 lon1 lat0 lat1. Salva mapa.jpg; depois ponha "mapa_ext": [lon0, lon1, lat0, lat1] no alerta.json."""
import io, sys, urllib.request
import numpy as np
from PIL import Image
from cfg import OUT
EXT = tuple(map(float, sys.argv[1:5]))
def get(layer, fmt):
    u = ("https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?SERVICE=WMS&REQUEST=GetMap&VERSION=1.1.1&SRS=EPSG:4326"
         f"&LAYERS={layer}&STYLES=&FORMAT=image/{fmt}&WIDTH=2000&HEIGHT=2000&BBOX={EXT[0]},{EXT[2]},{EXT[1]},{EXT[3]}")
    return np.asarray(Image.open(io.BytesIO(urllib.request.urlopen(u, timeout=120).read())).convert('RGB'), float)
bm = get('BlueMarble_NextGeneration', 'jpeg'); vi = get('VIIRS_Black_Marble', 'png')
Image.fromarray(np.clip(0.52 * bm + 0.45 * vi - 6, 0, 255).astype(np.uint8)).save(OUT / 'mapa.jpg', quality=92)
print('ok', EXT)
