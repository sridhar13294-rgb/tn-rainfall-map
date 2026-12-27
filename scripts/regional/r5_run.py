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
cache = {}; LMV = None                                                   # LMV: boundary storm move (R5_VI_LBC), set after the start is made
def breg(n):
    """9 km state of global save n (every USE-th save), cached; drops saves no longer needed."""
    if n not in cache:
        st, _ = L.to_regional(LMV(L.lbc_columns(LB, n * USE), n) if LMV else L.lbc_columns(LB, n * USE), gr, LAT, LON, latv=mp['latv'])
        cache[n] = {k: jnp.asarray(st[k]) for k in L.PROG}
        for k in [k for k in cache if k < n - 1]: del cache[k]
    return cache[n]
NMAX = (len(LB['ps']) - 1) // USE                                  # last usable save (index in USE units)
def B_at(t):
    n = int(np.floor(t / sdt + 1e-9)); a = t / sdt - n
    if n >= NMAX: n, a = NMAX, 0.0                                   # past the last save (final interval): hold the last save
    if a < 1e-9: return {k: jnp.array(v, copy=True) for k, v in breg(n).items()}
    b0, b1 = breg(n), breg(n + 1); return {k: (1 - a) * b0[k] + a * b1[k] for k in b0}
VX = None; NOSTORM = int(LB.get('nostorm', 0)) == 1                 # 22 Dec (agent/rain): rain event without a cyclone (r5_ls R5_NOSTORM=1)
if NOSTORM:
    res['nostorm'] = 1; assert not os.environ.get('R5_VI'), 'R5_VI needs a best track: not possible for a no-storm event'
if os.environ.get('R5_VI') in ('1', '2'):                                   # VI-1 (20 Dec): 9 km vortex initialisation at the IBTrACS t0 point
    _ib = {x['name'].upper(): x for x in json.load(open(os.path.join(HERE, '..', '..', 'data', 'cyclone', 'ibtracs_bob.json')))}
    if 'sid' in LB: _ib = {str(LB['storm']).upper(): next(x for x in json.load(open(os.path.join(HERE, '..', '..', 'data', 'cyclone', 'ibtracs_bob.json'))) if x['sid'] == str(LB['sid']))}   # R5_SID starts
    if os.environ.get('R5_STORM'): _p = [str(LB['t0'])] + [float(q) for q in os.environ['R5_STORM'].split(',')]   # ops: 'lat,lon,vmax_kt' from the live advisory (no best track in real time)
    else: _p = [q for q in _ib[str(LB['storm']).upper()]['pts'] if q[0] == str(LB['t0'])][0]
    VX = dict(lat0=_p[1], lon0=_p[2], vmax_ms=_p[3] * 0.5144, rmw_km=float(os.environ.get('R5_VI_RMW', 50.0))); res['vi1'] = VX
    if os.environ['R5_VI'] == '2': VX = dict(VX, kind=2); res['vi1'] = VX   # VI-2 (22 Dec): keep and move the analysed storm
    if os.environ['R5_VI'] == '2' and os.environ.get('R5_VI_LBC') == '1': VX['edge'] = 1   # core sharpening fades out toward the relaxation zone
C0 = L.lbc_columns(LB, 0)
if os.environ.get('R5_HRIC'):                                    # HR-IC (21 Dec): start state from ERA5 0.25 deg / 37 levels (path in R5_HRIC); boundaries stay global
    C0 = L.hric_columns(os.environ['R5_HRIC'], str(LB['t0'])); res['hric'] = os.environ['R5_HRIC']
