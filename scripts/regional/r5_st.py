"""R5 build checks ST-1 / ST-2 (registered 15 Dec 21:41 IST; ST-2 measure fixed 16 Dec before the run).
A REAL global start (adopted global set-up, lib84_cand2_sshr variant, as hind2.py: M.init with the storm relocation, build,
DFI) -> global columns in 70-97 E x 0-25 N -> the 9 km development grid (r5_link.to_regional).
ST-1: interior points (>= 10 from the edge): mean |T_regional - T_global| at 850 and 500 hPa <= 0.5 K (both from the
      same columns, linear in ln p); mean |ps_regional - ps_global| <= 1 hPa where the regional terrain <= 500 m.
ST-2: 1 h regional dynamics from that start (no physics; boundaries held at the start state through the 5-point zone;
      dt 36 s, ns 4, Smagorinsky 0.25 + w damping; float64): the first-hour mean of the interior domain-mean
      |d(mu)/dt| (dry surface pressure, 3.6-min differences) <= 3 hPa/h.
usage: R3D_X64=0 python r5_st.py global LIB CFG STORM COLS_NPZ      (global start, float32 as hind2)
       python r5_st.py regional COLS_NPZ ORO OUT                     (regional checks, float64)"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); MM = os.path.join(HERE, '..', 'cyclone', 'mm')
sys.path.insert(0, HERE); sys.path.insert(0, MM); sys.path.insert(0, os.path.join(HERE, '..', 'cyclone', 'analysis'))
STAGE = sys.argv[1]
import jax, jax.numpy as jnp
t0 = time.time()
if STAGE == 'global':
    LIB, CFG, STORM, COLS = sys.argv[2:6]
    import mm2, ourens as O, landinit
    import r5_link as L
    C_ = json.load(open(CFG)); var = C_['variants'][0]
    Z = dict(np.load(LIB)); TT = [str(t) for t in Z['times']]; V3 = [str(v) for v in Z['v3']]; V2 = [str(v) for v in Z['v2']]
    s_ = [s for s in O.LIBL if s['name'] == STORM][0]; g = O.gen_time(s_); key = g.strftime('%Y-%m-%dT%H'); k = TT.index(key)
    P0 = O.path_of(s_); st0 = next(((p[1], p[2], p[3]) for p in P0 if p[0] >= g), None)
    f3 = {v: Z['f3'][k, V3.index(v)] for v in V3}; F2k = Z['f2'][k]
    M = mm2.Model(var.get('grid', C_.get('grid', 'T170')), var.get('layers', 32), C_.get('dt_min', 20.0), var.get('set'))
    pk = C_.get('sst_hr_pack')
    if pk and os.path.exists(pk):                                   # as hind2.sst_hr_from_pack (F1-DNH, adopted)
        zz = np.load(pk); kk = 's' + g.strftime('%Y%m%d%H')
        if kk in zz.files:
            np.savez('/kaggle/working/_sst_hr.npz', sst=zz[kk], lat=zz['lat'], lon=zz['lon']); M.S['sst_hr'] = '/kaggle/working/_sst_hr.npz'
    storm = dict(lat=st0[0], lon=st0[1], vmax_kt=st0[2] or 25.0)
    state, carry = M.init(f3, Z['levs'], Z['lats'], Z['lons'], F2k[V2.index('surface_pressure')], F2k[V2.index('geopotential_at_surface')] / 9.80616,
                          F2k[V2.index('sea_surface_temperature')], F2k[V2.index('land_sea_mask')], storm=storm, when=g, **landinit.land_kwargs(F2k, V2))
    M.build(g); state = M.dfi(state)
    C = L.global_cols(M, state, (70.0, 97.0, 0.0, 25.0))
    # ST-2 5-why test (16 Dec 01:3x): the GLOBAL model's own dynamics-only surface-pressure tendency over the regional
    # interior box (76-91 E, 6-19 N), 3 steps of M.step (no physics, as the regional ST-2 run)
    M._carry = carry                                                 # M.step reads the carry (as in M.run)
    box = (76.0, 91.0, 6.0, 19.0); st_ = state; ps_prev = L.global_cols(M, st_, box)['ps']; gten = []
    for _ in range(3):
        st_ = M.step(st_); ps_now = L.global_cols(M, st_, box)['ps']
        gten.append(float(np.mean(np.abs(ps_now - ps_prev)) / M.dt_s * 3600 / 100)); ps_prev = ps_now
    print('global |dps/dt| hPa/h per step', gten, flush=True)
    M._carry = carry; ps1 = L.global_cols(M, M.step(state), (70.0, 97.0, 0.0, 25.0))['ps']   # first-step change, full box
    np.savez(COLS, **C, storm=STORM, t0=key, gten=np.array(gten), gdt=M.dt_s, gdps1=(ps1 - C['ps']) / M.dt_s * 36.0)  # hPa/h
    print('global columns saved', round(time.time() - t0), flush=True); sys.exit(0)
COLS, ORO, OUT = sys.argv[2:5]
import r3d, r5_link as L
C = dict(np.load(COLS)); res = dict(storm=str(C.pop('storm')), t0=str(C.pop('t0')))
if 'gten' in C: res['global_dpsdt_per_step'] = [float(x) for x in C.pop('gten')]; res['global_dt_s'] = float(C.pop('gdt'))
GD = C.pop('gdps1', None)
gr, mp, LON, LAT, info = L.domain(ORO)
s, aux = L.to_regional(C, gr, LAT, LON, latv=mp['latv']); print('regional start ready', round(time.time() - t0), flush=True)
nx, ny = gr['nx'], gr['ny']
nd = np.minimum(np.minimum(np.arange(nx), nx - 1 - np.arange(nx))[:, None], np.minimum(np.arange(ny), ny - 1 - np.arange(ny))[None, :])
inner = nd >= 10
# ---- ST-2 5-why test (16 Dec 02:00): the start's own column-mass tendency on the 9 km grid vs the global first step
if GD is not None:
    _, dmu0 = r3d.omega(jnp.asarray(s['U']), jnp.asarray(s['V']), gr); dmu0 = np.asarray(dmu0) * 36.0           # hPa/h
    gd = L.bilinear(C['lat'], C['lon'], np.swapaxes(GD, -1, -2), LAT, LON)
    bx = (nd >= 12)
    res['T0'] = dict(reg_abs=float(np.abs(dmu0)[bx].mean()), glob_abs=float(np.abs(gd)[bx].mean()),
                     corr=float(np.corrcoef(dmu0[bx], gd[bx])[0, 1]), reg_mean=float(dmu0[bx].mean()), glob_mean=float(gd[bx].mean()),
                     reg_sea=float(np.abs(dmu0)[bx & ~gr['land']].mean()), reg_land=float(np.abs(dmu0)[bx & gr['land']].mean()),
                     glob_sea=float(np.abs(gd)[bx & ~gr['land']].mean()), glob_land=float(np.abs(gd)[bx & gr['land']].mean()))
    print('T0', json.dumps(res['T0']), flush=True)
    np.savez(OUT.replace('.json', '_t0.npz'), dmu0=dmu0.astype(np.float32), gd=gd.astype(np.float32))
# ---- ST-1
d = r3d.diag(s, gr); p = np.asarray(d['p']); T = np.asarray(d['th']) * (p / r3d.P0) ** r3d.KAP
def at_p(F, lnp, target):                                          # per column, linear in ln p (lnp ascending required)
    out = np.full(F.shape[:-1], np.nan)
    for i in range(F.shape[0]):
        for j in range(F.shape[1]):
            out[i, j] = np.interp(np.log(target), lnp[i, j], F[i, j], left=np.nan, right=np.nan)
    return out
lnp_r = np.log(p[..., ::-1]); T_r = T[..., ::-1]                   # regional levels ground-first -> top-first (ascending ln p)
Tg = np.moveaxis(aux['T_h'], 0, -1); lnp_g = np.log(np.moveaxis(aux['pc_g'], 0, -1))
st1 = {}
for P in (85000.0, 50000.0):
    dT = np.abs(at_p(T_r, lnp_r, P) - at_p(Tg, lnp_g, P))
    st1[f'dT{int(P / 100)}'] = float(np.nanmean(dT[inner])); st1[f'dT{int(P / 100)}_max'] = float(np.nanmax(dT[inner]))
low = inner & (gr['hs'] <= 500.0)
dps = np.abs(aux['ps_r'] - aux['ps_g'])
st1['dps_hPa'] = float(dps[low].mean() / 100); st1['dps_hPa_max'] = float(dps[low].max() / 100)
dz = np.abs(gr['hs'] - aux['zs_g'])                                # information: split by terrain-height difference
st1['dps_hPa_dz<50m'] = float(dps[low & (dz < 50)].mean() / 100); st1['n_dz<50m'] = int((low & (dz < 50)).sum())
st1['PASS'] = bool(st1['dT850'] <= 0.5 and st1['dT500'] <= 0.5 and st1['dps_hPa'] <= 1.0)
res['ST1'] = st1; res['info'] = info; print('ST-1', json.dumps(st1), flush=True)
json.dump(res, open(OUT, 'w'), indent=1)
# ---- ST-2
dt, ns = 36.0, 4
gr['smag'] = 0.25; gr['smag_dt'] = dt; gr['wdamp'] = True; gr['wdamp_dt'] = dt
gr = r3d.set_lbc(gr, dt)
keys = ('mu', 'U', 'V', 'W', 'Th', 'phi', 'Qv')
SEAM = len(sys.argv) > 5 and sys.argv[5] == 'seam'                # ST-2 seam test (registered 16 Dec): wrap faces closed
if SEAM:
    gr['seam_wall'] = True; s = dict(s, U=jnp.asarray(s['U']).at[-1].set(0.0), V=jnp.asarray(s['V']).at[:, -1].set(0.0)); res['seam'] = True
B = {kk: jnp.asarray(s[kk]) for kk in keys}
s = r3d.refresh_slope(dict(s), gr); s.update(B0=B, B1=B, tb=jnp.asarray(0.0), dtb=jnp.asarray(0.0))
DFI = len(sys.argv) > 5 and sys.argv[5] == 'dfi'                  # ST-2 attempt 2 (registered 16 Dec 02:16 IST): twice-DFI start
if DFI:
    d0 = r3d.diag(s, gr); p0 = np.asarray(d0['p']); T0_ = np.asarray(d0['th']) * (p0 / r3d.P0) ** r3d.KAP; mu0 = np.asarray(s['mu'])
    tq = time.time(); s = L.tdfi(gr, s, dt, ns, span=3600.0, tc=3600.0); res['dfi_sec'] = round(time.time() - tq)
    d1 = r3d.diag(s, gr); p1 = np.asarray(d1['p']); T1_ = np.asarray(d1['th']) * (p1 / r3d.P0) ** r3d.KAP
    ch = {}
    for P in (85000.0, 50000.0):
        a_ = at_p(T0_[..., ::-1], np.log(p0[..., ::-1]), P); b_ = at_p(T1_[..., ::-1], np.log(p1[..., ::-1]), P)
        ch[f'dT{int(P / 100)}'] = float(np.nanmean(np.abs(a_ - b_)[inner]))
    ch['dmu_hPa'] = float(np.abs(np.asarray(s['mu']) - mu0)[inner].mean() / 100)
    _, dmuf = r3d.omega(jnp.asarray(s['U']), jnp.asarray(s['V']), gr); ch['t0_tend_after'] = float(np.abs(np.asarray(dmuf) * 36.0)[nd >= 12].mean())
    res['dfi'] = True; res['dfi_change'] = ch; print('DFI', json.dumps(ch), flush=True)
stepper = r3d.make_stepper(gr, dt, ns)
many = jax.jit(lambda s: jax.lax.fori_loop(0, 6, lambda _, x: stepper(x), s))
mu_prev = np.asarray(s['mu']); rates = []; ok = True
ps0 = aux['ps_r']; sea = ~gr['land']; ic, jc = np.unravel_index(np.argmin(np.where(sea & inner, ps0, 1e9)), ps0.shape)
dist = np.hypot((np.arange(nx)[:, None] - ic), (np.arange(ny)[None, :] - jc)) * gr['dx'] / 1000.0
hs_ = gr['hs']; dzt = np.abs(hs_ - aux['zs_g'])
ZONES = dict(storm300=inner & (dist <= 300), sea_far=inner & sea & (dist > 300), land_low=inner & ~sea & (hs_ <= 500) & (dist > 300),
             land_high=inner & (hs_ > 500), terr_diff100=inner & (dzt > 100), edge10_20=(nd >= 10) & (nd < 20), interior20=nd >= 20)
zrec = {}; maps = {}; r20 = []; mu_w = np.asarray(s['mu']); c_w = 0
for c in range(int(round(3600 / (6 * dt)))):
    s = many(s); mu = np.asarray(s['mu'])
    if not np.isfinite(mu).all(): ok = False; break
    r = np.abs(mu - mu_prev)[inner].mean() / (6 * dt) * 3600 / 100; rates.append(round(float(r), 4))
    rate_map = (mu - mu_prev) / (6 * dt) * 3600 / 100                # hPa/h, signed
    for zn, zm_ in ZONES.items():                                    # ST-2 diagnosis (16 Dec 01:0x registration): where is the noise
        zrec.setdefault(zn, []).append([round(float(np.abs(rate_map)[zm_].mean()), 3), round(float(rate_map[zm_].mean()), 3)])
    if c in (2, 8, 16): maps[f'rate_{c}'] = rate_map.astype(np.float32)
    if c == 0: mu_start = mu_prev.copy()
    if (c + 1) % 6 == 0 or c == 16:                                   # ~20-min differences (21.6 min), for the global comparison
        box_r = inner & (nd >= 12)
        r20.append(round(float(np.abs(mu - mu_w)[box_r].mean() / ((c + 1 - c_w) * 6 * dt) * 3600 / 100), 4)); mu_w = mu; c_w = c + 1
    mu_prev = mu
np.savez(OUT.replace('.json', '_maps.npz'), hs=hs_, zs_g=aux['zs_g'], land=gr['land'], **maps)
st2 = dict(r20_hPa_per_h=r20, zones={k: v for k, v in zrec.items()}, zone_n={k: int(v.sum()) for k, v in ZONES.items()}, storm_ij=[int(ic), int(jc)],
           storm_ps=float(ps0[ic, jc] / 100), rates_hPa_per_h=rates, mean=float(np.mean(rates)) if rates else None, finite=ok,
           maxw=float(jnp.max(jnp.abs(r3d.diag(s, gr)['w']))) if ok else None)
st2['PASS'] = bool(ok and st2['mean'] <= 3.0)
res['ST2'] = st2; res['sec'] = round(time.time() - t0); print('ST-2', json.dumps(st2), flush=True)
json.dump(res, open(OUT, 'w'), indent=1)
