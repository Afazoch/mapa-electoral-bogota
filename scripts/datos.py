import pandas as pd, json, sys
src, out = sys.argv[1], sys.argv[2]
union = pd.read_csv(sys.argv[3]) if len(sys.argv) > 3 else None
df = pd.read_excel(src)
df['VOTACION'] = pd.to_numeric(df['VOTACION'], errors='coerce').fillna(0).astype(int)
df = df[df['DES_MM'] != 'TERRITORIAL']
NOMBRES = {1:'Usaquén',2:'Chapinero',3:'Santa Fe',4:'San Cristóbal',5:'Usme',6:'Tunjuelito',7:'Bosa',8:'Kennedy',9:'Fontibón',10:'Engativá',11:'Suba',12:'Barrios Unidos',13:'Teusaquillo',14:'Los Mártires',15:'Antonio Nariño',16:'Puente Aranda',17:'La Candelaria',18:'Rafael Uribe Uribe',19:'Ciudad Bolívar',20:'Sumapaz'}
VISTAS = {'senado': ('SENADO','NACIONAL','Senado · circunscripción nacional'),
          'camara': ('CAMARA','DEPARTAMENTAL','Cámara · circunscripción Bogotá')}
def tc(s): return ' '.join(w.capitalize() if len(w)>2 or i==0 else w.lower() for i,w in enumerate(str(s).split()))
res = {'localidades': {str(k):v for k,v in NOMBRES.items()}, 'vistas': {}}
for key,(cor,cir,titulo) in VISTAS.items():
    d = df[(df.DES_COR==cor)&(df.DES_CIR==cir)]
    esp = d[d.DES_PAR.isna()]
    p = d[d.DES_PAR.notna()].copy()
    p['DES_PAR'] = p['DES_PAR'].str.strip()
    partidos = p.groupby('DES_PAR').VOTACION.sum().sort_values(ascending=False)
    lista = p[p.DES_CAN.str.strip()==p.DES_PAR]
    cand = p[p.DES_CAN.str.strip()!=p.DES_PAR]
    locs = {}
    for cod in range(1,21):
        pl = p[p.COD_ZZ==cod]; el = esp[esp.COD_ZZ==cod]; cl = cand[cand.COD_ZZ==cod]
        e = el.groupby('DES_CAN').VOTACION.sum()
        top = cl.groupby(['DES_CAN','DES_PAR']).VOTACION.sum().sort_values(ascending=False).head(10)
        locs[str(cod)] = {
            'partidos': {k:int(v) for k,v in pl.groupby('DES_PAR').VOTACION.sum().items() if v>0},
            'blanco': int(e.get('VOTOS EN BLANCO',0)), 'nulos': int(e.get('VOTOS NULOS',0)),
            'no_marcados': int(e.get('VOTOS NO MARCADOS',0)),
            'puestos': int(d[d.COD_ZZ==cod].DES_PP.nunique()),
            'candidatos': [[tc(c), pa, int(v)] for (c,pa),v in top.items()],
        }
    fuera = {}
    for z, nom in ((90,'Puesto Censo (Corferias)'),(98,'Cárceles')):
        pz = p[p.COD_ZZ==z]; ez = esp[esp.COD_ZZ==z].groupby('DES_CAN').VOTACION.sum()
        fuera[nom] = {'partidos': int(pz.VOTACION.sum()), 'blanco': int(ez.get('VOTOS EN BLANCO',0))}
    topc = cand.groupby(['DES_CAN','DES_PAR']).VOTACION.sum().sort_values(ascending=False).head(15)
    res['vistas'][key] = {'titulo': titulo,
        'partidos': [[k,int(v)] for k,v in partidos.items() if v>0],
        'lista': int(lista.VOTACION.sum()), 'candidato': int(cand.VOTACION.sum()),
        'candidatos': [[tc(c), pa, int(v)] for (c,pa),v in topc.items()],
        'blanco': int(esp.groupby('DES_CAN').VOTACION.sum().get('VOTOS EN BLANCO',0)),
        'nulos': int(esp.groupby('DES_CAN').VOTACION.sum().get('VOTOS NULOS',0)),
        'no_marcados': int(esp.groupby('DES_CAN').VOTACION.sum().get('VOTOS NO MARCADOS',0)),
        'fuera_mapa': fuera, 'localidades': locs}
    tot = sum(sum(l['partidos'].values()) for l in locs.values())
    print(key, 'partidos', len(partidos), 'votos partido', int(partidos.sum()), '= suma loc', tot,
          'blanco', sum(l['blanco'] for l in locs.values()), 'nulos', sum(l['nulos'] for l in locs.values()))
    print('  fuera', fuera, 'check', tot + sum(f['partidos'] for f in fuera.values()))
    print('  top3', partidos.head(3).to_dict())
if union is not None:
    u = union[union.cod.notna()].copy()
    claves = {(int(r.ZZ), r.DES_PP): i for i, r in enumerate(u.itertuples())}
    res['puestos'] = [{'n': tc(r.DES_PP), 'z': int(r.ZZ), 's': r.sitio, 'd': r.direccion if isinstance(r.direccion, str) else '',
                       'la': round(r.lat, 6), 'lo': round(r.lon, 6), 'ap': int(r.puntaje < 100)} for r in u.itertuples()]
    for key,(cor,cir,_) in VISTAS.items():
        d = df[(df.DES_COR==cor)&(df.DES_CIR==cir)]
        orden = [p for p,_ in res['vistas'][key]['partidos']]; idx = {p:i for i,p in enumerate(orden)}
        filas = [None]*len(u)
        for (z,pp), g in d.groupby(['COD_ZZ','DES_PP']):
            i = claves.get((int(z), pp))
            if i is None: continue
            pv = [0]*len(orden)
            for par, v in g[g.DES_PAR.notna()].groupby(g.DES_PAR.str.strip()).VOTACION.sum().items():
                if par in idx: pv[idx[par]] = int(v)
            filas[i] = {'p': pv, 'b': int(g[g.DES_CAN=='VOTOS EN BLANCO'].VOTACION.sum())}
        res['vistas'][key]['puestos'] = filas
        sin = d
        unidos = sum(sum(f['p'])+f['b'] for f in filas if f)
        total = int(sin[sin.DES_PAR.notna()].VOTACION.sum() + sin[sin.DES_CAN=='VOTOS EN BLANCO'].VOTACION.sum())
        res['vistas'][key]['puestos_cobertura'] = [unidos, total]
        print(key, 'puestos en mapa', sum(1 for f in filas if f), f'cobertura votos validos {unidos/total:.1%}')
json.dump(res, open(out,'w'), ensure_ascii=False, separators=(',',':'))
