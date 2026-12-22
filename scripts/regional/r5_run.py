"""MEGAM-R 9 km run driven by the global model (R5): start, land start, twice-DFI, full physics, time-varying boundaries.
Boundaries: the global run's saves (every global step, r5_link.global_lbc) are turned into 9 km states (to_regional, cached);
each physics interval (nphys steps, 252 s) relaxes toward B(t) -> B(t + 252 s), B piecewise-linear in time between saves
(exact at every interval end; R5a tests the save interval itself: use=1 every save, use=2 every second save).
Outputs hourly: minimum surface pressure and its place, maximum lowest-level wind, accumulated rain (9 km field every 6 h),
domain/interior mass budget, finite. 5.4 wiring check (registered 15 Dec 21:41, exact wording 16 Dec 02:32): at the times
where an interval end falls on a save (every 7 h), the boundary state equals that save's 9 km state to 1e-6 relative.
Other areas / 3 km (22 Dec, docs/agents/km3.md): R5_DOM=dev9w|tn3, R5_DT, R5_NS, R5_NRELAX, R5_DFI_S; R5_NEST_OUT=<dir> writes the 9 km
columns for a 3 km run, whose LB_NPZ is that directory.
usage: R3D_X64=0 python r5_run.py LB_NPZ ORO CFG_REGIONAL HOURS OUT [use]"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import jax, jax.numpy as jnp
import r3d, r4phys, r5_link as L, r5_nest as N
LBF, ORO, CFGR, HOURS, OUT = sys.argv[1:6]; USE = int(sys.argv[6]) if len(sys.argv) > 6 else 1
t0 = time.time()
LB = N.load_lb(LBF); hours = float(HOURS); res = dict(storm=str(LB['storm']), t0=str(LB['t0']), use=USE)
DOM = L.dom_env()                                                  # R5_DOM / R5_DOM_ARGS (km3, 22 Dec); unset = 75-92E development area
if 'nest_dir' in LB: DOM['parent'] = LB                            # 3 km: boundary rows on the 9 km terrain
gr, mp, LON, LAT, info = L.domain(ORO, **DOM); L.covers(LB['lat'], LB['lon'], LAT, LON, 'boundary data'); nx, ny, nz = gr['nx'], gr['ny'], gr['nz']
dx = float(gr['dx']); dt = float(os.environ.get('R5_DT', 4.0 * dx / 1000.0)); ns = int(os.environ.get('R5_NS', 4))   # dt 36 s at 9 km, 12 s at 3 km
nphys = int(os.environ.get('R5_NPHYS', 7));   # TRG-2 (16 Dec): R5_NPHYS=33 -> physics every 1188 s (the global step)
dtp = dt * nphys; sdt = float(LB['dt']) * USE      # boundary save interval used (s)
cache = {}
def breg(n):
    """9 km state of global save n (every USE-th save), cached; drops saves no longer needed."""
    if n not in cache:
        st, _ = L.to_regional(L.lbc_columns(LB, n * USE), gr, LAT, LON, latv=mp['latv'])
        cache[n] = {k: jnp.asarray(st[k]) for k in L.PROG}
        for k in [k for k in cache if k < n - 1]: del cache[k]
    return cache[n]
NMAX = (len(LB['ps']) - 1) // USE                                  # last usable save (index in USE units)
def B_at(t):
    n = int(np.floor(t / sdt + 1e-9)); a = t / sdt - n
    if n >= NMAX: n, a = NMAX, 0.0                                   # past the last save (final interval): hold the last save
    if a < 1e-9: return {k: jnp.array(v, copy=True) for k, v in breg(n).items()}
    b0, b1 = breg(n), breg(n + 1); return {k: (1 - a) * b0[k] + a * b1[k] for k in b0}
VX = None
if os.environ.get('R5_VI') in ('1', '2'):                                   # VI-1 (20 Dec): 9 km vortex initialisation at the IBTrACS t0 point
    _ib = {x['name'].upper(): x for x in json.load(open(os.path.join(HERE, '..', '..', 'data', 'cyclone', 'ibtracs_bob.json')))}
    _p = [q for q in _ib[str(LB['storm']).upper()]['pts'] if q[0] == str(LB['t0'])][0]
    VX = dict(lat0=_p[1], lon0=_p[2], vmax_ms=_p[3] * 0.5144, rmw_km=float(os.environ.get('R5_VI_RMW', 50.0))); res['vi1'] = VX
    if os.environ['R5_VI'] == '2': VX = dict(VX, kind=2); res['vi1'] = VX   # VI-2 (22 Dec): keep and move the analysed storm
C0 = L.lbc_columns(LB, 0)
if os.environ.get('R5_HRIC'):                                    # HR-IC (21 Dec): start state from ERA5 0.25 deg / 37 levels (path in R5_HRIC); boundaries stay global
    C0 = L.hric_columns(os.environ['R5_HRIC'], str(LB['t0'])); res['hric'] = os.environ['R5_HRIC']
s, aux = L.to_regional(C0, gr, LAT, LON, latv=mp['latv'], vortex=VX)
if 'vi2' in aux: res['vi2'] = aux['vi2']
d0 = r3d.diag(s, gr); T_low = np.asarray(d0['th'][..., 0] * (d0['p'][..., 0] / r3d.P0) ** r3d.KAP)
G = dict(lat=LB['lat'], lon=LB['lon'], land=LB['land'], tl=LB['tl'][0], sst=LB['sst'][0], w=LB.get('w0'), ts=LB.get('ts0'))
LI = L.land_from_global(G, gr, LAT, LON, T_low, float(LB['bucket']))
if os.environ.get('R5_HRLAND'):                                   # HR-LAND (21 Dec): soil water / soil + skin temperature from ERA5 0.25 deg; SST stays the global one
    _sst = LI['sst']; _H = L.hric_land(os.environ['R5_HRLAND'], str(LB['t0']), float(LB['bucket']))
    if not os.environ.get('R5_HRZ0'): _H.pop('z0', None)            # HR-Z0 (21 Dec) only with R5_HRZ0=1
    LI = L.land_from_global(_H, gr, LAT, LON, T_low, float(LB['bucket'])); LI['sst'] = _sst; res['hrland'] = os.environ['R5_HRLAND']
gr['smag'] = 0.25; gr['smag_dt'] = dt; gr['wdamp'] = True; gr['wdamp_dt'] = dt
NREL = int(os.environ.get('R5_NRELAX', 4)); gr = r3d.set_lbc(gr, dt, nrelax=NREL)
if NREL != 4: gr['budget_nb'] = 1 + NREL                            # the core counts the mass flux at the same inner edge as Mi() below
B0 = {k: jnp.asarray(s[k]) for k in L.PROG}
s = r3d.refresh_slope(dict(s), gr); s.update(B0=B0, B1=B_at(0.0), tb=jnp.asarray(0.0), dtb=jnp.asarray(0.0))
DFI_S = float(os.environ.get('R5_DFI_S', 3600.0))                  # filter span (s); 0 = no filter
if DFI_S > 0: s = L.tdfi(gr, s, dt, ns, span=DFI_S, tc=DFI_S)                                            # boundaries held at the start during the filter
CLDADV = os.environ.get('R5_CLDADV') == '1'                         # SA-5 (16 Dec): cloud water + fraction moved by the 9 km winds
if CLDADV:
    gr['xtr'] = ('Qc', 'Qa'); s = dict(s, Qc=jnp.zeros_like(s['Qv']), Qa=jnp.zeros_like(s['Qv']))
cfg = json.load(open(CFGR))['variants'][0]['set']
M = r4phys.make_physics(cfg, nx, ny, nz, dtp, LAT, LON, extra=dict(evap_out=1, rad_every=int(os.environ.get('R5_RADEV', 2)), tofd=int(os.environ.get('R5_TOFD', 0)), conv_every=int(os.environ.get('R5_CONVEV', 0)), **({'dx_m': dx} if dx != 9000.0 else {})), land=gr['land'])
cr = r4phys.make_carry(M, T_low, LI['sst'].astype(np.float32), float(LB['doy0']), float(LB['utc0']),
                       r4phys.top_first(r4phys.columns(s, gr)['T']), land_init=LI, q_start=r4phys.top_first(r4phys.columns(s, gr)['q']))
many, phys1 = r4phys.make_runner(gr, dt, ns, nphys, M)
phys, cr, dd0 = phys1(s, cr); s = dict(s, phys=phys, mflux=jnp.asarray(0.0))
if CLDADV: s = dict(s, Qc=dd0['set_Qc'], Qa=dd0['set_Qa'])
area = gr['area']
nint = int(np.ceil(hours * 3600 / dtp - 1e-9)); per_h = 3600 / dtp; rec = []; wiring = []; rain_maps = {}
nd = np.minimum(np.minimum(np.arange(nx), nx - 1 - np.arange(nx))[:, None], np.minimum(np.arange(ny), ny - 1 - np.arange(ny))[None, :])
inn = nd >= 1 + NREL; Mi = lambda s: float(np.sum(((np.asarray(s['mu']) + gr['mub']) * area)[inn])); m0 = Mi(s)
next_map = 6 * 3600.0
DIAG = os.environ.get('R5_DIAG') == '1'                             # GZ-1 (16 Dec): heating partition maps; side call, run itself unchanged
def diag_maps(s, cr, hk):
    _, _, dd = r4phys.physics(M, s, cr, gr, full_diag=True)          # new carry discarded: the run does not see this call
    c = r4phys.columns(s, gr); dp = np.asarray(r4phys.top_first(c['dpl']))
    I = lambda x: np.sum(np.asarray(x) * dp, axis=-1 if np.asarray(x).shape[-1] == nz else 0) / r3d.G
    out = {f'{k}_{hk:03d}': (r4phys.CP_PHYS * I(dd[k])).astype(np.float32) for k in ('h_deep', 'h_shal', 'h_lsc', 'h_evap') if k in dd}
    if 'cnet' in dd: out[f'cnet_{hk:03d}'] = (r4phys.LV * I(dd['cnet'])).astype(np.float32)
    if 'E' in dd: out[f'LE_{hk:03d}'] = (r4phys.LV * np.asarray(dd['E'])).astype(np.float32)
    return out
STEER = os.environ.get('R5_STEER') == '1'                           # TRK-1 (16 Dec): 850-200 hPa mass-weighted mean wind maps; output only
def steer_maps(c, hk):
    dp = np.asarray(c['dpl']); pc = np.asarray(c['pc']); w = dp * ((pc >= 2e4) & (pc <= 8.5e4))
    m = lambda x: (np.sum(np.asarray(x) * w, -1) / np.maximum(np.sum(w, -1), 1e-9)).astype(np.float32)
    return {f'us_{hk:03d}': m(c['u']), f'vs_{hk:03d}': m(c['v'])}
if DIAG:
    c = r4phys.columns(s, gr); Tm = np.asarray(c['T'][..., 0])
    rain_maps.update(diag_maps(s, cr, 0), mslp_000=(np.asarray(c['ps']) * np.exp(r3d.G * gr['hs'] / (r3d.RD * (Tm + 0.0065 * gr['hs'] / 2))) / 100).astype(np.float32))
NW = N.Writer(os.environ['R5_NEST_OUT'], gr, mp, LB, hours) if os.environ.get('R5_NEST_OUT') else None   # 9 km columns for the 3 km run
for i in range(nint):
    t = i * dtp; nw = NW is not None and NW.want(t, t + dtp)
    if nw: ca = NW.cols(s)
    s = dict(s, B0=B_at(t), B1=B_at(t + dtp), tb=jnp.asarray(0.0), dtb=jnp.asarray(1.0 / nphys))
    if abs(t / sdt - round(t / sdt)) < 1e-9 and i > 0:               # wiring check at interval ends that fall on a save
        ref = breg(int(round(t / sdt)))
        rel = max(float(jnp.max(jnp.abs(s['B0'][k] - ref[k])) / (jnp.max(jnp.abs(ref[k])) + 1e-30)) for k in L.PROG)
        wiring.append(dict(t_h=t / 3600, rel=rel))
    s, cr = many((s, cr), 1)
    te = (i + 1) * dtp
    if nw: NW.put(t, te, ca, NW.cols(s), cr); del ca
    if te >= next_map - 1e-6:                                        # maps at the first interval end at/after each 6 h (< 252 s late)
        c = r4phys.columns(s, gr); u1m = np.asarray(c['u'][..., 0]); v1m = np.asarray(c['v'][..., 0]); Tm = np.asarray(c['T'][..., 0])
        pm = np.asarray(c['ps']) * np.exp(r3d.G * gr['hs'] / (r3d.RD * (Tm + 0.0065 * gr['hs'] / 2)))
        hk = int(round(next_map / 3600)); rain_maps.update({f'rain_{hk:03d}': np.asarray(cr['rain'], np.float32), f'mslp_{hk:03d}': (pm / 100).astype(np.float32),
                                                            f'u1_{hk:03d}': u1m.astype(np.float32), f'v1_{hk:03d}': v1m.astype(np.float32), f't_{hk:03d}': np.float32(te / 3600)})
        _lp = np.log(np.asarray(c['pc']))                              # BC-1 (21 Dec): 850/200 hPa winds for the 80 km -> 9 km flow-transfer check
        for _pt, _nm in ((85000.0, '850'), (20000.0, '200')):
            _x = np.log(_pt); _k = np.clip((_lp > _x).sum(-1) - 1, 0, _lp.shape[-1] - 2)   # k = 0 ground: pressure falls with k
            _l0 = np.take_along_axis(_lp, _k[..., None], -1)[..., 0]; _l1 = np.take_along_axis(_lp, _k[..., None] + 1, -1)[..., 0]
            _w = np.clip((_l0 - _x) / np.maximum(_l0 - _l1, 1e-9), 0, 1)
            for _vn in ('u', 'v'):
                _a = np.asarray(c[_vn]); _a0 = np.take_along_axis(_a, _k[..., None], -1)[..., 0]; _a1 = np.take_along_axis(_a, _k[..., None] + 1, -1)[..., 0]
                rain_maps[f'{_vn}{_nm}_{hk:03d}'] = (_a0 + _w * (_a1 - _a0)).astype(np.float32)
        if DIAG: rain_maps.update(diag_maps(s, cr, hk))
        if STEER: rain_maps.update(steer_maps(c, hk))
        np.savez(OUT.replace('.json', '_rain.npz'), lat=LAT.astype(np.float32), lon=LON.astype(np.float32), land=gr['land'], **({'dx': dx} if dx != 9000.0 else {}), **rain_maps)
        next_map += 6 * 3600.0
    if (i + 1) % round(per_h) == 0 or i == nint - 1:
        c = r4phys.columns(s, gr); u1 = np.asarray(c['u'][..., 0]); v1 = np.asarray(c['v'][..., 0])
        Tl = np.asarray(c['T'][..., 0]) if np.asarray(c['T']).shape[-1] == nz else np.asarray(r4phys.ground_first(c['T']))[..., 0]
        ps = np.asarray(c['ps']) * np.exp(r3d.G * gr['hs'] / (r3d.RD * (Tl + 0.0065 * gr['hs'] / 2)))   # MSLP as the global post()
        ok = bool(np.isfinite(ps).all()); ii, jj = np.unravel_index(np.argmin(np.where(inn, ps, 1e9)), ps.shape)
        Mn = Mi(s); r = dict(h=round((i + 1) * dtp / 3600, 2), mslp_min=float(ps[ii, jj] / 100), lat=float(LAT[ii, jj]), lon=float(LON[ii, jj]),
                             wmax=float(np.max(np.hypot(u1, v1)[inn])), rain_max=float(np.max(np.asarray(cr['rain']))),
                             budget=abs(Mn - m0 + float(s['mflux'])) / m0, dmass_raw=abs(Mn - m0) / m0, finite=ok, wall=round(time.time() - t0))
        if dx != 9000.0:                                             # 3 km: strongest updraught and vertical Courant number at this hour (limit ~1, wdamp above)
            _d = c['d']; _Om = r3d.omega(s['U'], s['V'], gr)[0]
            r.update(w_max=float(jnp.max(_d['w'])), vcour=float(jnp.max(jnp.abs(_Om / _d['Mw']) * dt / r3d.J(gr, 'dnw'))))
        rec.append(r); print(json.dumps(r), flush=True)

        res.update(rec=rec, wiring=wiring); json.dump(res, open(OUT, 'w'), indent=1)
        if not ok: break
np.savez(OUT.replace('.json', '_rain.npz'), lat=LAT.astype(np.float32), lon=LON.astype(np.float32), land=gr['land'], **({'dx': dx} if dx != 9000.0 else {}), **rain_maps)
res['sec'] = round(time.time() - t0); json.dump(res, open(OUT, 'w'), indent=1); print('done', res['sec'], flush=True)