s, aux = L.to_regional(C0, gr, LAT, LON, latv=mp['latv'], vortex=VX)
if os.environ.get('R5_PERT'): s = dict(s, Th=s['Th'] + r3d.masses(s['mu'], gr)[0] * jnp.asarray(np.random.default_rng(2000 + int(os.environ['R5_PERT'])).normal(0.0, 0.1, s['Th'].shape), s['Th'].dtype))   # NOI-1: 0.1 K noise, default off
if 'vi2' in aux: res['vi2'] = aux['vi2']
if os.environ.get('R5_VI_LBC') == '1':                               # 23 Dec: the boundary carries the same storm move as the VI-2 start
    import vi2
    _o = aux['vi2']['off_deg']; LMV = vi2.LbcMove(lambda n: L.lbc_columns(LB, n * USE), sdt, NMAX + 1, VX['lat0'], VX['lon0'], _o,
                                                  (float(LON.min()), float(LON.max()), float(LAT.min()), float(LAT.max())))
    res['vi_lbc'] = dict(d=[float(x) for x in LMV.d], path=np.round(LMV.p[::6], 2).tolist())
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
if os.environ.get('R5_SLFIX') == '1': gr['sl_fix'] = True; res['slfix'] = 1   # 22 Dec: well-posed lapse slope in the thick top layer(s)
s = r3d.refresh_slope(dict(s), gr); s.update(B0=B0, B1=B_at(0.0), tb=jnp.asarray(0.0), dtb=jnp.asarray(0.0))
DFI_S = float(os.environ.get('R5_DFI_S', 3600.0))                  # filter span (s); 0 = no filter
if DFI_S > 0: s = L.tdfi(gr, s, dt, ns, span=DFI_S, tc=DFI_S)                                            # boundaries held at the start during the filter
CLDADV = os.environ.get('R5_CLDADV') == '1'                         # SA-5 (16 Dec): cloud water + fraction moved by the 9 km winds
if CLDADV:
    gr['xtr'] = ('Qc', 'Qa'); s = dict(s, Qc=jnp.zeros_like(s['Qv']), Qa=jnp.zeros_like(s['Qv']))
cfg = json.load(open(CFGR))['variants'][0]['set']
if os.environ.get('R5_CLDSRC') == '1': cfg = dict(cfg, cld_src=1, cld_det=int(os.environ.get('R5_CLDDET', 1)))   # 23 Dec: cloud source following the air (docs/agents/cloudsrc.md)
RAINP = os.environ.get('R5_RAINP') == '1'                           # 22 Dec (scale audit #6 part 2): rain and snow as tracers with a fall speed
if RAINP:
    cfg = dict(cfg, rain_prog=1, rain_lf=float(os.environ.get('R5_RAINLF', 0)), rain_nsub=int(os.environ.get('R5_RAINSUB', 2)))
    gr['xtr'] = tuple(gr.get('xtr', ())) + ('Qr', 'Qs'); s = dict(s, Qr=jnp.zeros_like(s['Qv']), Qs=jnp.zeros_like(s['Qv']))
if os.environ.get('R5_XTRBC') == '1' or RAINP: gr['xtr_open'] = True   # 22 Dec: open edges + vapour's mixing for cloud/rain tracers (RAINP always)
res['xtr'] = [list(gr.get('xtr', ())), bool(gr.get('xtr_open'))]
M = r4phys.make_physics(cfg, nx, ny, nz, dtp, LAT, LON, extra=dict(evap_out=1, rad_every=int(os.environ.get('R5_RADEV', 2)), tofd=int(os.environ.get('R5_TOFD', 0)), conv_every=int(os.environ.get('R5_CONVEV', 0)), **({'dx_m': dx} if dx != 9000.0 else {})), land=gr['land'])
cr = r4phys.make_carry(M, T_low, LI['sst'].astype(np.float32), float(LB['doy0']), float(LB['utc0']),
                       r4phys.top_first(r4phys.columns(s, gr)['T']), land_init=LI, q_start=r4phys.top_first(r4phys.columns(s, gr)['q']))
many, phys1 = r4phys.make_runner(gr, dt, ns, nphys, M)
phys, cr, dd0 = phys1(s, cr); s = dict(s, phys=phys, mflux=jnp.asarray(0.0))
if CLDADV: s = dict(s, Qc=dd0['set_Qc'], Qa=dd0['set_Qa'])
if RAINP: s = dict(s, Qr=dd0['set_Qr'], Qs=dd0['set_Qs'])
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
TRKREC = None                                                       # R5_TRKREC=1 (22 Dec, verify): record the storm centre, not the domain minimum; output only
if os.environ.get('R5_TRKREC') == '1' and not NOSTORM:
    _q0 = [x for x in json.load(open(os.path.join(HERE, '..', '..', 'data', 'cyclone', 'ibtracs_bob.json'))) if (x['sid'] == str(LB['sid']) if 'sid' in LB else x['name'].upper() == str(LB['storm']).upper())][-1]['pts']
    TRKREC = next(((q[1], q[2]) for q in _q0 if q[0] == str(LB['t0'])), None)
STEER = os.environ.get('R5_STEER') == '1'                           # TRK-1 (16 Dec): 850-200 hPa mass-weighted mean wind maps; output only
def steer_maps(c, hk):
    dp = np.asarray(c['dpl']); pc = np.asarray(c['pc']); w = dp * ((pc >= 2e4) & (pc <= 8.5e4))
    m = lambda x: (np.sum(np.asarray(x) * w, -1) / np.maximum(np.sum(w, -1), 1e-9)).astype(np.float32)
    return {f'us_{hk:03d}': m(c['u']), f'vs_{hk:03d}': m(c['v'])}
