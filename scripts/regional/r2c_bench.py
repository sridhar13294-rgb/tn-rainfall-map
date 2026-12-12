"""R2c: 9 km speed / memory benchmark of the MEGAM-R dry core (registered docs/rootcause.md 9 Dec 11:11 IST).
Spec 9 km domain size 730 x 490, 75 layers (10 Dec), dt 45 s, dry core only; idealised start = R2a atmosphere with a uniform 10 m/s
westerly over synthetic terrain of the domain's size (Himalaya-like ridge + Western Ghats-like ridge + hills, filtered).
usage: python3 r2c_bench.py <hours> <out.json>      env R3D_X64=0 for single precision (WRF default)
Timing: one warm-up hour (compile + first chunk) excluded; the rest timed with block_until_ready."""
import os, sys, json, time, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r3d, r2_cases as C
import jax, jax.numpy as jnp


def terrain(nx, ny, dx):
    x = (np.arange(nx) + 0.5) * dx; y = (np.arange(ny) + 0.5) * dx
    X, Y = np.meshgrid(x, y, indexing='ij')
    him = 5500.0 * np.exp(-((Y - 0.85 * y.max() - 0.05 * (X - x.mean())) / 60e3) ** 2) * np.exp(-((X - 0.6 * x.max()) / 900e3) ** 4)
    ghats = 1200.0 * np.exp(-((X - 0.42 * x.max()) / 25e3) ** 2) * np.exp(-((Y - 0.42 * y.max()) / 400e3) ** 2)
    hills = 1500.0 * np.exp(-(((X - 0.47 * x.max()) ** 2 + (Y - 0.35 * y.max()) ** 2) / 40e3 ** 2))
    return him + ghats + hills


def main(hours, out, nx=730, ny=490, nz=75, dx=9000.0, dt=float(os.environ.get('R2C_DT', 45.0)), ns=int(os.environ.get('R2C_NS', 6))):
    hs = terrain(nx, ny, dx); zf, Tf, pf = C.rest_profile()
    # 75 layers, tp75 packing, lid 30 hPa (10 Dec decision; same grid as R2a-75b / R2b-75b)
    gr = r3d.set_damping(r3d.make_grid(nx, ny, nz, dx, dx, hs, zf, pf, 0.0, levels=r3d.tp_eta(75)), 7000.0)
    s = r3d.init_state(gr, zf, Tf, pf, u0=10.0)
    if not r3d.X64:
        s = jax.tree_util.tree_map(lambda a: a.astype(jnp.float32), s)
    rec = []; t0 = time.time(); marks = []
    def cb(t, s):
        jax.block_until_ready(s['Th']); now = time.time(); marks.append(now)
        d = r3d.diag(s, gr)
        r = dict(h=t / 3600, umax=float(jnp.max(jnp.abs(d['u']))), wmax=float(jnp.max(jnp.abs(d['w']))),
                 finite=bool(jnp.all(jnp.isfinite(s['Th']))), wall=round(now - t0, 1))
        rec.append(r); print(json.dumps(r), flush=True)
    every = int(round(3600.0 / dt))                                # steps per output chunk
    nch = int(round(hours * 3600.0 / (every * dt)))                 # whole chunks only: a short last chunk recompiles
    r3d.run(gr, s, dt, ns, nch * every * dt, every=every, cb=cb)
    per_h = (marks[-1] - marks[0]) / (len(marks) - 1) * 3600.0 / (every * dt)   # s per model hour after the warm-up chunk
    dev = jax.devices()[0]
    try:
        peak = dev.memory_stats().get('peak_bytes_in_use', 0) / 1e9
    except Exception:
        peak = None
    res = dict(case='R2c', device=str(dev), kind=getattr(dev, 'device_kind', ''), x64=r3d.X64, grid=[nx, ny, nz],
               dt=dt, ns=ns, sec_per_model_hour=per_h, min_per_5day=per_h * 120 / 60, peak_gb=peak, rec=rec)
    json.dump(res, open(out, 'w'), indent=1); print(json.dumps({k: v for k, v in res.items() if k != 'rec'}), flush=True)


if __name__ == '__main__':
    main(float(sys.argv[1]), sys.argv[2])
