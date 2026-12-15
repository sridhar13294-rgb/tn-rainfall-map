"""MF-2 / MF-3 (registered 15 Dec 21:41 IST). Real development grid (Mercator 9 km, 75-92E x 5-20N, filtered terrain,
75 layers tp75 lid 30 hPa, dt 36 s, ns 4), f = 0 and curvature off, float64.
MF-2: resting atmosphere (R2a profile: 300 K, 6.5 K/km to 16 km, isothermal above), 24 h, hourly:
      (i) max|u|,|v| <= 0.2; (ii) max|w| <= 0.02; (iii') (max|u,v| 24h - 6h) * 24/18 <= 0.05; (iv) dry mass 1e-10; (v) finite.
MF-3: uniform theta 300 K atmosphere with a uniform 10 m/s westerly, 6 h: dry mass 1e-10 relative, max|theta - 300| <= 1e-10 K.
usage: python3 r5_mfcheck.py mf2|mf3 out.json reg_oro_era5.npz"""
import sys, json, time, numpy as np, jax, jax.numpy as jnp
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import r3d, r5_link as L
case, out, oro = sys.argv[1], sys.argv[2], sys.argv[3]
gr, mp, LON, LAT, info = L.domain(oro)
gr.pop('f', None); gr['curv'] = False
zf = np.linspace(0.0, 40000.0, 8001)
if case == 'mf2':
    Tf = np.where(zf < 16000.0, 300.0 - 0.0065 * zf, 300.0 - 0.0065 * 16000.0); pf = r3d.profile_p(zf, T=Tf, ps=r3d.P0); u0, hours = 0.0, 24
else:                                                              # neutral 300 K reaches p = 0 near 30.7 km: profile to 25 km (> lid)
    zf = np.linspace(0.0, 25000.0, 5001); pf = r3d.profile_p(zf, theta=np.full_like(zf, 300.0), ps=r3d.P0); Tf = 300.0 * (pf / r3d.P0) ** r3d.KAP; u0, hours = 10.0, 6
s = r3d.init_state(gr, zf, Tf, pf, u0=0.0)
if case == 'mf3':                                                  # MF-3 attempt 2: theta EXACTLY 300 K (init_state's layer-mean
    s['Th'] = r3d.masses(s['mu'], gr)[0] * 300.0                   # theta differed from 300 by up to 0.16 K: attempt-1 input error)
if u0:                                                              # coupled U = M u / m
    _, Mu, _, _ = r3d.masses(s['mu'], gr); s['U'] = Mu * u0 / r3d.m3(gr)
s = r3d.refresh_slope(s, gr)
area = gr['area']
mass = lambda s: float(np.sum((np.asarray(s['mu']) + gr['mub']) * area))
m0 = mass(s); rec = []; t0 = time.time()
if case == 'mf3': print(json.dumps(dict(h=0, dth=float(jnp.max(jnp.abs(r3d.diag(s, gr)['th'] - 300.0))))), flush=True)
def cb(t, s):
    d = r3d.diag(s, gr); uv = float(max(jnp.max(jnp.abs(d['u'] - (u0 if case == 'mf3' else 0))), jnp.max(jnp.abs(d['v']))))
    r = dict(h=round(t / 3600, 3), uv=uv, w=float(jnp.max(jnp.abs(d['w'][..., 1:]))), dmass=abs(mass(s) - m0) / m0,
             finite=bool(jnp.all(jnp.isfinite(s['Th']))), wall=round(time.time() - t0))
    if case == 'mf3':
        r['dth'] = float(jnp.max(jnp.abs(d['th'] - 300.0)))
    rec.append(r); print(json.dumps(r), flush=True)
    if not r['finite']: raise SystemExit('blow-up')
    json.dump(dict(case=case, info=info, rec=rec), open(out, 'w'), indent=1)
r3d.run(gr, s, 36.0, 4, hours * 3600.0, every=100, cb=cb)