MOIST = os.environ.get('R5_MOIST') == '1'                           # 22 Dec (agent/rain): moisture maps; output only
def moist_maps(c, cr, hk):
    """cwv: column vapour (kg m-2); ivtu/ivtv: vertically integrated vapour flux (kg m-1 s-1); evap: accumulated surface
    evaporation (kg m-2; latent heat flux = LV x difference / time); rhm: 700-400 hPa mass-weighted RH over water (%, Bolton 1980)"""
    q, dp, p, T = (np.asarray(c[k], np.float64) for k in ('q', 'dpl', 'pc', 'T')); I = lambda x: (x * dp).sum(-1) / r3d.G
    es = 611.2 * np.exp(17.67 * (T - 273.15) / (T - 29.65)); rh = 100 * q * p / (0.622 + 0.378 * q) / es; w = dp * ((p >= 4e4) & (p <= 7e4))
    o = dict(cwv=I(q), ivtu=I(q * np.asarray(c['u'])), ivtv=I(q * np.asarray(c['v'])), rhm=(rh * w).sum(-1) / np.maximum(w.sum(-1), 1e-9))
    if 'evap' in cr: o['evap'] = np.asarray(cr['evap'])
    return {f'{k}_{hk:03d}': np.asarray(v, np.float32) for k, v in o.items()}
if MOIST: rain_maps.update(moist_maps(r4phys.columns(s, gr), cr, 0))
CORE3D = os.environ.get('R5_CORE3D') == '1'                         # 23 Dec (docs/agents/ifs_why.md): 3-D storm-core fields, output only
C3H = [int(x) for x in os.environ.get('R5_CORE3D_H', '12,24,48').split(',')]
C3C = None
if CORE3D and not NOSTORM:
    _q0 = [x for x in json.load(open(os.path.join(HERE, '..', '..', 'data', 'cyclone', 'ibtracs_bob.json'))) if (x['sid'] == str(LB['sid']) if 'sid' in LB else x['name'].upper() == str(LB['storm']).upper())][-1]['pts']
    C3C = next(((q[1], q[2]) for q in _q0 if q[0] == str(LB['t0'])), None)
def core3d(c, s, cr, hk):
    """box of +-250 km round the storm centre (own hourly pressure track), k = 0 ground; T K, q and cloud water kg/kg, cloud fraction, u v w m/s, p Pa, dp Pa; heating K/s:
    deep and shallow scheme, grid-scale condensation (h_lsc), rain evaporation, cloud scheme net condensation (cnet, kg/kg/s), radiation. SIDE physics call, its new carry is discarded."""
    r = int(round(250e3 / dx)); a, b = np.unravel_index(np.argmin(np.hypot(LAT - C3C[0], (LON - C3C[1]) * np.cos(np.radians(C3C[0])))), LAT.shape)
    ix = slice(max(a - r, 0), a + r + 1); iy = slice(max(b - r, 0), b + r + 1)
    _, _, dd = phys1({k: v for k, v in s.items() if k not in ('phys', 'mflux')}, cr)
    w = np.asarray(c['d']['w']); o = dict(T=c['T'], q=c['q'], u=c['u'], v=c['v'], p=c['pc'], dp=c['dpl'], w=0.5 * (w[..., 1:] + w[..., :-1]))
    gf = lambda x: np.moveaxis(np.asarray(x)[::-1], 0, -1)
    for k, n in (('cql', 'qc'), ('cfa', 'cf')):
        if k in cr: o[n] = gf(cr[k])
    for k in ('h_deep', 'h_shal', 'h_lsc', 'h_evap', 'cnet', 'rad_app'):
        if k in dd: o[k] = gf(dd[k])
    o = {f'c3_{k}_{hk:03d}': np.asarray(v)[ix, iy].astype(np.float32) for k, v in o.items()}
    for k, v in (('hbl', dd.get('hbl')), ('E', dd.get('E')), ('ps', c['ps'])):
        if v is not None: o[f'c3_{k}_{hk:03d}'] = np.asarray(v)[ix, iy].astype(np.float32)
    o[f'c3_ij_{hk:03d}'] = np.array([ix.start, iy.start, a, b]); return o
if DIAG:
    c = r4phys.columns(s, gr); Tm = np.asarray(c['T'][..., 0])
    rain_maps.update(diag_maps(s, cr, 0), mslp_000=(np.asarray(c['ps']) * np.exp(r3d.G * gr['hs'] / (r3d.RD * (Tm + 0.0065 * gr['hs'] / 2))) / 100).astype(np.float32))
