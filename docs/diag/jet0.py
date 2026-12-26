"""JET-0/1 (26 Dec): wind error of short global runs over the north Bay (18-25N, 82-93E), Nivar. usage: jet0.py file.npz ..."""
import sys,numpy as np,datetime as D
sys.path.insert(0,'/tmp/claude-0/disp/scripts/regional');import r5_era as R
S='/tmp/claude-0/s5/';E=np.load(S+'nivar_2020.npz',allow_pickle=True);et=list(E['times']);dec=lambda k,n:E[k][n]*float(E[k+'__scale'])+float(E[k+'__off']);G=np.meshgrid(np.arange(18,25.1),np.arange(82,93.1),indexing='ij')
def err(f,h):
    Z=np.load(f,allow_pickle=True);n=round(h*3600/float(Z['dt']));t0=D.datetime.strptime(str(Z['t0']),'%Y-%m-%dT%H');e=et.index((t0+D.timedelta(hours=h)).strftime('%Y%m%d%H'));ps=Z['ps'][n].astype(float);lp=np.log(np.maximum(.5*((Z['Ak'][1:]+Z['Ak'][:-1])[:,None,None]+(Z['Bk'][1:]+Z['Bk'][:-1])[:,None,None]*ps[None]),1));la,lo=Z['lat'].astype(float),Z['lon'].astype(float);o={}
    for c,w in(('u',1),('v',1),('T',1)):
        m=R.levels(Z[c][n].astype(float),lp);o[c]=[float((R.bil(la,lo,m[k].T,*G)-R.bil(E['lat'].astype(float),E['lon'].astype(float),dec(f'{c.lower()}{int(p/100)}',e),*G)).mean()) for k,p in enumerate(R.P)]
    return o
if __name__=='__main__':
    print('levels',[int(p/100) for p in R.P])
    for f in sys.argv[1:]:
        for h in(0,6,12):
            try: o=err(f,h)
            except IndexError: continue
            print('%-34s %2d h'%(f.split('/')[-2][-6:]+'/'+f.split('/')[-1],h),' | '.join(c+' '+' '.join('%5.1f'%q for q in o[c]) for c in o))
