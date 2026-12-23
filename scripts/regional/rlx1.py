"""RLX-1 (registered 22 Dec, docs/agents/bc.md): relaxation-zone width with a COARSE driver (big brother with a resolution jump)
and with a driver whose upper wind disagrees with the interior. usage: rlx1.py truth DIR | reg DIR T1|T2 NRELAX"""
import sys, json, os, time, numpy as np
os.environ.setdefault('R3D_X64', '0'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r3d, r2_cases as C, jax, jax.numpy as jnp
NZ, DX, DT, NS, SUB = 30, 9000.0, 54.0, 4, 11
NXT, NYT, I0, J0, NXR, NYR = 160, 104, 32, 20, 96, 64; NOUT = 108; KEYS = ('mu', 'U', 'V', 'W', 'Th', 'phi')


def grid(nx, ny):
    zf, Tf, pf = C.rest_profile()
    return r3d.set_damping(r3d.make_grid(nx, ny, NZ, DX, DX, np.zeros((nx, ny)), zf, pf, 0.0, levels=r3d.tp_eta(NZ)), 7000.0), zf, Tf, pf


def start(gr, zf, Tf, pf):
    s = r3d.init_state(gr, zf, Tf, pf, u0=20.0); x = (np.arange(gr['nx']) + 0.5) * DX; y = (np.arange(gr['ny']) + 0.5) * DX
    phi = np.asarray(s['phi']) + gr['phib']; zm = 0.5 * (phi[..., 1:] + phi[..., :-1]) / r3d.G
    rr = np.sqrt(((x[:, None, None] - (I0 + 15) * DX) / 6e4) ** 2 + ((y[None, :, None] - (J0 + NYR / 2) * DX) / 6e4) ** 2 + ((zm - 3e3) / 2e3) ** 2)
    M = np.asarray(r3d.masses(s['mu'], gr)[0]); return dict(s, Th=jnp.asarray(np.asarray(s['Th']) + M * np.where(rr < 1, 2 * np.cos(.5 * np.pi * rr) ** 2, 0), jnp.asarray(s['Th']).dtype))


def coarse(a, n=8):
    """8 x 8 block means, bilinear back (periodic)"""
    A = np.asarray(a, float); sh = A.shape; b = A.reshape((sh[0] // n, n, sh[1] // n, n) + sh[2:]).mean((1, 3))
    for ax in (0, 1):
        x = (np.arange(sh[ax]) + 0.5) / n - 0.5; i = np.floor(x).astype(int); w = (x - i).reshape([-1 if k == ax else 1 for k in range(b.ndim)])
        b = (1 - w) * np.take(b, i % b.shape[ax], ax) + w * np.take(b, (i + 1) % b.shape[ax], ax)
    return b


def truth(D):
    os.makedirs(D, exist_ok=True); gr, zf, Tf, pf = grid(NXT, NYT); s = start(gr, zf, Tf, pf); win = lambda a: np.asarray(a)[I0:I0 + NXR, J0:J0 + NYR].astype(np.float32); t0 = time.time()
    def sv(t, s):
        k = int(round(t / (SUB * DT))); np.savez(f'{D}/h{k}.npz', **{q: win(s[q]) for q in KEYS}, **{'c_' + q: win(coarse(s[q])) for q in KEYS})
        if k % 12 == 0: print(k, round(time.time() - t0), bool(jnp.isfinite(s['Th']).all()), flush=True)
    sv(0, s); r3d.run(gr, s, DT, NS, NOUT * SUB * DT, every=SUB, cb=sv)


def reg(D, case, nr):
    gr, zf, Tf, pf = grid(NXR, NYR); gr = r3d.set_lbc(gr, DT, nrelax=nr); dt0 = jnp.asarray(gr['lbc']['F1m']).dtype
    if case == 'T1':
        z = {k: dict(np.load(f'{D}/h{k}.npz')) for k in range(NOUT + 1)}; s = {q: jnp.asarray(z[0][q]) for q in KEYS}; B = lambda k: {q: jnp.asarray(z[k]['c_' + q]) for q in KEYS}
    else:
        s = r3d.init_state(gr, zf, Tf, pf, u0=20.0); s = {q: jnp.asarray(s[q]) for q in KEYS}
        d = r3d.diag(s, gr); p = np.asarray(d['p']); dv = 5.0 * np.clip((4e4 - p) / 1e4, 0, 1); Mv = np.asarray(r3d.masses(s['mu'], gr)[2]); b = dict(s, V=s['V'] + jnp.asarray(Mv * dv, s['V'].dtype)); B = lambda k: {q: jnp.array(b[q], copy=True) for q in KEYS}
    s = r3d.refresh_slope(dict(s), gr); st = r3d.make_step(gr, DT, NS); many = jax.jit(lambda x: jax.lax.fori_loop(0, SUB, lambda _, y: st(y), x))
    nd = np.minimum(np.minimum(np.arange(NXR), NXR - 1 - np.arange(NXR))[:, None], np.minimum(np.arange(NYR), NYR - 1 - np.arange(NYR))[None]); inn = nd >= 18; band = (nd >= nr + 1) & (nd <= nr + 7); rec = []; t0 = time.time()
    for k in range(NOUT):
        s = many(dict(s, B0=B(k), B1=B(k + 1), tb=jnp.asarray(0., dt0), dtb=jnp.asarray(1. / SUB, dt0)))
        if (k + 1) % 12 == 0:
            d = r3d.diag(s, gr); w = np.asarray(d['w']); r = dict(h=round((k + 1) * SUB * DT / 3600, 1), wrms_band=float(np.sqrt((w[band] ** 2).mean())), wmax_in=float(np.abs(w[inn]).max()), finite=bool(np.isfinite(w).all()))
            if case == 'T1':
                t = r3d.diag({q: jnp.asarray(z[k + 1][q]) for q in KEYS}, gr); f = lambda n: np.asarray(d[n]) - np.asarray(t[n])
                r.update(uv=float(np.sqrt((f('u')[inn] ** 2 + f('v')[inn] ** 2).mean())), th=float(np.sqrt((f('th')[inn] ** 2).mean())), thmax=float(np.abs(f('th')[inn]).max()))
            else: r.update(v200=float(np.asarray(d['v'])[inn].max()))
            rec.append(r)
    L = [r for r in rec if r['h'] >= 5.9]; m = {q: float(np.mean([r[q] for r in L])) for q in L[0] if q not in ('h', 'finite')}
    out = dict(case=case, nrelax=nr, mean=m, finite=all(r['finite'] for r in rec), rec=rec, sec=round(time.time() - t0)); json.dump(out, open(f'{D}/{case}_{nr}.json', 'w')); print(case, nr, {q: round(v, 5) for q, v in m.items()}, out['finite'], out['sec'], flush=True)


if __name__ == '__main__':
    truth(sys.argv[2]) if sys.argv[1] == 'truth' else reg(sys.argv[2], sys.argv[3], int(sys.argv[4]))
