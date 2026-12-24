"""local checks of SN-1c (docs/rootcause.md 24 Dec)"""
import sys, os, numpy as np, jax.numpy as jnp
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '..'))
from r5_nudge import Nudge, ring_centre
import vi1
nx, ny = 206, 188; p = np.r_[500e2, 700e2, 800e2, 860e2]; nz = len(p); dtp = 252.; N = Nudge(nx, ny, 9.0, p, 6.0, dtp)
x, y = np.meshgrid(np.arange(nx) * 9., np.arange(ny) * 9., indexing='ij'); LAT = 5 + y / 111.2; LON = 75 + x / 108.6
j = lambda f: jnp.asarray(np.repeat(np.asarray(f, float)[..., None] + 0 * x[..., None], nz, 2), jnp.float32); Z = j(0 * x)
def run(U, V, BU, BV, h):
    for _ in range(round(h * 3600 / dtp)): U, V = N(U, V, BU, BV)
    return np.asarray(U), np.asarray(V)
f = run(Z + 1, Z, Z, Z, 6)[0]; print('b uniform after 6 h %.4f, exp(-1) %.4f' % (f[100, 90, 0], np.exp(-1)))
w = j(np.sin(2 * np.pi * x / 300)); g = run(w, Z, Z, Z, 6)[0]; print('c 300 km wave rms change %.2f %%' % (100 * (g - np.asarray(w))[..., 0].std() / np.asarray(w)[..., 0].std()))
wc = j(np.cos(np.pi * (np.arange(nx) + .5) * 12 / nx)[:, None]); g = run(wc, Z, Z, Z, 6)[0]; print('c2 309 km wave that fits the box, rms change %.2f %%' % (100 * (g - np.asarray(wc))[..., 0].std() / .707))
for cx, cy, dr in ((103, 94, None), (60, 60, None), (60, 60, (80, 75)), (35, 80, None), (35, 80, (70, 60))):
    def vx(a, b, vm):
        X, Y = x - a * 9, y - b * 9; r = np.maximum(np.hypot(X, Y), 1e-3); v = np.asarray(vi1.holland(r, vm, 50.)); return -v * Y / r, v * X / r, X, Y, r
    u, v, X, Y, r = vx(cx, cy, 40.); BU, BV = (Z, Z) if dr is None else (j(vx(*dr, 25.)[0]), j(vx(*dr, 25.)[1])); U, V = j(u), j(v)
    N.set(LAT, LON, [(LAT[cx, cy], LON[cx, cy])] + ([(LAT[dr], LON[dr])] if dr else []))
    a, b = run(U, V, BU, BV, 24); m = (r > 200) & (r < 400); sw = lambda q, z: ((np.asarray(z)[..., 0] * X - np.asarray(q)[..., 0] * Y) / r)[m].mean(); pk = lambda q, z: np.hypot(np.asarray(q)[..., 0], np.asarray(z)[..., 0]).max()
    L = 2 * x / x.max() - 1; k = lambda B: (run(U, V, U + j(B), V, 6)[0] - np.asarray(U))[cx, cy, 0]; id_ = (1 - np.exp(-1)) * L[cx, cy]
    print('storm at', cx, cy, 'driver storm', dr, '| d peak loss %.2f %%, swirl loss %.1f %%, centre flow added %.2f %.2f | g uniform %.3f | h linear %.3f, ideal %.3f (%.2f)' % (100 * (1 - pk(a, b) / pk(U, V)), 100 * (1 - sw(a, b) / sw(U, V)), (a - np.asarray(U))[cx, cy, 0], (b - np.asarray(V))[cx, cy, 0], k(0 * x + 1), k(L), id_, k(L) / id_ if abs(id_) > .02 else np.nan))
    print('   centre finder', [round(float(q), 2) for q in (ring_centre(u[::3, ::3], v[::3, ::3], LAT[::3, ::3], LON[::3, ::3], (LAT[cx, cy] + .5, LON[cx, cy] - .5)) or (np.nan, np.nan))], 'true', round(LAT[cx, cy], 2), round(LON[cx, cy], 2))
N.set(None, None, []); R = jnp.asarray(np.random.default_rng(0).normal(0, 10, (nx, ny, nz)), jnp.float32); print('e same state change %.1e' % np.abs(run(R, R, R, R, 6)[0] - np.asarray(R)).max()); h = run(Z + 1, Z, Z, Z, 24)[0]; print('f below 850 hPa change %.1e' % np.abs(h[..., 3] - 1).max())
