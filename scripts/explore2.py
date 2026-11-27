import sys,glob,geopandas as gpd, pandas as pd
out=sys.argv[2]
for p in ['P0','P2']:
    f=glob.glob(sys.argv[1]+f'/{p}/*.shp')[0]
    g=gpd.read_file(f,engine='pyogrio')
    c=g[g['nom_dept'].isin(['Corse-du-Sud','Haute-Corse'])]
    c.rename(columns={'geom':'geomorph'}).to_pickle(out+f'/corse_{p}.pkl')
    print(p,len(c))
    r=c[c.diagramme=='Recul']
    print(r[['EPR','WLS','NDate','Duree','Amplitd']].describe())
    print(r[['EPR','WLS','Taux-let','legende2','Distance']].head(8).to_string())
    print(c[['Loc','NAxe']].drop_duplicates().shape, c.code_insee.nunique())
