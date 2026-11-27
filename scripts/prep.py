import sys, json, math, numpy as np, pandas as pd, geopandas as gpd
import shapely.geometry as sg
from shapely.ops import unary_union
from shapely import prepared
W, G, OUT = sys.argv[1], sys.argv[2], sys.argv[3]

# ---- outline
gs=[]; names={}
for d in ['2A','2B']:
    j=json.load(open(f'{G}/comg_{d}.json',encoding='utf-8'))
    for f in j['features']:
        gs.append(sg.shape(f['geometry'])); names[f['properties']['code']]=f['properties']['nom']
land=gpd.GeoSeries([unary_union(gs)],crs=4326).to_crs(2154).iloc[0]
land=land.buffer(0)
polys=[p for p in land.geoms if p.area>50000]
landp=prepared.prep(sg.MultiPolygon(polys))
from pyproj import Transformer
T3=Transformer.from_crs(2154,3857,always_xy=True)
_all=np.array([xy for p in polys for xy in p.exterior.coords])
_mx,_my=T3.transform(_all[:,0],_all[:,1])
pad=16000; minx=_mx.min()-pad; maxx=_mx.max()+pad; miny=_my.min()-pad; maxy=_my.max()+pad
K=100.0
def tx(x,y):
    X,Y=T3.transform(x,y); return (round((X-minx)/K,1), round((maxy-Y)/K,1))
def tdir(x,y,ux,uy):
    a=tx(x,y); b=tx(x+ux*200,y+uy*200); dx,dy=b[0]-a[0],b[1]-a[1]; L=math.hypot(dx,dy) or 1
    return round(dx/L,3),round(dy/L,3)
outline=[]
for p in polys:
    ps=p.simplify(25)
    outline.append([c for xy in ps.exterior.coords for c in tx(*xy)])

# ---- transects
p0=pd.read_pickle(f'{W}/corse_P0.pkl'); p2=pd.read_pickle(f'{W}/corse_P2.pkl')
keep=['ID_TRACE','WLS','EPR','diagramme','DtTDCvx','DtTDCrc','Amplitd','NDate','Duree']
t=p0[['ID_TRACE','Loc','NAxe','NTrace','code_insee','geomorph','geol','geometry']+[k for k in keep if k!='ID_TRACE']].copy()
t=t.rename(columns={k:k+'_0' for k in keep if k!='ID_TRACE'})
t=t.merge(p2[keep].rename(columns={k:k+'_2' for k in keep if k!='ID_TRACE'}),on='ID_TRACE',how='left')
t=gpd.GeoDataFrame(t,geometry='geometry',crs=2154)
t=t.sort_values(['Loc','NAxe','NTrace']).reset_index(drop=True)

cent=t.geometry.centroid
t['px']=cent.x; t['py']=cent.y; t=pd.DataFrame(t.drop(columns='geometry'))
UX=np.zeros(len(t)); UY=np.zeros(len(t)); amb=0
for _,g in t.groupby(['Loc','NAxe'],sort=False):
    idx=g.index.values; X=g.px.values; Y=g.py.values; n=len(idx)
    sc=np.zeros(n); nx=np.zeros(n); ny=np.zeros(n)
    for i in range(n):
        a,b=max(0,i-3),min(n-1,i+3)
        tx_,ty_=X[b]-X[a],Y[b]-Y[a]; L=math.hypot(tx_,ty_)
        if L==0: tx_,ty_,L=1,0,1
        nx[i],ny[i]=ty_/L,-tx_/L
        s_=0
        for d in (60,150,400,1000,2500):
            s_+=landp.contains(sg.Point(X[i]-nx[i]*d,Y[i]-ny[i]*d))-landp.contains(sg.Point(X[i]+nx[i]*d,Y[i]+ny[i]*d))
        sc[i]=s_
    # smooth sign over neighbours (normals of neighbours are nearly parallel)
    sgn=np.array([np.sign(sc[max(0,i-6):i+7].sum()) or 1 for i in range(n)])
    if (sc==0).all(): amb+=n
    UX[idx]=nx*sgn; UY[idx]=ny*sgn
t['ux']=UX; t['uy']=UY
print('ambiguous',amb)

