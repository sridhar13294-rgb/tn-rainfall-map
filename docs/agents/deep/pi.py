# sizes of candidate causes: gradient-wind pressure deficit scales with V^2 (V^2 ~ Ck/Cd (Ts-To)/To dk, Emanuel form); base = Nivar 48 h: dP 50 hPa
import numpy as np
qs=lambda T,p:.622*(e:=611.2*np.exp(17.67*(T-273.15)/(T-29.65)))/(p-.378*e)
SST,Ta,RH,p=301.8,299.8,.82,98000.;To=203.
dk=lambda s,ds=0:1004.6*(s-Ta)+2.5e6*(.98*qs(s,p)-RH*qs(Ta,p))
V=lambda s,ck=1.2,cd=2.4,dh=0:np.sqrt((s-To)/(To if dh else s)*ck/cd*dk(s))
b=V(SST)**2;print('PI wind (no diss. heating) %.0f m/s'%V(SST))
for n,x in {'1 K cooler sea under the core':V(SST-1)**2/b,'cd at z1 capped at 10-m value (Cd 3.0 -> 2.4)':V(SST,cd=2.4)**2/V(SST,cd=3.0)**2,'dissipative heating added':V(SST,dh=1)**2/b,'Ck -10 %':.9}.items(): print('%-48s V2 ratio %.2f -> dP %+.0f hPa on a 50 hPa storm (minus = shallower)'%(n,x,50*(x-1)))
R=20/3600.;print('rain water load at 20 mm/h, 6 m/s fall, 5 km deep: %.1f kg/m2 = %.2f hPa'%(R/6*5000,R/6*5000*9.8/100))
# rain -> mean heating inside 100 km vs R-CLIPER
for t,m,o in(('TS stage 24-36 h',57,19),('hurricane stage 48-60 h',140,76)): print(t,'model %d mm/6h in 100 km vs R-CLIPER ~%d (inside 50 km): ratio %.1f'%(m,o,m/o))
