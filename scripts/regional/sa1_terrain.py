"""SA-1a (registered 16 Dec 16:50): current 9 km terrain (ERA5 0.25 deg, bilinear + lowpass(6), as r5_link.domain) vs
NOAA ETOPO 2022 30" averaged over each 9 km cell (+ the same lowpass). Usage: sa1_terrain.py reg_oro_era5.npz reg_oro_etopo30s.npz OUT.json"""
import sys, json, numpy as np
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import r3d, r5_link as L
era, eto, out = sys.argv[1:4]
mp = r3d.mercator(75.0, 5.0, 206, 188, 9000.0); LON, LAT = np.meshgrid(mp['lon'], mp['lat'], indexing='ij')
O = np.load(era)
hs_raw = L.bilinear(O['lat'], O['lon'], O['zs'], LAT, LON); hs_cur = np.maximum(L.lowpass(np.maximum(hs_raw, 0), 6), 0)
lsm_cur = L.bilinear(O['lat'], O['lon'], O['lsm'], LAT, LON) >= 0.5
E = np.load(eto); ela, elo, ez = E['lat'], E['lon'], E['z'].astype(float)
# cell mean: assign each 30" point to its nearest 9 km cell (cell edges halfway between centres)
lo_e = np.concatenate([[mp['lon'][0] - 0.5 * (mp['lon'][1] - mp['lon'][0])], 0.5 * (mp['lon'][1:] + mp['lon'][:-1]), [mp['lon'][-1] + 0.5 * (mp['lon'][-1] - mp['lon'][-2])]])
la_e = np.concatenate([[mp['lat'][0] - 0.5 * (mp['lat'][1] - mp['lat'][0])], 0.5 * (mp['lat'][1:] + mp['lat'][:-1]), [mp['lat'][-1] + 0.5 * (mp['lat'][-1] - mp['lat'][-2])]])
ix = np.searchsorted(lo_e, elo) - 1; iy = np.searchsorted(la_e, ela) - 1
okx = (ix >= 0) & (ix < 206); oky = (iy >= 0) & (iy < 188)
Zs = ez[np.ix_(oky, okx)]; IX = ix[okx][None, :].repeat(oky.sum(), 0); IY = iy[oky][:, None].repeat(okx.sum(), 1)
idx = (IX * 188 + IY).ravel()
cnt = np.bincount(idx, minlength=206 * 188).reshape(206, 188)
landf = np.bincount(idx, (Zs > 0).ravel().astype(float), minlength=206 * 188).reshape(206, 188) / np.maximum(cnt, 1)
hsum = np.bincount(idx, np.maximum(Zs, 0).ravel(), minlength=206 * 188).reshape(206, 188)
hmax = np.full(206 * 188, 0.0); np.maximum.at(hmax, idx, np.maximum(Zs, 0).ravel()); hmax = hmax.reshape(206, 188)
h_new_raw = hsum / np.maximum(cnt, 1); h_new = np.maximum(L.lowpass(h_new_raw, 6), 0); lsm_new = landf >= 0.5
sdor9 = None
land = lsm_new | lsm_cur
def box(a, la0, la1, lo0, lo1): m = (LAT >= la0) & (LAT <= la1) & (LON >= lo0) & (LON <= lo1); return float(a[m].max())
coast = np.zeros_like(lsm_new)
for di in (-1, 0, 1):
    for dj in (-1, 0, 1): coast |= np.roll(np.roll(lsm_new, di, 0), dj, 1) != lsm_new
tnap = coast & (LAT >= 8) & (LAT <= 19.5) & (LON >= 77) & (LON <= 87) & (cnt > 0)
r = dict(n_cells=int(cnt.size), cells_no_data=int((cnt == 0).sum()),
         rms_land_raw=float(np.sqrt(np.mean((hs_raw.clip(0) - h_new_raw)[land] ** 2))),
         rms_land_model=float(np.sqrt(np.mean((hs_cur - h_new)[land] ** 2))),
         wghats_crest_cur=box(hs_cur, 10, 13, 75, 78), wghats_crest_new=box(h_new, 10, 13, 75, 78), wghats_crest_newraw=box(h_new_raw, 10, 13, 75, 78),
         eghats_crest_cur=box(hs_cur, 13, 19, 78, 84), eghats_crest_new=box(h_new, 13, 19, 78, 84), eghats_crest_newraw=box(h_new_raw, 13, 19, 78, 84),
         peak_true_wghats=box(hmax, 10, 13, 75, 78), peak_true_eghats=box(hmax, 13, 19, 78, 84),
         coast_cells=int(tnap.sum()), coast_disagree=float(np.mean(lsm_cur[tnap] != lsm_new[tnap])),
         land_disagree_all=float(np.mean(lsm_cur != lsm_new)))
r['cause'] = bool(r['rms_land_model'] > 100 or r['wghats_crest_new'] - r['wghats_crest_cur'] > 300 or r['eghats_crest_new'] - r['eghats_crest_cur'] > 300 or r['coast_disagree'] > 0.10)
json.dump(r, open(out, 'w'), indent=1); print(json.dumps(r, indent=1))
np.savez_compressed(out.replace('.json', '_fields.npz'), hs_cur=hs_cur.astype(np.float32), h_new=h_new.astype(np.float32), h_new_raw=h_new_raw.astype(np.float32),
                    lsm_cur=lsm_cur, lsm_new=lsm_new, landf=landf.astype(np.float32), hmax=hmax.astype(np.float32), lat=LAT.astype(np.float32), lon=LON.astype(np.float32))