NW = N.Writer(os.environ['R5_NEST_OUT'], gr, mp, LB, hours) if os.environ.get('R5_NEST_OUT') else None   # 9 km columns for the 3 km run
RAIN03 = os.environ.get('R5_RAIN03') == '1'                         # ops2 (23 Dec): accumulated rain at exactly 03 UTC (IMD rain day), names rainx_HHH; output only, off by default
SN = None                                                            # SN-1c (24 Dec): R5_SNUDGE=<hours>: hold the largest scales of U, V above 850 hPa to the driver (r5_nudge.py)
if os.environ.get('R5_SNUDGE'):
    import r5_nudge
    _c = r4phys.columns(s, gr); _pm = np.asarray(_c['pc']).mean((0, 1)); assert _pm[0] > _pm[-1] and _pm.size == s['U'].shape[-1]
    SN = r5_nudge.Nudge(nx, ny, dx / 1000.0, _pm, float(os.environ['R5_SNUDGE']), dtp, wl=float(os.environ.get('R5_SNWL', 1000.0))); _k8 = int(np.abs(_pm - 85000.0).argmin())
    _p0 = VX and (VX['lat0'], VX['lon0'])
    if _p0 is None and not NOSTORM: _p0 = next(((q[1], q[2]) for x in json.load(open(os.path.join(HERE, '..', '..', 'data', 'cyclone', 'ibtracs_bob.json'))) if (x['sid'] == str(LB['sid']) if 'sid' in LB else x['name'].upper() == str(LB['storm']).upper()) for q in x['pts'] if q[0] == str(LB['t0'])), None)
    SNC = {'own': _p0, 'drv': _p0}; res['snudge'] = dict(tau_h=float(os.environ['R5_SNUDGE']), modes=int(SN.Q.shape[1]), k850=_k8, path=[])
    def sn_centres(first=False):
        for nm, q in (('own', s), ('drv', s['B1'])):                  # the storm of each model, followed by its 850 hPa ring wind; a storm that left the box keeps its last place
            if SNC[nm] is None: continue
            f = r5_nudge.ring_centre(np.asarray(q['U'][::3, ::3, _k8], float), np.asarray(q['V'][::3, ::3, _k8], float), LAT[::3, ::3], LON[::3, ::3], SNC[nm], 300.0 if first else 120.0); SNC[nm] = f or SNC[nm]
        SN.set(LAT, LON, [c for c in SNC.values() if c is not None])
