"""M4-2 (registered 13 Dec): XLA compile-time memory report ON THE T4 (no arrays allocated: ShapeDtypeStruct inputs) for the
full R4b program (730 x 490 x 75, dt 54 s, 4 acoustic steps, physics every 5 steps), variants of the physics strips.
usage: python3 m42_gpu.py out.json"""
import os, sys, json, time, numpy as np, jax, jax.numpy as jnp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r3d, r2_cases as C, r4phys, r4_cases as R4, r2c_bench as B
nx, ny, nz, dx, dt, ns = 730, 490, 75, 9000.0, 54.0, 4
hs = B.terrain(nx, ny, dx); zf, Tf, pf = C.rest_profile()
gr = r3d.set_damping(r3d.make_grid(nx, ny, nz, dx, dx, hs, zf, pf, 0.0, levels=r3d.tp_eta(75)), 7000.0)
gr['f'] = np.full((nx, ny), 3.7e-5)
SD = lambda t: jax.tree_util.tree_map(lambda a: jax.ShapeDtypeStruct(np.shape(a), jnp.float32 if np.asarray(a).dtype.kind == 'f' else np.asarray(a).dtype), t)
L2 = (nx, ny, nz); s = dict(mu=np.zeros((nx, ny)), U=np.zeros(L2), V=np.zeros(L2), W=np.zeros((nx, ny, nz + 1)), Th=np.zeros(L2), phi=np.zeros((nx, ny, nz + 1)), sl=np.zeros(L2 + (2,)))
def mem(f, *a):
    t = time.time(); m = jax.jit(f).lower(*a).compile().memory_analysis()
    return dict(arg=m.argument_size_in_bytes / 1e9, temp=m.temp_size_in_bytes / 1e9, out=m.output_size_in_bytes / 1e9, alias=m.alias_size_in_bytes / 1e9, compile_s=round(time.time() - t, 1))
res = {}
dry = r3d.make_stepper(gr, dt, ns)
res['dry_67steps'] = mem(lambda x: jax.lax.fori_loop(0, 67, lambda _, y: dry(y), x), SD(s)); print(res, flush=True)
s['Qv'] = np.zeros(L2)
cfg = R4.load_cfg(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'cyclone', 'kaggle_cfg', 'cand2_d10_sshr.json'))
stepper = r3d.make_stepper(gr, dt, ns)
for name, nb, loop in (('nb1', 1, False), ('nb10_map', 10, False), ('nb10_loop', 10, True), ('nb73_loop', 73, True), ('nb365_loop', 365, True)):
    try:
        M = r4phys.make_physics(cfg, nx, ny, nz, 270.0, 15.0, 80.0, extra=dict(evap_out=1, rad_every=2)); M.nblock = nb; M.strip_loop = loop; M.land = jnp.asarray(hs > 50.0)
        T_ = np.full((nz, nx, ny), 250.0, np.float32)
        cr = r4phys.make_carry(M, T_[-1], np.full((nx, ny), 302.0, np.float32), 160.0, 0.0, T_)
        crs = jax.tree_util.tree_map(lambda a: jax.ShapeDtypeStruct(np.shape(a), jnp.asarray(a).dtype), cr)
        ph = jax.eval_shape(lambda a, b: r4phys.physics(M, a, b, gr)[0], SD(s), crs)
        s2 = dict(SD(s), phys=ph)
        def interval(sc):
            a, b = sc; a = jax.lax.fori_loop(0, 5, lambda _, x: stepper(x), a); p, b, _ = r4phys.physics(M, a, b, gr); return (dict(a, phys=p), b)
        res[name] = mem(lambda sc: jax.lax.fori_loop(0, 13, lambda _, x: interval(x), sc), (s2, crs))
    except Exception as e:
        res[name] = dict(error=str(e)[:300])
    print(name, res[name], flush=True)
    json.dump(res, open(sys.argv[1], 'w'), indent=1)
