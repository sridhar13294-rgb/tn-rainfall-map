"""General weather exam for our model: 10-day forecasts from ERA5 starts (2020, every 5 days), scored against ERA5 with
the same code used for ECMWF's HRES (wxscore.py), so the two compare directly.
python wx2.py LIBM_WX_NPZ CONFIG_JSON CHUNK NCHUNK OUT_JSON
CONFIG: {"tag", "truth": wx_truth_2020.npz path, "grid", "dt_min", "days": 10, "ocean": path?, "variants": [{"name", "set"?}]}"""
import sys, os, json, time, datetime as dt, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..', 'analysis'))
import mm2, wxscore as WS, landinit
def sst_hr_from_pack(pack, when, out='/kaggle/working/_sst_hr.npz'):
    """9 Dec (F1-DNH): pull one start's ERA5 0.25 deg SST out of a pack (keys s<YYYYMMDDHH>) into a small file for mm2 S['sst_hr'];
    None (keep the library SST) when the start is not in the pack."""
    import numpy as _np
    z = _np.load(pack); k = 's' + when.strftime('%Y%m%d%H')
    if k not in z.files: print('sst_hr: start', k, 'not in pack - library SST kept', flush=True); return None
    _np.savez(out, sst=z[k], lat=z['lat'], lon=z['lon']); return out

LIB, CFG, CH, NCH, OUT = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
C = json.load(open(CFG)); ND = int(C.get('days', 10)); TRU = C['truth']
Z = dict(np.load(LIB)); TT = [str(t) for t in Z['times']]; V3 = [str(v) for v in Z['v3']]; V2 = [str(v) for v in Z['v2']]
TR = dict(np.load(TRU)); DI = {str(d): i for i, d in enumerate(TR['days'])}
KEYS = ['z500', 't850', 'mslp', 't2', 'rain24', 'u850', 'v850', 'u200', 'v200']
res = []; MODELS = {}; SST = {}
for n, key in enumerate(TT):
    if n % NCH != CH: continue
    t0 = dt.datetime.strptime(key, '%Y-%m-%dT%H'); k = TT.index(key); f3 = {v: Z['f3'][k, V3.index(v)] for v in V3}
    for var in (C.get('variants') or [dict(name='control')]):
        try:
            t = time.time()
            if var['name'] not in MODELS: MODELS[var['name']] = mm2.Model(var.get('grid', C.get('grid', 'T85')), var.get('layers', C.get('layers', 32)), C.get('dt_min'), var.get('set'))
            M = MODELS[var['name']]
            if C.get('ocean_ana_tpl'): M.S['ocean_ana'] = C['ocean_ana_tpl'].format(ymdh=t0.strftime('%Y%m%d%H'))   # S2-2 (7 Dec): per-start analysed ocean
            if C.get('sst_out'): M.S['sst_out'] = 1
            if C.get('flux_out'): M.S['flux_out'] = 1
            if C.get('sst_hr_pack'): M.S['sst_hr'] = sst_hr_from_pack(C['sst_hr_pack'], t0)   # F1-DNH (9 Dec)
            if C.get('sst_hr_tpl'): M.S['sst_hr'] = C['sst_hr_tpl'].format(ymdh=t0.strftime('%Y%m%d%H'))   # F1 (8 Dec): ERA5 0.25 deg start SST
            st, cr = M.init(f3, Z['levs'], Z['lats'], Z['lons'], Z['f2'][k, V2.index('surface_pressure')], Z['f2'][k, V2.index('geopotential_at_surface')] / 9.80616,
                            Z['f2'][k, V2.index('sea_surface_temperature')], Z['f2'][k, V2.index('land_sea_mask')], ocean=C.get('ocean'), when=t0,
                            **(landinit.land_kwargs(Z['f2'][k], V2) if C.get('land_init', True) else {}))
            M.build(t0); st = M.dfi(st)
            out = M.run_wx(st, cr, 24 * ND, 24)
            if not np.isfinite(out['mslp']).all(): raise RuntimeError('blew up')
            row = dict(start=t0.strftime('%Y-%m-%d'), var=var['name'], days={}, sec=0)
            for ld in range(1, ND + 1):
                v = (t0 + dt.timedelta(days=ld)).strftime('%Y-%m-%dT%H')
                if v not in DI: continue
                j = DI[v]; sc = {}
                for kk in KEYS:
                    if kk == 'rain24': f = out['rain'][ld] - out['rain'][ld - 1]
                    elif kk in out: f = out[kk][ld]
                    else: continue
                    o = TR['o_' + kk][j]; c = TR['c_' + kk][j]
                    if not np.isfinite(o).any(): continue
                    sc[kk] = WS.scores(WS.to_grid(f, M.lon, M.lat), o, c if np.isfinite(c).any() else None)
                row['days'][ld] = sc
            if C.get('sst_out'):                                                              # S2-2 (7 Dec): SST days 0/5/10, box 0-25N 40-100E (model grid)
                la_, lo_ = np.asarray(M.lat, float), np.asarray(M.lon, float) % 360; jj = (la_ >= -2) & (la_ <= 27); ii = (lo_ >= 38) & (lo_ <= 102)
                SST[t0.strftime('%Y%m%d') + '_' + var['name']] = np.stack([np.asarray(out['sst'][d])[ii][:, jj] for d in (0, 5, 10)]).astype(np.float32)
                SST['lat'], SST['lon'] = la_[jj], lo_[ii]
                for fk in ('acc_sw', 'acc_lw', 'acc_sh', 'acc_lh'):                                   # F2 (8 Dec): accumulated fluxes at days 0/5/10
                    if fk in out: SST[t0.strftime('%Y%m%d') + '_' + var['name'] + '_' + fk] = np.stack([np.asarray(out[fk][d])[ii][:, jj] for d in (0, 5, 10)]).astype(np.float32)
            row['sec'] = round(time.time() - t); res.append(row)
            print(row['start'], var['name'], 'sec', row['sec'], 'z500 rmse d1/d5/d10', [round(row['days'].get(d, {}).get('z500', {}).get('globe', {}).get('rmse', -1), 1) for d in (1, 5, 10)], flush=True)
        except Exception as e:
            import traceback; traceback.print_exc(); res.append(dict(start=key, var=var['name'], err=repr(e)[:300])); print(key, var['name'], 'FAILED', repr(e)[:300], flush=True)
    json.dump(res, open(OUT, 'w'))
    if SST: np.savez_compressed(OUT.replace('.json', '_sst.npz'), **SST)
json.dump(res, open(OUT, 'w'))
