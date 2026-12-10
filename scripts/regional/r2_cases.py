"""R2 test cases (registered docs/rootcause.md 9 Dec 11:11 IST, correction 11:13): R2a rest over terrain, R2b Schar wave.
usage: python3 r2_cases.py rest  <hours> <out.json> [sigma]      (sigma = pure terrain-following, info run)
       python3 r2_cases.py schar <hours> <out.npz>
"""
import sys, json, time, numpy as np
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import r3d
import jax.numpy as jnp

G = r3d.G


def rest_terrain(nx, ny, dx):
    x = (np.arange(nx) + 0.5) * dx; y = (np.arange(ny) + 0.5) * dx
    X, Y = np.meshgrid(x, y, indexing='ij')
    xc, yc = x.mean(), 0.4 * y.max()
    ax = np.maximum(np.abs(X - xc) - 300e3, 0.0)
    ridge = 6000.0 * np.exp(-((Y - yc) / 25e3) ** 2) * np.exp(-(ax / 50e3) ** 2)
    hill = 2000.0 * np.exp(-(((X - 0.25 * x.max()) ** 2 + (Y - 0.8 * y.max()) ** 2) / 25e3 ** 2))
    return ridge + hill


def rest_profile():
    zf = np.arange(0.0, 60001.0, 5.0)
    Tf = np.where(zf < 16000.0, 300.0 - 6.5e-3 * zf, 300.0 - 6.5e-3 * 16000.0)
    return zf, Tf, r3d.profile_p(zf, T=Tf)


def rest(hours, out, sigma=False, nx=128, ny=96, nz=50, dx=9000.0, dt=45.0, ns=6, L75=False):
    hs = rest_terrain(nx, ny, dx); zf, Tf, pf = rest_profile()
    if L75:                                                        # R2a-75 (registered 10 Dec): global tp75 layers
        nz = 75
        gr = r3d.make_grid(nx, ny, nz, dx, dx, hs, zf, pf, 0.0, eta_c=0.2, levels=r3d.tp_eta(75))
        gr = r3d.set_damping(gr, 7000.0)
    else:
        gr = r3d.make_grid(nx, ny, nz, dx, dx, hs, zf, pf, 25000.0, eta_c=None if sigma else 0.2)
        gr = r3d.set_damping(gr, 7000.0)
    s = r3d.init_state(gr, zf, Tf, pf)
    mb = float(np.sum(gr['mub'])); m0 = mb + float(jnp.sum(s['mu'])); rec = []; t0 = time.time()   # mu is mu' (perturbation)
    def cb(t, s):
        d = r3d.diag(s, gr)
        r = dict(h=t / 3600, umax=float(jnp.max(jnp.abs(d['u']))), vmax=float(jnp.max(jnp.abs(d['v']))),
                 wmax=float(jnp.max(jnp.abs(d['w']))), mass=abs((mb + float(jnp.sum(s['mu']))) / m0 - 1),
                 finite=bool(jnp.all(jnp.isfinite(s['Th']))), wall=round(time.time() - t0, 1))
        rec.append(r); print(json.dumps(r), flush=True)
    r3d.run(gr, s, dt, ns, hours * 3600, every=int(3600 / dt), cb=cb)
    json.dump(dict(case='R2a' + ('_sigma' if sigma else ''), hs_max=float(hs.max()),
                   slope_max=float(max(np.abs(np.diff(hs, axis=0)).max(), np.abs(np.diff(hs, axis=1)).max()) / dx),
                   pt=gr['pt'], rec=rec), open(out, 'w'), indent=1)


def schar_h(x):
    return 250.0 * np.exp(-(x / 5000.0) ** 2) * np.cos(np.pi * x / 4000.0) ** 2


