"""Past-storm test of model version 2 (mm2.py).  python hind2.py LIBM_NPZ CONFIG_JSON CHUNK NCHUNK OUT_JSON
CONFIG: {"tag", "grid", "dt_min", "hours", "storms": [names] or null, "nchunk", "variants": [{"name", "grid"?, "bogus"?, "dfi"?, "set"?}]}"""
import sys, os, json, time, datetime as dt, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..', 'analysis'))
import mm2, ourens as O, landinit
def sst_hr_from_pack(pack, when, out='/kaggle/working/_sst_hr.npz'):
    """9 Dec (F1-DNH): pull one start's ERA5 0.25 deg SST out of a pack (keys s<YYYYMMDDHH>) into a small file for mm2 S['sst_hr'];
    None (keep the library SST) when the start is not in the pack."""
    import numpy as _np
    z = _np.load(pack); k = 's' + when.strftime('%Y%m%d%H')
    if k not in z.files: print('sst_hr: start', k, 'not in pack - library SST kept', flush=True); return None
    _np.savez(out, sst=z[k], lat=z['lat'], lon=z['lon']); return out

LIB, CFG, CH, NCH, OUT = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
C = json.load(open(CFG)); NCH = C.get('nchunk', NCH)
if CH >= NCH: json.dump([], open(OUT, 'w')); sys.exit(0)
Z = dict(np.load(LIB)); TT = [str(t) for t in Z['times']]; V3 = [str(v) for v in Z['v3']]; V2 = [str(v) for v in Z['v2']]
PATCH = (dict(np.load(C['patch25'])) if (C.get('patch25') and os.path.exists(C['patch25'])) else None)            # 1 Dec: 0.25-deg storm boxes (cyc_patch.py)
def at(P0, t, k=None):
    for a, b in zip(P0, P0[1:]):
        if a[0] <= t <= b[0]:
            f = (t - a[0]).total_seconds() / max(1, (b[0] - a[0]).total_seconds())
            return tuple(a[i] + f * (b[i] - a[i]) if a[i] is not None and b[i] is not None else (a[i] or b[i]) for i in (1, 2, 3))
    return None
