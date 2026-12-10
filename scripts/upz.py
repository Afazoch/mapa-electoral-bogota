"""Prepara las UPZ para la web y genera las localidades a partir de ellas.
- Quita duplicados (cada UPZ viene repetida) y texto suelto al inicio del archivo.
- Asigna cada puesto de votación ubicado a su UPZ (punto en polígono).
- La localidad de cada UPZ se toma de los puestos que caen dentro (el campo LocCodigo del archivo no es confiable);
  las UPZ sin puestos toman la localidad del vecino con el que comparten más borde.
- Escribe upz.geojson y localidades.geojson simplificados, y agrega a datos.json la UPZ de cada puesto.
Uso: python upz.py UPZ_Bogota.json datos.json carpeta_salida
"""
import json, sys, collections
from shapely.geometry import shape, mapping, Point
from shapely.ops import unary_union
from shapely.strtree import STRtree

src, datos, out = sys.argv[1:4]
txt = open(src, encoding='utf-8-sig').read()
fc = json.loads(txt[txt.index('{'):])
D = json.load(open(datos))

grupos = collections.defaultdict(list)
for f in fc['features']:
    grupos[f['properties']['UPlCodigo']].append(f)
upz = {}
for cod, fs in grupos.items():
    geom = unary_union([shape(f['geometry']) for f in fs]).buffer(0)
    upz[cod] = {'nombre': fs[0]['properties']['UPlNombre'].strip(), 'geom': geom}
codigos = list(upz)
arbol = STRtree([upz[c]['geom'] for c in codigos])

# puestos -> UPZ
asig, fuera = [], 0
for i, p in enumerate(D['puestos']):
    pt = Point(p['lo'], p['la'])
    hit = [codigos[j] for j in arbol.query(pt) if upz[codigos[j]]['geom'].covers(pt)]
    if not hit:  # puestos al borde: tomar la UPZ más cercana si está a menos de ~150 m
        j = arbol.nearest(pt); c = codigos[j]
        if upz[c]['geom'].distance(pt) < 0.0015: hit = [c]
    asig.append(hit[0] if hit else None); fuera += not hit
print('puestos', len(asig), 'sin UPZ', fuera)

# localidad por mayoría de puestos (solo localidades 1..20)
loc = {}
mezcla = 0
for c in codigos:
    zs = collections.Counter(D['puestos'][i]['z'] for i, a in enumerate(asig) if a == c and D['puestos'][i]['z'] <= 20)
    if zs:
        loc[c] = zs.most_common(1)[0][0]
        if len(zs) > 1: mezcla += 1; print('  UPZ con puestos de varias localidades:', c, upz[c]['nombre'], dict(zs))
print('UPZ con puestos', len(loc), 'de', len(codigos), '| mezcladas', mezcla)
# vecinos para las UPZ sin puestos
pendientes = [c for c in codigos if c not in loc]
for _ in range(10):
    nuevos = 0
    for c in list(pendientes):
        g = upz[c]['geom']; borde = collections.Counter()
        for j in arbol.query(g.buffer(1e-5)):
            o = codigos[j]
            if o != c and o in loc:
                borde[loc[o]] += g.buffer(1e-5).intersection(upz[o]['geom'].boundary).length
        if borde:
            loc[c] = borde.most_common(1)[0][0]; pendientes.remove(c); nuevos += 1
    if not nuevos: break
print('UPZ sin localidad al final:', [(c, upz[c]['nombre']) for c in pendientes])

def sin_huecos(g, max_area=0.00005):  # rellena huecos pequeños (< ~0.6 km²) que trae el archivo de origen
    from shapely.geometry import Polygon, MultiPolygon
    ps = [Polygon(p.exterior, [h for h in p.interiors if Polygon(h).area > max_area]) for p in getattr(g, 'geoms', [g])]
    return MultiPolygon(ps) if len(ps) > 1 else ps[0]

def limpia(g, tol):
    s = g.simplify(tol, preserve_topology=True)
    return json.loads(json.dumps(mapping(s)), parse_float=lambda x: round(float(x), 5))

feats = [{'type': 'Feature', 'properties': {'codigo': c, 'nombre': upz[c]['nombre'].title(), 'loc': loc.get(c)},
          'geometry': limpia(upz[c]['geom'], 0.00008)} for c in codigos]
json.dump({'type': 'FeatureCollection', 'features': feats}, open(f'{out}/upz.geojson', 'w'), separators=(',', ':'))
locs = collections.defaultdict(list)
for c in codigos:
    if c in loc: locs[loc[c]].append(upz[c]['geom'])
lf = [{'type': 'Feature', 'properties': {'LocCodigo': f'{z:02d}', 'LocNombre': D['localidades'][str(z)]},
       'geometry': limpia(sin_huecos(unary_union(gs).buffer(0.00002).buffer(-0.00002)), 0.00015)} for z, gs in sorted(locs.items())]
json.dump({'type': 'FeatureCollection', 'features': lf}, open(f'{out}/localidades.geojson', 'w'), separators=(',', ':'))
# guardar en datos.json: la UPZ de cada puesto y el catálogo de UPZ (los votos por UPZ se suman en la página)
for p, c in zip(D['puestos'], asig): p['u'] = c
D['upz'] = {c: {'n': upz[c]['nombre'].title(), 'z': loc.get(c)} for c in codigos}
json.dump(D, open(datos, 'w'), ensure_ascii=False, separators=(',', ':'))
print('localidades generadas:', sorted(locs))
