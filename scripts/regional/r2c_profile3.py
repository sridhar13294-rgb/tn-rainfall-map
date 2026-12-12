"""R2c next-fix diagnosis: tridiagonal solve variants on the Kaggle GPU at the full 9 km grid (single precision):
cuSPARSE (current), fully unrolled Thomas (one fused sweep), and the acoustic sub-step with each.
usage: R3D_X64=0 python3 r2c_profile3.py <out.json>"""
import os, sys, json, time, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r3d, r2c_bench as B, r2_cases as C
import jax, jax.numpy as jnp
nx, ny, nz, dx = int(os.environ.get('NX', 730)), int(os.environ.get('NY', 490)), 75, 9000.0
def thomas_unrolled(a, b, c, d):
    n = d.shape[-1]; cp = [None] * n; dp = [None] * n
    cp[0] = c[..., 0] / b[..., 0]; dp[0] = d[..., 0] / b[..., 0]
    for k in range(1, n):
        m = b[..., k] - a[..., k] * cp[k - 1]
        cp[k] = c[..., k] / m; dp[k] = (d[..., k] - a[..., k] * dp[k - 1]) / m
    x = [None] * n; x[n - 1] = dp[n - 1]
    for k in range(n - 2, -1, -1):
        x[k] = dp[k] - cp[k] * x[k + 1]
    return jnp.stack(x, -1)
hs = B.terrain(nx, ny, dx); zf, Tf, pf = C.rest_profile()
gr = r3d.set_damping(r3d.make_grid(nx, ny, nz, dx, dx, hs, zf, pf, 0.0, levels=r3d.tp_eta(75)), 7000.0)
s = r3d.refresh_slope(r3d.init_state(gr, zf, Tf, pf, u0=10.0), gr)
if not r3d.X64:
    s = jax.tree_util.tree_map(lambda a: a.astype(jnp.float32), s)
P = jax.jit(lambda s: r3d.acoustic_setup(s, gr))(s); pre = jax.jit(lambda s: r3d.pre_t(s, gr))(s)
R = jax.jit(lambda s, pre: r3d.stage_R(s, s, gr, pre))(s, pre)
res = {}
def T(name, f, *a, n=7):
    t0 = time.perf_counter(); jf = jax.jit(f); out = jf(*a); jax.block_until_ready(out); res[name + '_compile'] = time.perf_counter() - t0
    ts = []
    for _ in range(n):
        t0 = time.perf_counter(); out = jf(*a); jax.block_until_ready(out); ts.append(time.perf_counter() - t0)
    res[name] = float(np.median(ts)); print(name, round(res[name], 5), 'compile', round(res[name + '_compile'], 1), flush=True); return out
W = s['W'][..., 1:]; a_ = W * 0 + 0.1; b_ = W * 0 + 2.0
x1 = T('tri_lib', r3d.thomas, a_.at[..., 0].set(0), b_, a_.at[..., -1].set(0), W)
x2 = T('tri_unrolled', thomas_unrolled, a_.at[..., 0].set(0), b_, a_.at[..., -1].set(0), W)
res['tri_maxdiff'] = float(jnp.abs(x1 - x2).max())
T('acoustic_1_lib', lambda s, R, P: r3d.acoustic(s, R, gr, 7.5, 1, P=P), s, R, P)
r3d.thomas = thomas_unrolled
T('acoustic_1_unrolled', lambda s, R, P: r3d.acoustic(s, R, gr, 7.5, 1, P=P), s, R, P)
T('acoustic_6_unrolled', lambda s, R, P: r3d.acoustic(s, R, gr, 7.5, 6, P=P), s, R, P)
res['device'] = str(jax.devices()[0].device_kind)
json.dump(res, open(sys.argv[1], 'w'), indent=1); print(json.dumps(res), flush=True)