_n03 = (3 - int(str(LB['t0'])[11:13])) % 24 * 3600.0; _n03 = _n03 or 86400.0      # first 03 UTC after the start (s)
for i in range(nint):
    t = i * dtp; nw = NW is not None and NW.want(t, t + dtp)
    if nw: ca = NW.cols(s)
    s = dict(s, B0=B_at(t), B1=B_at(t + dtp), tb=jnp.asarray(0.0), dtb=jnp.asarray(1.0 / nphys))
    if abs(t / sdt - round(t / sdt)) < 1e-9 and i > 0:               # wiring check at interval ends that fall on a save
        ref = breg(int(round(t / sdt)))
        rel = max(float(jnp.max(jnp.abs(s['B0'][k] - ref[k])) / (jnp.max(jnp.abs(ref[k])) + 1e-30)) for k in L.PROG)
        wiring.append(dict(t_h=t / 3600, rel=rel))
    _r0 = np.asarray(cr['rain'], np.float64).copy() if RAIN03 and t < _n03 <= t + dtp + 1e-6 else None      # before the step: many() gives its input buffers away
    s, cr = many((s, cr), 1)
    if SN is not None:
        if i % max(1, round(3600.0 / dtp)) == 0:
            sn_centres(i == 0); res['snudge']['path'].append([round((i + 1) * dtp / 3600, 2)] + [round(float(x), 2) for c in SNC.values() if c is not None for x in c])
        _u, _v = SN(s['U'], s['V'], s['B1']['U'], s['B1']['V']); s = dict(s, U=_u, V=_v)
    te = (i + 1) * dtp
    if nw: NW.put(t, te, ca, NW.cols(s), cr); del ca
    if _r0 is not None:                                              # linear between the two physics-step ends around 03 UTC (252 s apart)
        rain_maps[f'rainx_{int(round(_n03 / 3600)):03d}'] = (_r0 + (_n03 - t) / dtp * (np.asarray(cr['rain'], np.float64) - _r0)).astype(np.float32); _n03 += 86400.0
    if te >= next_map - 1e-6:                                        # maps at the first interval end at/after each 6 h (< 252 s late)
        c = r4phys.columns(s, gr); u1m = np.asarray(c['u'][..., 0]); v1m = np.asarray(c['v'][..., 0]); Tm = np.asarray(c['T'][..., 0])
        pm = np.asarray(c['ps']) * np.exp(r3d.G * gr['hs'] / (r3d.RD * (Tm + 0.0065 * gr['hs'] / 2)))
        hk = int(round(next_map / 3600)); rain_maps.update({f'rain_{hk:03d}': np.asarray(cr['rain'], np.float32), f'mslp_{hk:03d}': (pm / 100).astype(np.float32),
                                                            f'u1_{hk:03d}': u1m.astype(np.float32), f'v1_{hk:03d}': v1m.astype(np.float32), f't_{hk:03d}': np.float32(te / 3600)})
        _lp = np.log(np.asarray(c['pc']))                              # BC-1 (21 Dec): 850/200 hPa winds for the 80 km -> 9 km flow-transfer check
        for _pt, _nm in ((85000.0, '850'), (20000.0, '200')) + (((70000.0, '700'), (50000.0, '500')) if MOIST else ()):
            _x = np.log(_pt); _k = np.clip((_lp > _x).sum(-1) - 1, 0, _lp.shape[-1] - 2)   # k = 0 ground: pressure falls with k
            _l0 = np.take_along_axis(_lp, _k[..., None], -1)[..., 0]; _l1 = np.take_along_axis(_lp, _k[..., None] + 1, -1)[..., 0]
            _w = np.clip((_l0 - _x) / np.maximum(_l0 - _l1, 1e-9), 0, 1)
            for _vn in ('u', 'v'):
                _a = np.asarray(c[_vn]); _a0 = np.take_along_axis(_a, _k[..., None], -1)[..., 0]; _a1 = np.take_along_axis(_a, _k[..., None] + 1, -1)[..., 0]
                rain_maps[f'{_vn}{_nm}_{hk:03d}'] = (_a0 + _w * (_a1 - _a0)).astype(np.float32)
        if DIAG: rain_maps.update(diag_maps(s, cr, hk))
        if MOIST: rain_maps.update(moist_maps(c, cr, hk))
        if STEER: rain_maps.update(steer_maps(c, hk))
        if C3C is not None and hk in C3H: rain_maps.update(core3d(c, s, cr, hk))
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
        if TRKREC is not None:                                       # storm-following hourly centre: lowest MSLP within 160 km of the last one, start = best track at t0
            _d = np.hypot(LAT - TRKREC[0], (LON - TRKREC[1]) * np.cos(np.radians(TRKREC[0]))) * 111.2; _q = np.where(inn & (_d <= 160.0), ps, 1e9)
            if np.isfinite(_q).all() and _q.min() < 1e9:
                _a, _b = np.unravel_index(np.argmin(_q), _q.shape); TRKREC = (float(LAT[_a, _b]), float(LON[_a, _b])); r.update(trk_lat=TRKREC[0], trk_lon=TRKREC[1], trk_p=float(ps[_a, _b] / 100))
        if C3C is not None:                                          # own centre for CORE3D, as TRKREC (which may be off)
            _q = np.where(inn & (np.hypot(LAT - C3C[0], (LON - C3C[1]) * np.cos(np.radians(C3C[0]))) * 111.2 <= 160.0), ps, 1e9)
            if np.isfinite(_q).all() and _q.min() < 1e9: _a, _b = np.unravel_index(np.argmin(_q), _q.shape); C3C = (float(LAT[_a, _b]), float(LON[_a, _b]))
        if dx != 9000.0:                                             # 3 km: strongest updraught and vertical Courant number at this hour (limit ~1, wdamp above)
            _d = c['d']; _Om = r3d.omega(s['U'], s['V'], gr)[0]
            r.update(w_max=float(jnp.max(_d['w'])), vcour=float(jnp.max(jnp.abs(_Om / _d['Mw']) * dt / r3d.J(gr, 'dnw'))))
        rec.append(r); print(json.dumps(r), flush=True)

        res.update(rec=rec, wiring=wiring); json.dump(res, open(OUT, 'w'), indent=1)
        if not ok: break
np.savez(OUT.replace('.json', '_rain.npz'), lat=LAT.astype(np.float32), lon=LON.astype(np.float32), land=gr['land'], **({'dx': dx} if dx != 9000.0 else {}), **rain_maps)
res['sec'] = round(time.time() - t0); json.dump(res, open(OUT, 'w'), indent=1); print('done', res['sec'], flush=True)
