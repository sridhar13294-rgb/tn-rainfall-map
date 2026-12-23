import pickle,numpy as np
O=pickle.load(open('/tmp/claude-0/wt/rain/_tmp/ga.pkl','rb'))
for k in('tw3','rh7','rh5','vt850','vt500','C','shear'):
    print(k,{s[:5]:[(r['h'],round(float(r['mod_own'][k]-r['era'][k]),1)) for r in O[s] if 'mod_own' in r and r['h']<=72] for s in O})
