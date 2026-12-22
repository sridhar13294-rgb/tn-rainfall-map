exec(open('/tmp/claude-0/wt/rain/_tmp/g7.py').read().split("if __name__=='__main__'")[0]);import datetime as DT
Z=np.load(R+'_tmp/lib5.npz');V3=[str(x) for x in Z['v3']];V2=[str(x) for x in Z['v2']];TT=[str(t) for t in Z['times']];Sx=dict(json.load(open(R+'data/cyclone/kaggle_cfg/lib84_cand2_sshr.json'))['variants'][0]['set'])
M=mm2.Model('T170',32,20.0,Sx)
for s,t0 in(('Gaja','2018-11-10T12'),('Mandous','2022-12-06T00')):
    k=TT.index(t0);g=DT.datetime.strptime(t0,'%Y-%m-%dT%H');p=[q for q in IB[s.upper()]['pts'] if q[0]==t0][0];st={}
    for nm,a in(('unset',None),('ana_hr',S+'hric_fields.npz')):
        M.S.pop('ana_hr',None)
        if a:M.S['ana_hr']=a
        x,cr=M.init({v:Z['f3'][k,V3.index(v)] for v in V3},Z['levs'],Z['lats'],Z['lons'],Z['f2'][k,V2.index('surface_pressure')],Z['f2'][k,V2.index('geopotential_at_surface')]/9.80616,Z['f2'][k,V2.index('sea_surface_temperature')],Z['f2'][k,V2.index('land_sea_mask')],storm=dict(lat=p[1],lon=p[2],vmax_kt=p[3] or 25.),when=g,**landinit.land_kwargs(Z['f2'][k],V2))
        M.build(g);c=RL.global_cols(M,x,(70.,97.,0.,25.));q=prof(c,p[1],p[2]);print(s,nm,q['vt'],q['c'],'finite',all(np.isfinite(c[z]).all() for z in 'Tquv'),flush=True)
        if nm=='unset':
            b=S+f'r5b2/lb_{s.lower()}.npz';L=np.load(b);print('   same as the stored GPU run save 0: max |du| %.3f m/s, |dT| %.3f K'%(np.abs(c['u']-L['u'][0]).max(),np.abs(c['T']-L['T'][0]).max()),flush=True)
