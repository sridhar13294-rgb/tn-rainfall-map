exec(open('/tmp/claude-0/wt/rain/_tmp/a.py').read());import pickle
O=pickle.load(open(R+'_tmp/g5.pkl','rb'))
print('hourly mean moisture convergence into 300 km, mm/h, by layer; rain mm/h')
for s in ST:
    r=O[s]['rec'];print(s);print('  total ',[round(r[h]['mean'],1) for h in(0,1,2,3,4,6,8,10,12,15,18,21,24,30,36)]);print('  <850  ',[round(r[h]['m_sfc-850'],1) for h in(0,1,2,3,4,6,8,10,12,15,18,21,24,30,36)]);print('  rain  ',[round(float(O[s]['rn'][h]),1) for h in(0,1,2,3,4,6,8,10,12,15,18,21,24,30,36)])
