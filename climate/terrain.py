"""Optional cartographic build using elevation samples and Natural Earth boundaries."""
import json
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from matplotlib.colors import LinearSegmentedColormap, LightSource
from .analysis import DATA, ROOT
from .download import CITIES

W,H = 1800,1020
ZOOM = 8
N = 2**ZOOM
WEST, EAST, NORTH = 42.55, 52.95, 42.4


def project(lon,lat):
    return (lon+180)*N/360, (1-np.arcsinh(np.tan(np.radians(lat)))/np.pi)*N/2


x0,y0 = project(WEST,NORTH)
scale = W / ((EAST-WEST)*N/360)


def pixel(lon,lat):
    x,y = project(lon,lat)
    return round((x-x0)*scale),round((y-y0)*scale)


def tile(pair):
    x,y = pair
    url = f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{ZOOM}/{x}/{y}.png'
    with urlopen(url,timeout=90) as r:
        a = np.array(Image.open(r),dtype=float)
    return pair, a[:,:,0]*256 + a[:,:,1] + a[:,:,2]/256 - 32768


def main():
    left,top = int(x0),int(y0)
    cols,rows = int(x0+W/scale)-left+1,int(y0+H/scale)-top+1
    grid = np.zeros((rows*256,cols*256))
    with ThreadPoolExecutor(5) as pool:
        for (x,y),z in pool.map(tile,[(left+i,top+j) for i in range(cols) for j in range(rows)]):
            a,b=(y-top)*256,(x-left)*256
            grid[a:a+256,b:b+256]=z
    xx,yy = (x0-left)*256,(y0-top)*256
    box=(xx,yy,xx+W*256/scale,yy+H*256/scale)
    height=np.asarray(Image.fromarray(grid.astype('f')).resize((W,H),Image.Resampling.BILINEAR,box))
    relief=LightSource(315,42).hillshade(height,vert_exag=3,dx=490,dy=490)
    cmap=LinearSegmentedColormap.from_list('altitude',[(0,'#c8d6ae'),(.22,'#88b595'),
                   (.45,'#528f78'),(.72,'#7a9380'),(1,'#f3efdb')])
    paint=cmap(np.clip((height+40)/3400,0,1))[:,:,:3]
    paint=np.clip(paint*(.46+relief[:,:,None]*.91),0,1)
    subdued=np.clip(.79+relief[:,:,None]*.24,0,1)*np.array([.96,.954,.91])
    country=Image.new('L',(W,H))
    pen=ImageDraw.Draw(country)
    for rings in json.loads((DATA/'azerbaijan.json').read_text())['coordinates']:
        for i,ring in enumerate(rings):
            pen.polygon([pixel(*p) for p in ring],fill=255 if i==0 else 0)
    land=Image.composite(Image.fromarray((255*paint).astype('uint8')),
                         Image.fromarray((255*subdued).astype('uint8')),country)
    # Natural Earth treats the Caspian as ocean. Mask it with the land boundaries.
    world_url='https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_0_countries.geojson'
    if len(sys.argv)>1:
        world=json.loads(Path(sys.argv[1]).read_text(encoding='utf8'))
    else:
        with urlopen(world_url,timeout=120) as r:
            world=json.load(r)
    mask=Image.new('L',(W,H),0)
    brush=ImageDraw.Draw(mask)
    for f in world['features']:
        geom=f['geometry']
        polys=geom['coordinates'] if geom['type']=='MultiPolygon' else [geom['coordinates']]
        for rings in polys:
            if any(WEST<lon<EAST and 37<lat<NORTH for lon,lat in rings[0]):
                brush.polygon([pixel(*p) for p in rings[0]],fill=255)
    land=Image.composite(land,Image.new('RGB',(W,H),'#acd3db'),mask)
    url='https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_lakes.geojson'
    with urlopen(url,timeout=90) as r:
        lakes=json.load(r)['features']
    draw=ImageDraw.Draw(land)
    for lake in lakes:
        geom=lake['geometry']
        polys=geom['coordinates'] if geom['type']=='MultiPolygon' else [geom['coordinates']]
        for rings in polys:
            if any(WEST < lon < EAST and 37 < lat < NORTH for lon,lat in rings[0]):
                draw.polygon([pixel(*p) for p in rings[0]],fill='#acd3db')
    for rings in json.loads((DATA/'azerbaijan.json').read_text())['coordinates']:
        draw.line([pixel(*p) for p in rings[0]],fill='#517669',width=2)
    land.save(ROOT/'docs'/'relief.webp',quality=90)
    for c,(lat,lon) in CITIES.items():
        x,y=pixel(lon,lat)
        print(c, round(100*x/W,2), round(100*y/H,2))


if __name__=='__main__':
    main()
