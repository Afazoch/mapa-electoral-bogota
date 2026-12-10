"""Une los puestos de la base de votos (solo nombre) con los puntos del GeoPackage (código y coordenadas).
Uso: python unir_puestos.py votos.xlsx puesto_de_votacion.gpkg union.csv
"""
import pandas as pd, unicodedata, re, sys, sqlite3, struct
from rapidfuzz import fuzz

ABREV = [(r'\bCOL\b', 'COLEGIO'), (r'\bCLL\b', 'CALLE'), (r'\bCRA\b|\bKR\b', 'CARRERA'), (r'\bCC\b', 'CENTRO COMERCIAL'),
         (r'\bUNIV\b|\bU\b', 'UNIVERSIDAD'), (r'\bSD\b|\bSDE\b', 'SEDE'), (r'\bDIS\b|\bDIST\b', 'DISTRITAL'),
         (r'\bSTA\b', 'SANTA'), (r'\bSAN\b', 'SAN'), (r'\bI E D\b|\bI E\b', 'IED')]
GENERICAS = set('COLEGIO DISTRITAL CENTRO COMERCIAL SEDE SALON COMUNAL PARQUEADERO IED DE LA EL LOS LAS DEL Y '
                'INSTITUTO INSTITUCION EDUCATIVA ESCUELA PRINCIPAL PLAZOLETA VIA PUBLICA PARQUE ALMACEN CASA '
                'JARDIN INFANTIL LICEO GIMNASIO TECNICO NACIONAL'.split())
ROMANOS = {'I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X'}

def norm(s):
    s = str(s).replace('?', '_')  # en la base de votos, '?' reemplaza letras con tilde o eñe
    s = unicodedata.normalize('NFD', s).encode('ascii', 'ignore').decode().upper()
    s = re.sub(r'[^A-Z0-9_ ]', ' ', s)
    for a, b in ABREV:
        s = re.sub(a, b, s)
    return re.sub(r'\s+', ' ', s).strip()

def tokens(s): return s.split()
def claves(ts):  # números, letras sueltas (sede A/B) y romanos: deben coincidir
    return {t for t in ts if t.isdigit() or len(t) == 1 or t in ROMANOS}
def tok_eq(a, b):
    if '_' in a: return re.fullmatch(a.replace('_', '.?'), b) is not None
    return a == b
def distintivas(ts): return [t for t in ts if t not in GENERICAS and t not in claves(ts)]

def puntaje(v, c):
    if not c: return 0
    if v == c or (('_' in v) and re.fullmatch(v.replace('_', '.?'), c)): return 100
    tv, tc = tokens(v), tokens(c)
    kv, kc = claves(tv), claves(tc)
    if kv != kc and (kv or kc):
        # se permite que el candidato tenga una clave extra solo si es la letra de sede "A" (sede principal)
        if not (kv <= kc and kc - kv <= {'A'}): return 0
    dv, dc = distintivas(tv), distintivas(tc)
    if not dv: return 0
    if all(any(tok_eq(a, b) for b in dc) for a in dv): return 95
    return fuzz.token_sort_ratio(' '.join(dv).replace('_', ''), ' '.join(dc))

def leer_gpkg(ruta):
    """Lee la capa de puntos del GeoPackage (WGS84) sin necesidad de GDAL."""
    c = sqlite3.connect(f'file:{ruta}?mode=ro', uri=True)
    capa = c.execute("select table_name from gpkg_contents where data_type='features'").fetchone()[0]
    g = pd.read_sql(f'select Shape, "Código_de_localidad" loc, "Dirección" dir, "Nombre_del_Sitio" sitio, '
                    f'"Nombre_del_puesto" puesto, "Código_del_puesto" cod from "{capa}"', c)
    def punto(b):
        env = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[(b[3] >> 1) & 7]; w = b[8 + env:]
        return struct.unpack(('<' if w[0] == 1 else '>') + 'dd', w[5:21])
    g[['lon', 'lat']] = [punto(b) for b in g.Shape]
    return g.drop(columns='Shape').astype({'loc': str})

def unir(xlsx, gpkg):
    df = pd.read_excel(xlsx)
    df['VOTACION'] = pd.to_numeric(df.VOTACION, errors='coerce').fillna(0)
    v = df[df.DES_MM != 'TERRITORIAL'].groupby(['COD_ZZ', 'DES_PP']).VOTACION.sum().reset_index()
    g = leer_gpkg(gpkg); g['ZZ'] = g['loc'].astype(int)
    g['ns'], g['np'] = g.sitio.map(norm), g.puesto.map(norm)
    pares = []
    for i, r in v.iterrows():
        n = norm(r.DES_PP)
        for j, c in g[g.ZZ == int(r.COD_ZZ)].iterrows():
            s = max(puntaje(n, c.ns), puntaje(n, c.np) - 1)  # el nombre del sitio pesa un poco más
            if s >= 88: pares.append((s, r.VOTACION, i, j))
    # asignación uno a uno: primero los puntajes más altos
    usados_v, usados_g, asign = set(), set(), {}
    for s, _, i, j in sorted(pares, key=lambda x: (-x[0], -x[1])):
        if i in usados_v or j in usados_g: continue
        usados_v.add(i); usados_g.add(j); asign[i] = (j, s)
    filas = []
    for i, r in v.iterrows():
        j, s = asign.get(i, (None, 0))
        c = g.loc[j] if j is not None else None
        filas.append(dict(ZZ=int(r.COD_ZZ), DES_PP=r.DES_PP, votos=int(r.VOTACION), puntaje=s,
                          cod=None if c is None else c.cod, sitio=None if c is None else c.sitio,
                          puesto=None if c is None else c.puesto, direccion=None if c is None else c.dir,
                          lat=None if c is None else float(c.lat), lon=None if c is None else float(c.lon)))
    return pd.DataFrame(filas)

if __name__ == '__main__':
    R = unir(sys.argv[1], sys.argv[2]); R.to_csv(sys.argv[3], index=False)
    ok = R.cod.notna()
    print('puestos', len(R), 'unidos', ok.sum(), f"| votos cubiertos {R[ok].votos.sum()/R.votos.sum():.1%}")
    print('por puntaje', R.puntaje.value_counts(bins=[0, 1, 88.5, 94.5, 95.5, 99.5, 100]).sort_index().to_dict())
