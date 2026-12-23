"""dry run of r5_ls.py global with a stub global model: argument, tag and stop logic only"""
import sys, types, os, json, numpy as np, contextlib, io
R='/tmp/claude-0/wt/rain/scripts/regional/r5_ls.py'; W='/tmp/claude-0/wt/rain/_tmp/stub/'
src=open(R).read().replace('/kaggle/working/',W); old=__import__('subprocess').run(['git','-C','/tmp/claude-0/wt/rain','show','HEAD:scripts/regional/r5_ls.py'],capture_output=True,text=True).stdout.replace('/kaggle/working/',W)
calls=[]
class Mdl:
    def __init__(s,*a): calls.append(('Model',str(a)[:60])); s.S={'bucket':.15}; s.doy0=1; s.utc0=0
    def init(s,f3,levs,lats,lons,*f,storm='UNSET',when=None,**k): calls.append(('init storm',storm,'when',str(when),'sst_hr' in s.S)); return 0,{}
    def build(s,g): calls.append(('build',str(g)))
    def dfi(s,x): return x
mm=types.ModuleType('mm2'); mm.Model=Mdl; sys.modules['mm2']=mm
li=types.ModuleType('landinit'); li.land_kwargs=lambda *a:{}; sys.modules['landinit']=li
rl=types.ModuleType('r5_link'); rl.global_lbc=lambda *a:dict(ps=np.zeros((2,3,3))); sys.modules['r5_link']=rl
T=['2015-11-28T00','2022-12-06T00','2022-12-04T00']; V2=['surface_pressure','geopotential_at_surface','sea_surface_temperature','land_sea_mask']
np.savez(W+'lib.npz',times=np.array(T),v3=np.array(['temperature']),v2=np.array(V2),f3=np.zeros((3,1,2,3,4)),f2=np.ones((3,4,3,4)),levs=np.arange(2),lats=np.arange(3),lons=np.arange(4))
np.savez(W+'sst.npz',lat=np.arange(3),lon=np.arange(4),s2015112800=np.ones((3,4)),s2022120600=np.ones((3,4)))
json.dump({'variants':[{'set':{}}],'sst_hr_pack':W+'sst.npz'},open(W+'cfg.json','w'))
def run(code,name,env):
    calls.clear(); [os.environ.pop(k,None) for k in('R5_NOSTORM','R5_T0')]; os.environ.update(env); sys.argv=['r5_ls.py','global',W+'lib.npz',W+'cfg.json',name,'120',W+'lb.npz']; b=io.StringIO(); e=None
    if os.path.exists(W+'lb.npz'): os.remove(W+'lb.npz')
    try:
        with contextlib.redirect_stdout(b): exec(compile(code,'r5_ls','exec'),{'__file__':R,'__name__':'__main__'})
    except SystemExit as x: e=x.code
    except Exception as x: e=repr(x)
    z=np.load(W+'lb.npz') if os.path.exists(W+'lb.npz') else None
    return dict(calls=list(calls),exit=e,tags={k:str(z[k]) for k in z.files if k in('storm','t0','nostorm')} if z else None)
a=run(old,'Mandous',{'R5_T0':'2022-12-06T00'});b=run(src,'Mandous',{'R5_T0':'2022-12-06T00'});print('storm path unchanged:',a==b,b)
print('no storm:',run(src,'chennai_2015_dec',{'R5_NOSTORM':'1','R5_T0':'2015-11-28T00'}))
print('no storm, SST missing:',run(src,'x',{'R5_NOSTORM':'1','R5_T0':'2022-12-04T00'}))
print('no storm, no start time:',run(src,'x',{'R5_NOSTORM':'1'}))
