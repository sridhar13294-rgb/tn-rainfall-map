"""MEGAM-R 9 km run driven by the global model (R5): start, land start, twice-DFI, full physics, time-varying boundaries.
Boundaries: the global run's saves (every global step, r5_link.global_lbc) are turned into 9 km states (to_regional, cached);
each physics interval (nphys steps, 252 s) relaxes toward B(t) -> B(t + 252 s), B piecewise-linear in time between saves
(exact at every interval end; R5a tests the save interval itself: use=1 every save, use=2 every second save).
Outputs hourly: minimum surface pressure and its place, maximum lowest-level wind, accumulated rain (9 km field every 6 h),
domain/interior mass budget, finite. 5.4 wiring check (registered 15 Dec 21:41, exact wording 16 Dec 02:32): at the times
where an interval end falls on a save (every 7 h), the boundary state equals that save's 9 km state to 1e-6 relative.
usage: R3D_X64=0 python r5_run.py LB_NPZ ORO CFG_REGIONAL HOURS OUT [use]"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import jax, jax.numpy as jnp
import r3d, r4phys, r5_link as L
LBF, ORO, CFGR, HOURS, OUT = sys.argv[1:6]; USE = int(sys.argv[6]) if len(sys.argv) > 6 else 1
t0 = time.time()
LB = dict(np.load(LBF)); hours = float(HOURS); res = dict(storm=str(LB['storm']), t0=str(LB['t0']), use=USE)
gr, mp, LON, LAT, info = L.domain(ORO); nx, ny, nz = gr['nx'], gr['ny'], gr['nz']
dt, ns, nphys = 36.0, 4, 7; dtp = dt * nphys; sdt = float(LB['dt']) * USE      # boundary save interval used (s)
cache = {}
def breg(n):
    """9 km state of global save n (every USE-th save), cached; drops saves no longer needed."""
    if n not in cache:
        st, _ = L.to_regional(L.lbc_columns(LB, n * USE), gr, LAT, LON, latv=mp['latv'])
        cache[n] = {k: jnp.asarray(st[k]) for k in L.PROG}
        for k in [k for k in cache if k < n - 1]: del cache[k]
    return cache[n]
def B_at(t):
    n = int(np.floor(t / sdt + 1e-9)); a = t / sdt - n
    if a < 1e-9: return {k: jnp.array(v, copy=True) for k, v in breg(n).items()}
    b0, b1 = breg(n), breg(n + 1); return {k: (1 - a) * b0[k] + a * b1[k] for k in b0}
s, aux = L.to_regional(L.lbc_columns(LB, 0), gr, LAT, LON, latv=mp['latv'])
d0 = r3d.diag(s, gr); T_low = np.asarray(d0['th'][..., 0] * (d0['p'][..., 0] / r3d.P0) ** r3d.KAP)
G = dict(lat=LB['lat'], lon=LB['lon'], land=LB['land'], tl=LB['tl'][0], sst=LB['sst'][0], w=LB.get('w0'), ts=LB.get('ts0'))
LI = L.land_from_global(G, gr, LAT, LON, T_low, float(LB['bucket']))
gr['smag'] = 0.25; gr['smag_dt'] = dt; gr['wdamp'] = True; gr['wdamp_dt'] = dt
gr = r3d.set_lbc(gr, dt)
B0 = {k: jnp.asarray(s[k]) for k in L.PROG}
s = r3d.refresh_slope(dict(s), gr); s.update(B0=B0, B1=B_at(0.0), tb=jnp.asarray(0.0), dtb=jnp.asarray(0.0))
s = L.tdfi(gr, s, dt, ns)                                            # boundaries held at the start during the filter
cfg = json.load(open(CFGR))['variants'][0]['set']
M = r4phys.make_physics(cfg, nx, ny, nz, dtp, LAT, LON, extra=dict(evap_out=1, rad_every=2, tofd=0), land=gr['land'])
cr = r4phys.make_carry(M, T_low, LI['sst'].astype(np.float32), float(LB['doy0']), float(LB['utc0']),
                       r4phys.top_first(r4phys.columns(s, gr)['T']), land_init=LI)
many, phys1 = r4phys.make_runner(gr, dt, ns, nphys, M)
phys, cr, _ = phys1(s, cr); s = dict(s, phys=phys, mflux=jnp.asarray(0.0))
area = gr['area']
nd = np.minimum(np.minimum(np.arange(nx), nx - 1 - np.arange(nx))[:, None], np.minimum(np.arange(ny), ny - 1 - np.arange(ny))[None, :])
inn = nd >= 5; Mi = lambda s: float(np.sum(((np.asarray(s['mu']) + gr['mub']) * area)[inn])); m0 = Mi(s)
nint = int(round(hours * 3600 / dtp)); per_h = 3600 / dtp; rec = []; wiring = []; rain_maps = {}
for i in range(nint):
    t = i * dtp
    s = dict(s, B0=B_at(t), B1=B_at(t + dtp), tb=jnp.asarray(0.0), dtb=jnp.asarray(1.0 / nphys))
    if abs(t / sdt - round(t / sdt)) < 1e-9 and i > 0:               # wiring check at interval ends that fall on a save
        ref = breg(int(round(t / sdt)))
        rel = max(float(jnp.max(jnp.abs(s['B0'][k] - ref[k])) / (jnp.max(jnp.abs(ref[k])) + 1e-30)) for k in L.PROG)
        wiring.append(dict(t_h=t / 3600, rel=rel))
    s, cr = many((s, cr), 1)
    if (i + 1) % round(per_h) == 0 or i == nint - 1:
        c = r4phys.columns(s, gr); u1 = np.asarray(c['u'][..., 0]); v1 = np.asarray(c['v'][..., 0])
        Tl = np.asarray(c['T'][..., 0]) if np.asarray(c['T']).shape[-1] == nz else np.asarray(r4phys.ground_first(c['T']))[..., 0]
        ps = np.asarray(c['ps']) * np.exp(r3d.G * gr['hs'] / (r3d.RD * (Tl + 0.0065 * gr['hs'] / 2)))   # MSLP as the global post()
        ok = bool(np.isfinite(ps).all()); ii, jj = np.unravel_index(np.argmin(np.where(inn, ps, 1e9)), ps.shape)
        Mn = Mi(s); r = dict(h=round((i + 1) * dtp / 3600, 2), mslp_min=float(ps[ii, jj] / 100), lat=float(LAT[ii, jj]), lon=float(LON[ii, jj]),
                             wmax=float(np.max(np.hypot(u1, v1)[inn])), rain_max=float(np.max(np.asarray(cr['rain']))),
                             budget=abs(Mn - m0 + float(s['mflux'])) / m0, dmass_raw=abs(Mn - m0) / m0, finite=ok, wall=round(time.time() - t0))
        rec.append(r); print(json.dumps(r), flush=True)
        if int(round(r['h'])) % 6 == 0:
            rain_maps[f"rain_{int(round(r['h'])):03d}"] = np.asarray(cr['rain'], np.float32)
            rain_maps[f"mslp_{int(round(r['h'])):03d}"] = (ps / 100).astype(np.float32)          # hPa (R5a measure)
            rain_maps[f"u1_{int(round(r['h'])):03d}"] = u1.astype(np.float32); rain_maps[f"v1_{int(round(r['h'])):03d}"] = v1.astype(np.float32)
        res.update(rec=rec, wiring=wiring); json.dump(res, open(OUT, 'w'), indent=1)
        if not ok: break
np.savez(OUT.replace('.json', '_rain.npz'), lat=LAT.astype(np.float32), lon=LON.astype(np.float32), land=gr['land'], **rain_maps)
res['sec'] = round(time.time() - t0); json.dump(res, open(OUT, 'w'), indent=1); print('done', res['sec'], flush=True)