# ---- zones (nearest centre along the coast)
from pyproj import Transformer
T=Transformer.from_crs(4326,2154,always_xy=True)
ZONES=[('cap','Cap Corse',9.42,42.88),('bastia','Bastia et la Marana',9.46,42.62),('casinca','Casinca et Costa Verde',9.54,42.38),
 ('plaine','Plaine orientale',9.50,42.02),('pv','Golfe de Porto-Vecchio',9.32,41.62),('bonif',"Bonifacio et l'Extrême-Sud",9.12,41.43),
 ('valinco','Valinco et Sartenais',8.83,41.62),('ajaccio',"Golfe d'Ajaccio",8.72,41.88),('sagone','Sagone et Cargèse',8.64,42.10),
 ('porto','Golfe de Porto',8.62,42.30),('balagne','Balagne',8.82,42.58),('agriates','Agriates et Saint-Florent',9.18,42.70)]
ZC=np.array([T.transform(lo,la) for _,_,lo,la in ZONES])
t['zone']=np.argmin((t.px.values[:,None]-ZC[None,:,0])**2+(t.py.values[:,None]-ZC[None,:,1])**2,axis=1)
def zone_of(px,py): return int(np.argmin((ZC[:,0]-px)**2+(ZC[:,1]-py)**2))
def r2(v): return None if v is None or (isinstance(v,float) and math.isnan(v)) else round(float(v),2)
CATS=['Recul','Avancée','Non perceptible','Zone avec ouvrages','Zone portuaire','Traits de côte manquants']
def sections(N):
    out=[]
    for (loc,ax),g in t.groupby(['Loc','NAxe'],sort=False):
        g=g.reset_index(drop=True)
        # split on gaps
        gap=np.hypot(np.diff(g.px),np.diff(g.py)); brk=np.r_[0,np.cumsum(gap>200)]
        for _,gg in g.groupby(brk):
            for i in range(0,len(gg),N):
                s=gg.iloc[i:i+N]
                if len(s)<max(2,N//3) and out: pass
                ux,uy=s.ux.mean(),s.uy.mean(); L=math.hypot(ux,uy) or 1
                x,y=tx(s.px.mean(),s.py.mean()); ddx,ddy=tdir(s.px.mean(),s.py.mean(),ux/L,uy/L)
                rec={'x':x,'y':y,'dx':ddx,'dy':ddy,'n':len(s),'z':int(s.zone.mode().iloc[0])}
                for P in ('0','2'):
                    d=s['diagramme_'+P]; w=s['WLS_'+P]
                    rr=w[(d=='Recul')]; aa=w[(d=='Avancée')]
                    rec['r'+P]=r2(-rr.min()) if len(rr) else 0
                    rec['a'+P]=r2(aa.max()) if len(aa) else 0
                    rec['nr'+P]=int(len(rr))
                    rec['c'+P]=[int((d==c).sum()) for c in CATS]
                    am=s.loc[d=='Recul','Amplitd_'+P]
                    rec['m'+P]=r2(am.max()) if len(am) else None
                    dv=s['DtTDCvx_'+P].dropna(); dr=s['DtTDCrc_'+P].dropna()
                    rec['y'+P]=[str(dv.min())[:4] if len(dv) else None, str(dr.max())[:4] if len(dr) else None]
                com=s.code_insee.mode().iloc[0]
                rec['com']=names.get(com,com); rec['insee']=com
                rec['geo']=s.geomorph.mode().iloc[0]
                rec['id']=f"{s.ID_TRACE.iloc[0]} → {s.ID_TRACE.iloc[-1]}" if len(s)>1 else s.ID_TRACE.iloc[0]
                out.append(rec)
    return out
xl=sections(40); coarse=sections(20); fine=sections(4)
# per-transect status dots (for the coast strip)
def cat(d):
    return CATS.index(d) if isinstance(d,str) and d in CATS else 5
def sr(d,w): return round(float(w),2) if d in ('Recul','Avancée') and w==w else 0
def sm(d,w,du): return round(float(w)*float(du),1) if d in ('Recul','Avancée') and w==w and du==du else 0
# [x, y, catégorie 2000-2020, taux 2000-2020, taux 1950-2020, dx, dy, zone, distance 2000-2020 (m), distance 1950-2020 (m)] ; négatif = recul
strip=[[*tx(a,b),cat(d2),sr(d2,w2),sr(d0,w0),*tdir(a,b,ux,uy),int(z),sm(d2,w2,u2),sm(d0,w0,u0)] for a,b,d2,w2,d0,w0,ux,uy,z,u2,u0 in zip(t.px,t.py,t.diagramme_2,t.WLS_2,t.diagramme_0,t.WLS_0,t.ux,t.uy,t.zone,t.Duree_2,t.Duree_0)]
stats={'n':len(t),'km':round(len(t)*0.05),'cats0':[int((t.diagramme_0==c).sum()) for c in CATS],'cats2':[int((t.diagramme_2==c).sum()) for c in CATS],
 'geo':t.geomorph.value_counts().to_dict()}
# top communes by recul transects P2
top=t[t.diagramme_2=='Recul'].groupby('code_insee').agg(n=('WLS_2','size'),mx=('WLS_2','min')).sort_values('n',ascending=False).head(10)
stats['top']=[[names.get(i,i),int(r.n),round(-float(r.mx),2)] for i,r in top.iterrows()]

zones=[]
for i,(zid,zn,_,_) in enumerate(ZONES):
    g=t[t.zone==i]; n=len(g)
    XY=np.array([tx(a,b) for a,b in zip(g.px,g.py)]); X=XY[:,0]; Y=XY[:,1]
    rec2=g[g.diagramme_2=='Recul']; rec0=g[g.diagramme_0=='Recul']
    worst=rec2.loc[rec2.WLS_2.idxmin()] if len(rec2) else None
    topc=rec2.groupby('code_insee').size().sort_values(ascending=False).head(3)
    zones.append({'id':zid,'name':zn,'n':int(n),'km':round(n*0.05),
      'bbox':[round(float(X.min()),1),round(float(Y.min()),1),round(float(X.max()),1),round(float(Y.max()),1)],
      'p2':round(len(rec2)/n,3),'p0':round(len(rec0)/n,3),'a2':round(float((g.diagramme_2=='Avancée').mean()),3),
      'np':round(float((g.diagramme_2=='Non perceptible').mean()),3),
      'beach':round(float(g.geomorph.isin(['Plages','Plages de poche','Embouchures']).mean()),3),
      'rock':round(float(g.geomorph.str.startswith('Falaises').mean()),3),
      'works':round(float((g.diagramme_2=='Zone avec ouvrages').mean()),3),
      'max2':round(-float(worst.WLS_2),2) if worst is not None else 0,'maxcom':names.get(worst.code_insee,worst.code_insee) if worst is not None else None,
      'med2':round(-float(rec2.WLS_2.median()),2) if len(rec2) else 0,
      'top':[[names.get(c,c),int(v)] for c,v in topc.items()]})
# ---- offshore decoration rings (distance from shore)
mp=sg.MultiPolygon(polys)
rings=[]
for d,tol in ((700,120),(2200,250),(5000,400),(9000,600)):
    b=mp.buffer(d,resolution=6).simplify(tol)
    geoms=b.geoms if hasattr(b,'geoms') else [b]
    rings.append([[c for xy in g.exterior.coords for c in tx(*xy)] for g in geoms if g.area>3e6])
T4=Transformer.from_crs(4326,2154,always_xy=True)
TOWNS={'Bastia':(9.4509,42.6977),'Ajaccio':(8.7369,41.9192),'Calvi':(8.7570,42.5675),'Porto-Vecchio':(9.2795,41.5912),'Bonifacio':(9.1592,41.3874),'Aléria':(9.5126,42.1028),"L'Île-Rousse":(8.9381,42.6343),'Propriano':(8.9036,41.6757),'Saint-Florent':(9.3028,42.6815),'Porto':(8.7044,42.2649),'Solenzara':(9.4022,41.8556),'Macinaggio':(9.4500,42.9620)}
towns=[[n,*tx(*T4.transform(*ll))] for n,ll in TOWNS.items()]
data={'towns':towns,'xl':xl,'K':K,'zones':zones,'rings':rings,'ox':minx,'oy':maxy,'W':round((maxx-minx)/K),'H':round((maxy-miny)/K),'outline':outline,'cats':CATS,'coarse':coarse,'fine':fine,'strip':strip,'stats':stats}
json.dump(data,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
print(len(coarse),len(fine),data['W'],data['H']); print(json.dumps(stats,ensure_ascii=False,indent=0))
