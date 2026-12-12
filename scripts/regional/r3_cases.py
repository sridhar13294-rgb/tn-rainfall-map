"""MEGAM-R step 3: lateral boundaries - "big brother" test (Denis et al. 2002 Clim. Dyn.): a large periodic run is the
truth; a regional run on an inner window is driven at its edges by the truth's hourly states (linear in time between
them) through the Davies/WRF relaxation zone (r3d.set_lbc). Whatever the regional run gets wrong in its interior after
a disturbance has crossed its boundary is boundary error (reflection, noise), since both runs use the same core.
usage: python3 r3_cases.py truth <out.npz> | regional <truth.npz> <out.json>
"""
import sys, json, time, numpy as np
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import r3d, r2_cases as C
import jax, jax.numpy as jnp

NXT, NYT, DX = 160, 120, 9000.0                     # truth domain (1440 x 1080 km)
I0, J0, NXR, NYR = 32, 28, 96, 64                   # regional window inside it (864 x 576 km)
U0, DT, NS, HOURS = 20.0, 54.0, 4, 18
KEYS = ('mu', 'U', 'V', 'W', 'Th', 'phi')


def grid(nx, ny):
    zf, Tf, pf = C.rest_profile()
    gr = r3d.set_damping(r3d.make_grid(nx, ny, 75, DX, DX, np.zeros((nx, ny)), zf, pf, 0.0, levels=r3d.tp_eta(75)), 7000.0)
    return gr, zf, Tf, pf


def bubble(gr, s, xc, yc, amp=2.0, r0=100e3, zc=3000.0, rz=2000.0):
    """add a warm bubble (theta' = amp cos^2, radius r0, centred at height zc) to Theta = M theta."""
    x = (np.arange(gr['nx']) + 0.5) * DX; y = (np.arange(gr['ny']) + 0.5) * DX
    phi = np.asarray(s['phi']) + gr['phib']; zm = 0.5 * (phi[..., 1:] + phi[..., :-1]) / r3d.G
    rr = np.sqrt(((x[:, None, None] - xc) / r0) ** 2 + ((y[None, :, None] - yc) / r0) ** 2 + ((zm - zc) / rz) ** 2)
    dth = np.where(rr < 1.0, amp * np.cos(0.5 * np.pi * rr) ** 2, 0.0)
    M = np.asarray(r3d.masses(s['mu'], gr)[0])
    return dict(s, Th=jnp.asarray(np.asarray(s['Th']) + M * dth))


def window(s):
    return {k: np.asarray(s[k])[I0:I0 + NXR, J0:J0 + NYR] for k in KEYS}


def truth(out, sub=None):
    """sub: boundary-data interval in steps (None: 67-step hourly outputs as registered for R3; R3-2: 11 steps)."""
    gr, zf, Tf, pf = grid(NXT, NYT)
    s = r3d.init_state(gr, zf, Tf, pf, u0=U0)
    s = bubble(gr, s, (I0 + 15) * DX, (J0 + NYR / 2) * DX)        # starts 135 km inside the window's west edge
    import os, resource
    nper = int(round(3600 / DT)) if sub is None else sub
    od = out + '.d'; os.makedirs(od, exist_ok=True)               # one file per hour (keeps memory flat)
    np.savez(f'{od}/h0.npz', **window(s)); t0 = time.time()
    def cb(t, s):
        h = int(round(t / (nper * DT))); np.savez(f'{od}/h{h}.npz', **window(s))   # file = boundary-interval count
        print(json.dumps(dict(h=h, wall=round(time.time() - t0), finite=bool(jnp.all(jnp.isfinite(s['Th']))),
                              rss_gb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 2))), flush=True)
    nper = int(round(3600 / DT)) if sub is None else sub           # 67 steps = 1.005 h per output (R3); 11 (R3-2)
    nch = HOURS if sub is None else HOURS * 6                      # R3-2: 6 x 11 = 66 steps per scored 'hour'
    # run a whole number of 67-step chunks: a shorter last chunk recompiles the loop, and that compile ran this
    # 7 GB machine out of memory twice at hour 17-18 (R3 notes, 12 Dec)
    r3d.run(gr, s, DT, NS, nch * nper * DT, every=nper, cb=cb)


def regional(tnpz, out, sub=None):
    import os, glob
    od = tnpz + '.d'; hours = sorted(int(os.path.basename(p)[1:-4]) for p in glob.glob(od + '/h*.npz'))
    cache = {h: np.load(f'{od}/h{h}.npz') for h in hours}
    T = {f'{k}_{h}': cache[h][k] for h in hours for k in KEYS}
    gr, zf, Tf, pf = grid(NXR, NYR)
    gr = r3d.set_lbc(gr, DT)
    snap = lambda h: {k: jnp.asarray(T[f'{k}_{h}']) for k in KEYS}
    s = dict(snap(0)); s = r3d.refresh_slope(s, gr)
    nper = int(round(3600 / DT)) if sub is None else sub
    every = 1 if sub is None else 6                                # score every 6 boundary intervals in R3-2
    s.update(B0=snap(0), B1=snap(1), tb=jnp.asarray(0.0), dtb=jnp.asarray(1.0 / nper))
    stepper = r3d.make_stepper(gr, DT, NS)
    many = jax.jit(lambda s: jax.lax.fori_loop(0, nper, lambda _, x: stepper(x), s))
    nd = np.minimum(np.minimum(np.arange(NXR), NXR - 1 - np.arange(NXR))[:, None],
                    np.minimum(np.arange(NYR), NYR - 1 - np.arange(NYR))[None, :])
    inner = nd >= 10                                               # interior: 5 points beyond the 5-point zone
    rec = []
    for h in hours[1:]:
        s = many(s)
        if h + 1 in hours:
            s_next = dict(B0=snap(h), B1=snap(h + 1))
        if h % every:
            s = dict(s, **s_next, tb=jnp.asarray(0.0)); continue
        tr = snap(h)
        dR = r3d.diag(s, gr); dT = r3d.diag(tr, gr)
        dth = np.abs(np.asarray(dR['th'] - dT['th']))[inner]
        du = np.sqrt((np.asarray(dR['u'] - dT['u']) ** 2 + np.asarray(dR['v'] - dT['v']) ** 2))[inner]
        dw = np.abs(np.asarray(dR['w'][..., 1:] - dT['w'][..., 1:]))[inner]
        th_anom = float(np.abs(np.asarray(dT['th']) - np.asarray(r3d.diag(snap(0), gr)['th']).mean(axis=(0, 1)))[inner].max())
        dps = float(np.abs(np.asarray(s['mu'] - tr['mu']))[inner].max()) / 100.0
        r = dict(h=int(h) // every, steps=int(h) * nper, dth_max=float(dth.max()), dth_rms=float(np.sqrt((dth ** 2).mean())), duv_max=float(du.max()),
                 duv_rms=float(np.sqrt((du ** 2).mean())), dw_max=float(dw.max()), dps_hpa=dps, truth_th_anom=th_anom,
                 finite=bool(jnp.all(jnp.isfinite(s['Th']))))
        rec.append(r); print(json.dumps(r), flush=True)
        if h + 1 in hours:
            s = dict(s, B0=snap(h), B1=snap(h + 1), tb=jnp.asarray(0.0))
    json.dump(dict(case='R3', rec=rec), open(out, 'w'), indent=1)


if __name__ == '__main__':
    sub = int(sys.argv[-1][4:]) if sys.argv[-1].startswith('sub=') else None
    if sys.argv[1] == 'truth':
        truth(sys.argv[2], sub)
    else:
        regional(sys.argv[2], sys.argv[3], sub)
