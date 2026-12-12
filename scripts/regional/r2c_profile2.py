"""R2c-2 fail-5why: time the pieces of ONE acoustic sub-step on the Kaggle GPU at the full 9 km grid (single precision).
usage: R3D_X64=0 python3 r2c_profile2.py <out.json>"""
import os, sys, json, time, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r3d, r2c_bench as B, r2_cases as C
import jax, jax.numpy as jnp
from r3d import xp, xm, yp, ym, avx, avy, w_to_m, G
nx, ny, nz, dx = int(os.environ.get('NX', 730)), int(os.environ.get('NY', 490)), 75, 9000.0
hs = B.terrain(nx, ny, dx); zf, Tf, pf = C.rest_profile()
gr = r3d.set_damping(r3d.make_grid(nx, ny, nz, dx, dx, hs, zf, pf, 0.0, levels=r3d.tp_eta(75)), 7000.0)
s = r3d.refresh_slope(r3d.init_state(gr, zf, Tf, pf, u0=10.0), gr)
if not r3d.X64:
    s = jax.tree_util.tree_map(lambda a: a.astype(jnp.float32), s)
P = jax.jit(lambda s: r3d.acoustic_setup(s, gr))(s); pre = jax.jit(lambda s: r3d.pre_t(s, gr))(s)
R = jax.jit(lambda s, pre: r3d.stage_R(s, s, gr, pre))(s, pre)
dn = r3d.J(gr, 'dn'); dnw = r3d.J(gr, 'dnw'); c1 = r3d.J(gr, 'c1'); dtau = 7.5
res = {}
def T(name, f, *a, n=7):
    jf = jax.jit(f); out = jf(*a); jax.block_until_ready(out); ts = []
    for _ in range(n):
        t0 = time.perf_counter(); out = jf(*a); jax.block_until_ready(out); ts.append(time.perf_counter() - t0)
    res[name] = float(np.median(ts)); print(name, round(res[name], 5), flush=True); return out
A, Bm = P['A'], P['B']; Th = s['Th']; z1 = jnp.zeros(Th.shape[:-1] + (1,))
Thpp = 1e-3 * Th; phpp = 1e-3 * s['phi']; Upp = 1e-3 * s['U']; Vpp = 1e-3 * s['V']; mupp = 1e-3 * s['mu']
T('copy_one_array', lambda a: a * 1.0001, Th)
T('pres', lambda Thpp, phpp: A * Thpp - Bm * (phpp[..., 1:] - phpp[..., :-1]), Thpp, phpp)
def uv(pd, phpp, mupp, Upp, Vpp):
    phm = 0.5 * (phpp[..., :-1] + phpp[..., 1:]); pdx_ = jnp.concatenate([pd, z1], axis=-1)
    Hm = w_to_m((pdx_[..., :-1] - pdx_[..., 1:]) / dnw[1:] - P['kw'] * mupp[..., None])
    U = Upp + dtau * (R['U'] - P['Mu'] * (P['al_u'] * (xp(pd) - pd) / dx + (xp(phm) - phm) / dx) - P['dphx'] * avx(Hm))
    V = Vpp + dtau * (R['V'] - P['Mv'] * (P['al_v'] * (yp(pd) - pd) / dx + (yp(phm) - phm) / dx) - P['dphy'] * avy(Hm))
    return U, V
T('uv_update', uv, Thpp, phpp, mupp, Upp, Vpp)
def div_om(Upp, Vpp):
    divV = (Upp - xm(Upp)) / dx + (Vpp - ym(Vpp)) / dx; dmu = -jnp.sum(divV * dn, axis=-1)
    Om = jnp.concatenate([z1, jnp.cumsum(dn * (c1 * dmu[..., None] + divV), axis=-1)], axis=-1)
    return Om.at[..., -1].set(0.0), dmu
Om, dmu = T('div_omega_cumsum', div_om, Upp, Vpp)
def theta(Upp, Vpp, Om, Thpp):
    Fx = Upp * P['thx']; Fy = Vpp * P['thy']; Fz = Om * jnp.concatenate([z1, P['thw']], axis=-1)
    return Thpp + dtau * (R['Th'] - (Fx - xm(Fx)) / dx - (Fy - ym(Fy)) / dx - (Fz[..., :-1] - Fz[..., 1:]) / dn)
T('theta_update', theta, Upp, Vpp, Om, Thpp)
W = s['W'][..., 1:]
T('thomas', lambda a, b, c, d: r3d.thomas(a, b, c, d), W * 0 + 0.1, W * 0 + 2.0, W * 0 + 0.1, W)
T('thomas_scan', lambda a, b, c, d: r3d.thomas_scan(a, b, c, d), W * 0 + 0.1, W * 0 + 2.0, W * 0 + 0.1, W)
T('acoustic_1', lambda s, R, P: r3d.acoustic(s, R, gr, dtau, 1, P=P), s, R, P)
T('acoustic_6', lambda s, R, P: r3d.acoustic(s, R, gr, dtau, 6, P=P), s, R, P)
T('stage_R', lambda s, pre: r3d.stage_R(s, s, gr, pre), s, pre)
T('slow_tend', lambda s: r3d.slow_tend(s, gr), s)
res['device'] = str(jax.devices()[0].device_kind)
json.dump(res, open(sys.argv[1], 'w'), indent=1); print(json.dumps(res), flush=True)
