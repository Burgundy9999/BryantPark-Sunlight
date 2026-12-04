import json
from pathlib import Path
from pyproj import Transformer
from shapely.geometry import Polygon, LineString
from shapely.ops import unary_union
ROOT=Path(__file__).resolve().parents[1]
def prepare(scene,osm):
 c=scene['coordinate_system']; t=Transformer.from_crs(4326,c['crs'],always_xy=True)
 park=unary_union([Polygon(p['outer'],p['holes']).buffer(0) for p in scene['park']]); out=[]
 def ring(r):return [[round(x,3),round(y,3)] for x,y in r.coords]
 def emit(g,kind,e):
  if g.geom_type=='Polygon' and g.area>0.05:out.append(dict(outer=ring(g.exterior),holes=[ring(r) for r in g.interiors],kind=kind,osm_id=e['id']))
  elif hasattr(g,'geoms'):
   for p in g.geoms:emit(p,kind,e)
 for e in osm['elements']:
  if e['type']!='way' or not e.get('geometry_complete',True):continue
  tags=e['tags']; xy=[(x-c['origin_x'],y-c['origin_y']) for x,y in [t.transform(p['lon'],p['lat']) for p in e.get('geometry',[])]]
  if len(xy)<2 or tags.get('tunnel')=='yes' or tags.get('indoor')=='yes':continue
  closed= len(xy)>3 and xy[0]==xy[-1]; kind=None
  if closed:
   if tags.get('natural')=='water' or tags.get('amenity')=='fountain':kind='water'
   elif tags.get('leisure')=='garden':kind='garden'
   elif tags.get('landuse') in ('grass','recreation_ground'):kind='lawn'
   elif tags.get('natural')=='sand':kind='sand'
   elif tags.get('area')=='yes' and tags.get('highway')=='pedestrian':kind='paving'
   elif tags.get('leisure') in ('pitch','playground'):kind='sand'
  if kind:g=Polygon(xy).buffer(0)
  elif tags.get('highway') in ('footway','steps','path') and tags.get('area')!='yes':kind='path';g=LineString(xy).buffer(.8)
  else:continue
  emit(g.intersection(park),kind,e)
 return sorted(out,key=lambda p:['lawn','paving','sand','path','garden','water'].index(p['kind']))
if __name__=='__main__':
 scene=json.loads((ROOT/'data/processed/scene.json').read_text());osm=json.loads((ROOT/'data/raw/park_details_osm.json').read_text());out=prepare(scene,osm);(ROOT/'data/processed/park_details.json').write_text(json.dumps(out));print(len(out),'polygons')
