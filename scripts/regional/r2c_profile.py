"""R2c fail-5why: time each part of one MEGAM-R time step on the Kaggle GPU at the full 9 km grid (730 x 490 x 75,
single precision). Prints seconds per call (median of 5 after warm-up) for: diag, slow_tend, fast_tend, pre_t,
acoustic_setup, one acoustic sub-step loop of 6, thomas alone, face5 alone, layer of the whole step.
usage: R3D_X64=0 python3 r2c_profile.py <out.json>"""
import os, sys, json, time, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r3d, r2c_bench as B, r2_cases as C
import jax, jax.numpy as jnp
nx, ny, nz, dx = 730, 490, 75, 9000.0
hs = B.terrain(nx, ny, dx); zf, Tf, pf = C.rest_profile()
gr = r3d.set_damping(r3d.make_grid(nx, ny, nz, dx, dx, hs, zf, pf, 0.0, levels=r3d.tp_eta(75)), 7000.0)
s = r3d.refresh_slope(r3d.init_state(gr, zf, Tf, pf, u0=10.0), gr)
if not r3d.X64:
    s = jax.tree_util.tree_map(lambda a: a.astype(jnp.float32), s)
res = {}
def T(name, f, *a, n=5):
    jf = jax.jit(f); out = jf(*a); jax.block_until_ready(out)
    ts = []
    for _ in range(n):
        t0 = time.perf_counter(); out = jf(*a); jax.block_until_ready(out); ts.append(time.perf_counter() - t0)
    res[name] = float(np.median(ts)); print(name, round(res[name], 4), flush=True); return out
T('diag', lambda s: r3d.diag(s, gr), s)
T('slow_tend', lambda s: r3d.slow_tend(s, gr), s)
T('fast_tend', lambda s: r3d.fast_tend(s, gr), s)
pre = T('pre_t', lambda s: r3d.pre_t(s, gr), s)
P = T('acoustic_setup', lambda s: r3d.acoustic_setup(s, gr), s)
R = T('stage_R', lambda s, pre: r3d.stage_R(s, s, gr, pre), s, pre)
T('acoustic_6', lambda s, R, P: r3d.acoustic(s, R, gr, 7.5, 6, P=P), s, R, P)
T('acoustic_1', lambda s, R, P: r3d.acoustic(s, R, gr, 7.5, 1, P=P), s, R, P)
W = s['W'][..., 1:]
T('thomas', lambda a, b, c, d: r3d.thomas(a, b, c, d), W, W + 1.0, W, W)
T('face5', lambda q, v: r3d.face5(q, v, 0), s['Th'], s['U'])
st = r3d.make_stepper(gr, 45.0, 6)
T('full_step', st, s)
res['device'] = str(jax.devices()[0].device_kind); res['x64'] = r3d.X64
json.dump(res, open(sys.argv[1], 'w'), indent=1); print(json.dumps(res), flush=True)