def schar_profile():
    zf = np.arange(0.0, 60001.0, 5.0)
    thf = 288.0 * np.exp(1e-4 * zf / G)                           # N = 0.01, theta(0) = 288 K (p0 = 1000 hPa)
    with np.errstate(invalid='ignore'):
        pf = r3d.profile_p(zf, theta=thf)
    ok = np.isfinite(pf) & (pf > 1.0)                              # constant N: p -> 0 near 35 km; keep the valid part
    zf, thf, pf = zf[ok], thf[ok], pf[ok]
    Tf = thf * (pf / r3d.P0) ** r3d.KAP
    return zf, Tf, pf, thf


def schar_profile_iso(ziso=19500.0):
    """Schar's constant-N atmosphere up to its own top (19.5 km), isothermal above (for lids above 19.5 km: constant N
    there would reach ~100 K at 25 km; R2b-75 fail-5why, 10 Dec)."""
    zf = np.arange(0.0, 60001.0, 5.0)
    lo = zf <= ziso
    thl = 288.0 * np.exp(1e-4 * zf[lo] / G)
    pl = r3d.profile_p(zf[lo], theta=thl); Tl = thl * (pl / r3d.P0) ** r3d.KAP
    Tf = np.concatenate([Tl, np.full((~lo).sum(), Tl[-1])])
    pf = r3d.profile_p(zf, T=Tf)
    return zf, Tf, pf, Tf * (r3d.P0 / pf) ** r3d.KAP


def schar(hours, out, nx=600, ny=4, nz=65, dx=500.0, dt=4.0, ns=8, U0=10.0, L75=False):
    x = (np.arange(nx) + 0.5) * dx - 0.5 * nx * dx               # x = 0 at the domain centre
    hs = np.repeat(schar_h(x)[:, None], ny, axis=1)
    zf, Tf, pf, thf = schar_profile_iso() if L75 else schar_profile()
    if L75:                                                        # R2b-75 (registered 10 Dec): tp75 packing, lid 30 hPa
        nz = 75
        gr = r3d.make_grid(nx, ny, nz, dx, dx, hs, zf, pf, 0.0, eta_c=0.2, levels=r3d.tp_eta(75))
        gr = r3d.set_damping(gr, float(gr['phib'][0, 0, -1] / G - 10000.0))
    else:
        gr = r3d.make_grid(nx, ny, nz, dx, dx, hs, zf, pf, 19500.0, eta_c=0.2)
        gr = r3d.set_damping(gr, 9500.0)                           # damping above 10 km
    s = r3d.init_state(gr, zf, Tf, pf, u0=U0)
    M = r3d.masses(s['mu'], gr)[0]
    L = 0.5 * nx * dx; dist = L - np.abs(x)                       # distance from the domain edge
    r = np.where(dist < 40e3, (1.0 / 300.0) * np.sin(0.5 * np.pi * (1 - dist / 40e3)) ** 2, 0.0)
    gr['relax'] = dict(r=np.repeat(r[:, None], ny, 1), u0=U0, v0=0.0, th0=np.asarray(s['Th'] / M))
    t0 = time.time(); snaps = {}
    def cb(t, s):
        d = r3d.diag(s, gr)
        print(json.dumps(dict(h=t / 3600, wmax=float(jnp.max(d['w'])), wmin=float(jnp.min(d['w'])),
                              finite=bool(jnp.all(jnp.isfinite(s['Th']))), wall=round(time.time() - t0, 1))), flush=True)
    s = r3d.run(gr, s, dt, ns, hours * 3600, every=int(3600 / dt), cb=cb)
    d = r3d.diag(s, gr)
    np.savez(out, x=x, w=np.asarray(d['w'][:, 0, :]), z=(np.asarray(s['phi'][:, 0, :]) + gr['phib'][:, 0, :]) / G, u=np.asarray(d['u'][:, 0, :]),
             hs=hs[:, 0], zf=zf, Tf=Tf, pf=pf)


if __name__ == '__main__':
    c = sys.argv[1]
    opt = sys.argv[4] if len(sys.argv) > 4 else ''
    if c == 'rest':
        rest(float(sys.argv[2]), sys.argv[3], sigma=opt == 'sigma', L75=opt == 'L75')
    else:
        schar(float(sys.argv[2]), sys.argv[3], L75=opt == 'L75')
