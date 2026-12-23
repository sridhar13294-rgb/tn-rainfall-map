W='/tmp/claude-0/wt/deep/scripts/regional/tests/t_tcbl.py';src=open(W).read()
src=src.replace("('V60 RH95', 60, .95, 0)","('V40 RH90', 40, .90, 0), ('V40 RH85', 40, .85, 0), ('V60 RH95', 60, .95, 0)").replace("d['ust'], d['E'], d['H'], hist","d['ust'], d['q_bl'], d['H'], hist").replace("LE=float(2.5e6 * E[i, 0])","qbl=float((E[(pc/ps0>.82)&(pc/ps0<.95), i, 0]*np.diff(pw)[(pc/ps0>.82)&(pc/ps0<.95)]).sum()/np.diff(pw)[(pc/ps0>.82)&(pc/ps0<.95)].sum()*8.64e7)")
g={'__file__':W,'__name__':'x'};exec(compile(src,W,'exec'),g)
for o in({},{'bl_vh':1},{'bl_vh':2}):
    r=g['run'](o)[0];print(o,'trade q tendency g/kg/day %.2f'%r['trade 8']['qbl'],{k:(round(r[k]['hbl']),round(r[k]['angle'],1),round(r[k]['K500'],1)) for k in('V40 RH95','V40 RH90','V40 RH85')})