storms = [s for s in (json.load(open(C['list'])) if C.get('list') else O.LIBL) if (not C.get('basins') or s.get('basin', 'BB') in C['basins']) and (not C.get('storms') or s['name'] in C['storms'])]; res = []
ALL = (json.load(open(C['list'])) if C.get('list') else O.LIBL) if C.get('systems') else []
storms = storms[::int(C.get('every', 1))]                                                       # quick tests: every n-th storm
MODELS = {}
for i, s in enumerate(storms):
    if i % NCH != CH: continue
    g = O.gen_time(s); key = g.strftime('%Y-%m-%dT%H')
    if key not in TT: continue
    k = TT.index(key); P0 = O.path_of(s); st0 = at(P0, g)
    if not st0: continue
    f3 = {v: Z['f3'][k, V3.index(v)] for v in V3}
    LATS_, LONS_, F2k = Z['lats'], Z['lons'], Z['f2'][k]
    PK = s['name'] + '|' + key
    if C.get('patch25') and PATCH is not None and (PK + '|f3') in PATCH:
        # patch25 (1 Dec, Tracks 5-why INPUT: the library is ERA5 at 1.5 deg): global start interpolated to 0.5 deg, then the 0.25-deg ERA5 box around
        # the storm (cyc_patch.py) blended in with a 2-deg linear rim; surface pressure and surface geopotential from the same box, other 2-D fields from 1.5 deg
        from scipy.interpolate import RegularGridInterpolator as RGI
        la5 = np.arange(-90.0, 90.01, 0.5); lo5 = np.arange(0.0, 360.0, 0.5); L5a, L5o = np.meshgrid(la5, lo5, indexing='ij')
        la1 = np.asarray(Z['lats'], float); lo1 = np.asarray(Z['lons'], float); lo1w = np.concatenate([lo1, [lo1[0] + 360.0]])
        def up(X):                                                                                # [..., lat, lon] 1.5 deg -> 0.5 deg (bilinear, periodic lon)
            X = np.asarray(X, np.float32); Xw = np.concatenate([X, X[..., :1]], -1); sh = X.shape[:-2]; Xf = Xw.reshape((-1,) + Xw.shape[-2:])
            return np.stack([RGI((la1, lo1w), x)(np.stack([L5a.ravel(), L5o.ravel()], -1)).reshape(L5a.shape) for x in Xf]).reshape(sh + L5a.shape).astype(np.float32)
        pf3 = PATCH[PK + '|f3']; pla = PATCH[PK + '|lat'].astype(float); plo = PATCH[PK + '|lon'].astype(float)
        i0 = int(round((pla[0] + 90.0) / 0.5)); j0 = int(round((plo[0] % 360.0) / 0.5)); nn = (len(pla) + 1) // 2
        ii = i0 + np.arange(nn); jj = (j0 + np.arange(nn)) % len(lo5)
        dd = np.minimum.outer(np.minimum(np.arange(nn), nn - 1 - np.arange(nn)), np.minimum(np.arange(nn), nn - 1 - np.arange(nn))) * 0.5
        wb = np.clip(dd / 2.0, 0.0, 1.0).astype(np.float32)                                     # 0 at the box edge -> 1 at 2 deg inside
        def blend(X5, P25):
            X5 = X5.copy(); sub = X5[..., ii[:, None], jj[None, :]]; X5[..., ii[:, None], jj[None, :]] = wb * P25[..., ::2, ::2] + (1 - wb) * sub; return X5
        f3 = {v: blend(up(f3[v]), pf3[n]) for n, v in enumerate(V3)}
        F2k = up(F2k); F2k[V2.index('surface_pressure')] = blend(F2k[V2.index('surface_pressure')], PATCH[PK + '|ps'])
        F2k[V2.index('geopotential_at_surface')] = blend(F2k[V2.index('geopotential_at_surface')], PATCH[PK + '|zs'])
        LATS_, LONS_ = la5, lo5; print('patch25 blended', PK, flush=True)
    for var in (C.get('variants') or [dict(name='control')]):
        try:
            t = time.time()
            if var['name'] not in MODELS:                                                         # one compiled model per variant for the whole job
                MODELS[var['name']] = mm2.Model(var.get('grid', C.get('grid', 'T170')), var.get('layers', 32), var.get('dt_min', C.get('dt_min', 30.0)), var.get('set'))
            M = MODELS[var['name']]
            if C.get('sst_hr_pack'): M.S['sst_hr'] = sst_hr_from_pack(C['sst_hr_pack'], g)   # F1-DNH (9 Dec)
            storm = dict(lat=st0[0], lon=st0[1], vmax_kt=st0[2] or 25.0) if var.get('bogus', True) else None
            state, carry = M.init(f3, Z['levs'], LATS_, LONS_, F2k[V2.index('surface_pressure')], F2k[V2.index('geopotential_at_surface')] / 9.80616,
                                  F2k[V2.index('sea_surface_temperature')], F2k[V2.index('land_sea_mask')], storm=storm, ocean=C.get('ocean'), when=g,
                                  **(landinit.land_kwargs(F2k, V2) if C.get('land_init', True) else {}))
            M.build(g, split=var.get('split', C.get('split', False))); print('built', round(time.time() - t), flush=True)
            if var.get('dfi', True): state = M.dfi(state); print('dfi done', round(time.time() - t), flush=True)
            out = M.run(state, carry, C.get('hours', 120), box=tuple(C.get('box', (30.0, 120.0, -42.0, 35.0))))
            if not np.isfinite(out['mslp']).all(): raise RuntimeError('model blew up')
            trk = M.track(out, st0[0], st0[1])
            dlm = []; lay = []; vtan = []                                                                  # 28 Nov (Tracks 5-why): model deep-layer mean wind, 200-600 km ring around the tracked centre
            LOb, LAb = np.meshgrid(M.blon, M.blat, indexing='ij')
            for p in trk:
                i = int(round(p[0] / 6))
                if p[0] % 12 or i >= out['udlm'].shape[0]: continue
                dd = np.hypot(LAb - p[1], ((LOb - p[2] + 180) % 360 - 180) * np.cos(np.radians(p[1]))) * 111.2; m = (dd >= 200) & (dd <= 600)
                if m.any(): dlm.append((p[0], round(float(out['udlm'][i][m].mean()), 2), round(float(out['vdlm'][i][m].mean()), 2)))
                if 'ulay' in out:                                                                    # 29 Nov (Tracks vortex depth): azimuthal-mean tangential wind 100-300 km per layer
                    dxk = ((LOb - p[2] + 180) % 360 - 180) * np.cos(np.radians(p[1])) * 111.2; dyk = (LAb - p[1]) * 111.2; mt = (dd >= 100) & (dd <= 300); sg = 1.0 if p[1] >= 0 else -1.0
                    if mt.any(): vtan.append((p[0], [round(float((sg * (-out['ulay'][i][k] * dyk + out['vlay'][i][k] * dxk) / np.maximum(dd, 1.0))[mt].mean()), 2) for k in range(out['ulay'].shape[1])]))
                if m.any() and 'ulay' in out: lay.append((p[0], [[round(float(out['ulay'][i][k][m].mean()), 2), round(float(out['vlay'][i][k][m].mean()), 2)] for k in range(out['ulay'].shape[1])]))   # 29 Nov: ring wind per layer
            rcen = []                                                                             # 30 Nov (Tracks propagation): 12-h rain centroid offset (km east/north) within 400 km of the centre at mid-time
            P6 = {q[0]: q for q in trk}
            for h in range(0, int(C.get('hours', 120)) - 11, 12):
                i0, i1 = h // 6, (h + 12) // 6
                if (h + 6) not in P6 or i1 >= out['rain'].shape[0]: continue
                c = P6[h + 6]; rr = np.asarray(out['rain'][i1] - out['rain'][i0], float)
                dxk = ((LOb - c[2] + 180) % 360 - 180) * np.cos(np.radians(c[1])) * 111.2; dyk = (LAb - c[1]) * 111.2; mk = np.hypot(dxk, dyk) <= 400
                w = np.where(mk, np.maximum(rr, 0), 0); tw = float(w.sum())
                if tw > 0: rcen.append((h, round(float((w * dxk).sum() / tw), 1), round(float((w * dyk).sum() / tw), 1), round(float(rr[mk].mean()), 3)))
            res.append(dict(name=s['name'], season=s['season'], basin=s.get('basin', 'BB'), var=var['name'], t0=key, real=[((p[0] - g).total_seconds() / 3600, p[1], p[2], p[3]) for p in P0],
                            truth=O.segment(*s['lf']) if s['lf'] else 'no landfall', truth_lf=s['lf'], trk=trk, dlm=dlm, lay=lay, vtan=vtan, rcen=rcen, sec=round(time.time() - t)))
            if C.get('systems'):                                                                  # test #9: every system the model holds, vs every real storm alive then
                res[-1]['systems'] = mm2.track_all(M, out, **C.get('sys_kw', {}))
                g1 = g + dt.timedelta(hours=C.get('hours', 120))
                res[-1]['others'] = [dict(name=o['name'], pts=[((p[0] - g).total_seconds() / 3600, p[1], p[2], p[3]) for p in O.path_of(o) if g <= p[0] <= g1])
                                     for o in ALL if o is not s and o.get('basin', 'BB') in ('BB', 'AS') and any(g <= p[0] <= g1 for p in O.path_of(o))]
            print(s['name'], s['season'], var['name'], 'sec', round(time.time() - t), trk[::4], flush=True)
        except Exception as e:
            import traceback; traceback.print_exc()
            res.append(dict(name=s['name'], season=s['season'], basin=s.get('basin', 'BB'), var=var['name'], err=repr(e)[:400])); print(s['name'], var['name'], 'FAILED', repr(e)[:400], flush=True)
json.dump(res, open(OUT, 'w'), default=float)
