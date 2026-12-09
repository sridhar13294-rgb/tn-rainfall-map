"""R1 test cases for r2d.py (registered 9 Dec 09:43 IST): Straka density current and Ahmad & Lindeman rising bubble."""
import sys, json, time, numpy as np, jax.numpy as jnp
sys.path.insert(0, __import__('os').path.dirname(__file__))
import r2d as R


def straka(dx, dt, ns):
    L, H = 51200.0, 6400.0; nx, nz = int(L / dx), int(H / dx)
    gr = R.make_grid(nx, nz, dx, H); x = gr['x'] - L / 2; z = gr['zbm']
    X, Z = np.meshgrid(x, z, indexing='ij')
    r = np.sqrt(((X - 0.0) / 4000.0) ** 2 + ((Z - 3000.0) / 2000.0) ** 2)
    pi = 1.0 - R.G * Z / (R.CP * 300.0)
    dT = np.where(r <= 1.0, -15.0 * 0.5 * (1.0 + np.cos(np.pi * r)), 0.0)   # on temperature (Straka 1993)
    return gr, R.init_state(gr, 300.0 + dT / pi), x, dict(nu=75.0, tend=900.0, dt=dt, ns=ns)


def bubble(dx, dt, ns):
    L, H = 10000.0, 10000.0; nx, nz = int(L / dx), int(H / dx)
    gr = R.make_grid(nx, nz, dx, H); x = gr['x']; z = gr['zbm']
    X, Z = np.meshgrid(x, z, indexing='ij'); r = np.sqrt((X - 5000.0) ** 2 + (Z - 2000.0) ** 2)
    return gr, R.init_state(gr, 300.0 + np.where(r < 2000.0, 2.0 * (1.0 - r / 2000.0), 0.0)), x - 5000.0, dict(nu=15.0, tend=1020.0, dt=dt, ns=ns)


def score(gr, s, s0, x):
    d = R.diag(s, gr); thp = np.asarray(d['th']) - 300.0; u = np.asarray(d['u']); w = np.asarray(d['w'])
    sfc = thp[:, 0]; right = x > 0; xr, tr = x[right], sfc[right]
    idx = np.where(tr <= -1.0)[0]; front = np.nan
    if len(idx):
        j = idx[-1]
        front = xr[j] + (xr[j + 1] - xr[j]) * (-1.0 - tr[j]) / (tr[j + 1] - tr[j]) if j + 1 < len(xr) else xr[j]
    sym = float(np.abs(thp - thp[::-1]).max())
    m0, m1 = float(jnp.sum(s0['mu'])), float(jnp.sum(s['mu']))
    return dict(front_km=round(front / 1000.0, 3) if np.isfinite(front) else None, thp_min=round(float(thp.min()), 3), thp_max=round(float(thp.max()), 3),
                u_min=round(float(u.min()), 2), u_max=round(float(u.max()), 2), w_min=round(float(w.min()), 2), w_max=round(float(w.max()), 2),
                sym_K=sym, mass_rel=abs(m1 - m0) / m0, finite=bool(np.isfinite(thp).all()))


if __name__ == '__main__':
    case, dx, dt, ns = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4])
    gr, s0, x, o = (straka if case == 'straka' else bubble)(dx, dt, ns)
    t = time.time(); log = []
    def cb(tt, s):
        sc = score(gr, s, s0, x); log.append(dict(t=tt, **sc)); print(round(tt), sc, round(time.time() - t), 's', flush=True)
    s = R.run(gr, s0, o['dt'], o['ns'], o['nu'], o['tend'], every=int(round(150.0 / o['dt'])), cb=cb)
    out = dict(case=case, dx=dx, dt=dt, ns=ns, nu=o['nu'], tend=o['tend'], final=score(gr, s, s0, x), log=log, wall_s=round(time.time() - t))
    np.savez_compressed(sys.argv[5] + '.npz', th=np.asarray(R.diag(s, gr)['th']), x=x, z=gr['zbm'])
    json.dump(out, open(sys.argv[5] + '.json', 'w'), indent=1); print('FINAL', out['final'], out['wall_s'], 's')
