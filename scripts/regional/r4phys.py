"""MEGAM-R build step 4 (Stage 3, docs/regional_spec.md; test R4 registered in docs/rootcause.md 13 Dec 09:40 IST).

Couples the MEGAM column physics - the SAME code as the global model (scripts/cyclone/mm/mm2.py: Model.column and
Model.surface_cols) - to the regional core r3d.py:
  * every physics interval dtp (a whole number of dynamics steps) the regional columns are handed to Model.column in its
    own layout ([L, X, Y], top first, SI) with the regional model's own full (moist) hydrostatic layer pressures;
  * the returned tendencies (T, q, u, v, plus the prognostic cloud's net condensation cnet, which the global model applies
    as a split step) are HELD and added to the large-step tendencies until the next call (WRF practice);
  * Model.surface_cols updates the surface/cloud carry exactly as in the global model (sea surface, rain, clouds, radiation
    cache, skin).
Conversions (water conserved exactly): the physics changes specific humidity q at fixed layer pressure thickness dp, i.e.
adds water mass dq dp / g; the core carries qv per DRY mass with dry layer mass M dn / g = dp / (g (1 + qv)), so
dqv = dq (1 + qv). Temperature: d(theta) = dT (P0 / p)^kappa at the layer's pressure.
Clouds (cloud fraction, cloud water) stay in the physics carry, not advected - as in the adopted global configuration
(cand2: cld_prog 2, cld_adv off).
"""
import os, sys, numpy as np, jax, jax.numpy as jnp
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..', 'cyclone', 'mm'))
import r3d
import mm2
from mm2 import LV, CP as CP_PHYS

P0, KAP = r3d.P0, r3d.KAP


def make_physics(cfg_set, nx, ny, nz, dtp, lat, lon, extra=None, land=None):
    """an mm2.Model holding only what column()/surface_cols() use, for an nx x ny regional grid (no global grid built)."""
    M = mm2.Model.__new__(mm2.Model)
    S = dict(mm2.DEFAULTS); S.update(cfg_set or {}); S.update(extra or {})
    M.S = S; M.dt_s = float(dtp); M.hyb = True
    M.ntrunc = int(S.get('ifs_n') or 170)                         # SA-2 (16 Dec): tau_ifs N (__init__ is skipped here); 170 = the T170 tuning
    s_ = np.linspace(0.01, 0.99, nz).astype(np.float32)           # placeholders; hyb=True replaces them by pres()
    M.sig = s_; M.dsig = np.full(nz, 1.0 / nz, np.float32); M.sigb = np.linspace(0, 1, nz + 1).astype(np.float32)
    M.land = jnp.zeros((nx, ny), bool) if land is None else jnp.asarray(land, bool)   # R5 5.6: real land mask
    M.LA = np.broadcast_to(np.asarray(lat, np.float32), (nx, ny)).copy(); M.LO = np.broadcast_to(np.asarray(lon, np.float32), (nx, ny)).copy()
    M.dx_m = float(S.get('dx_m', 9000.0))                          # 21 Dec: grid spacing for phys_ifs (IFS 6.27); was 111.2e3*180/len(M.lat) = 10 008 km here
    M.lat = np.zeros(2); M.sppt_on = False; M.gw = None; M.veg = None; M._jit = {}
    if S.get('tofd', 0) or S.get('gwd', 0):                        # SA-7 (16 Dec): sub-grid orography for TOFD at 9 km (was always off: M.gw None)
        M.gw = mm2.load_gwd(S.get('gwd_file'), M.LA, M.LO)
        if M.gw is not None and land is not None:                  # SA-7 A2: no sub-grid orography at 9 km sea points (0.5° field bleeds 2 cells offshore)
            M.gw = dict(M.gw, mu=M.gw['mu'] * jnp.asarray(land, jnp.float32))
    M.fcor = jnp.asarray(2 * 7.292e-5 * np.sin(np.radians(M.LA)), jnp.float32)
    M._pp = None
    M.pres = lambda ps, xp=jnp: M._pp                              # the regional column pressures, set before each call
    return M


def make_carry(M, T_low, sst, doy0, utc0, T_start, land_init=None, q_start=None):
    """the physics carry as mm2.Model.init builds it, for the options in M.S (sea points; land fields unused at sea).
    T_start [L, X, Y] (top first): the START temperature - column() relaxes the layers above sigma = rad_top toward it
    (T0 = 0 here was the 13 Dec input error: stratosphere pulled toward 0 K)."""
    S = M.S; nx, ny = sst.shape; L = len(M.sig); z2 = jnp.zeros((nx, ny), jnp.float32); z3 = jnp.zeros((L, nx, ny), jnp.float32)
    cr = dict(sst=jnp.asarray(sst, jnp.float32), tl=jnp.asarray(T_low, jnp.float32), w=jnp.full((nx, ny), 0.6 * S['bucket'] * 1000, jnp.float32),
              rain=z2, t=jnp.float32(0.0), sst0=jnp.asarray(sst, jnp.float32), T0=jnp.asarray(T_start, jnp.float32), prm=M.params(), doy0=jnp.float32(doy0), utc0=jnp.float32(utc0))
    if S.get('evap_out', 0): cr['evap'] = z2
    if S.get('q_adv', 0):                                            # (21 Dec) IFS trigger / QCV moisture-advection term: q_last must be the START humidity
        assert q_start is not None, 'q_adv needs q_start (top-first [L, X, Y])'
        cr.update(q_adv=z3, q_last=jnp.asarray(q_start, jnp.float32), dqp=z3)
        if S.get('phys_ifs', 0) >= 2: cr.update(t_adv=z3, t_last=jnp.asarray(T_start, jnp.float32), dtp=z3)   # 22 Dec: IFS v2 also needs dT/dt|adv (6.31, 6.33, 6.35)
    if S.get('sfc_mo', 0): cr['q0v'] = z2
    if S.get('cld_src', 0): cr['om_dyn'] = z3                       # 23 Dec: omega of the core for the cloud source (cloudsrc.py)
    if S.get('cld_prog', 0):
        cr.update(cfa=z3, cql=z3, cTp=z3, cinit=z2)
        if S['cld_prog'] >= 2: cr['cnet'] = z3
        if S.get('rain_prog', 0):                                  # 22 Dec: prognostic rain/snow (rainfall.py)
            assert S['cld_prog'] >= 2; cr.update(qrp=z3, qsp=z3)
    if S.get('skin_ifs', 0): cr['ts'] = jnp.stack([jnp.asarray(T_low, jnp.float32)] * 4)
    if land_init is not None:                                      # R5 5.6 (16 Dec): land start from the global model's carry
        for k in ('tl', 'w'):
            if land_init.get(k) is not None: cr[k] = jnp.asarray(land_init[k], jnp.float32)
        if S.get('skin_ifs', 0) and land_init.get('ts') is not None: cr['ts'] = jnp.asarray(land_init['ts'], jnp.float32)
        if land_init.get('z0') is not None: cr['z0l'] = jnp.asarray(land_init['z0'], jnp.float32)   # HR-Z0 (21 Dec)
    if S.get('soil_fr', 0): cr['tl2'] = jnp.asarray(T_low, jnp.float32)
    if S.get('land_rc', 0): cr['swd'] = z2
    if S['rad'] == 'radcloud' and S['rad_every'] > 1:
        cr['rad'] = dict(heating=z3, sw_net_sfc=z2, lw_dn_sfc=z2, olr=z2, cover=z2)
        if S.get('ent_top', 0): cr['rad'].update(lw_cld=z3, cloud=z3)
    if int(S.get('conv_every', 0)) > 1:                            # TRG-3 (16 Dec): held convection + accumulated boundary-layer forcing
        cr['conv'] = dict(dTc=z3, dqc=z3, dTs=z3, dqs=z3, du=z3, dv=z3, Pmf=z3, cm=z3, on_dp=z2, on_sh=z2, Mcu=z3, accT=z3, accq=z3, T0c=z3, q0c=z3)
        if S.get('cld_src', 0) and S.get('cld_det', 0): cr['conv'].update(Dd=z3, Dl=z3)   # 23 Dec: detrained air and condensate held with the convection
        if S.get('phys_ifs', 0): cr['conv']['Pifs'] = z2; cr['conv']['LFifs'] = z2   # 21 Dec: held IFS surface rain + fusion heat
    assert not S.get('cld_fix', 0) and not S.get('ocean3d'), 'options not wired for the regional model yet'   # q_adv wired 21 Dec (make_carry q_start)
    return cr


top_first = lambda a: jnp.moveaxis(a, -1, 0)[::-1]                # [nx, ny, nz] (k = 0 ground) -> [L, nx, ny] (top first)
ground_first = lambda a: jnp.moveaxis(a[::-1], 0, -1)


def columns(s, gr):
    """regional state -> physics column fields (full moist hydrostatic pressures)."""
    d = r3d.diag(s, gr); qv = d['qv']; dn = r3d.J(gr, 'dn')
    dpl = d['M'] * dn * (1.0 + qv)                                 # full layer pressure thickness (Pa)
    pw = gr['pt'] + jnp.cumsum(dpl[..., ::-1], axis=-1)[..., ::-1]
    pw = jnp.concatenate([pw, jnp.full(pw.shape[:-1] + (1,), gr['pt'])], axis=-1)   # interfaces, k = 0 ground .. nz lid
    lo, hi = pw[..., :-1], pw[..., 1:]
    pc = (lo - hi) / jnp.log(lo / hi)
    T = d['th'] * (pc / P0) ** KAP
    um = 0.5 * (d['u'] + r3d.xm(d['u'])); vm = 0.5 * (d['v'] + r3d.ym(d['v']))
    return dict(d=d, qv=qv, dpl=dpl, pw=pw, pc=pc, T=T, q=qv / (1.0 + qv), u=um, v=vm, ps=pw[..., 0])


DD_MIN = ('cnet', 'caut', 'rain')                                  # what the coupler itself needs
DD_KEEP = DD_MIN + ('E', 'h_bl', 'h_deep', 'h_shal', 'h_lsc', 'h_evap', 'rad_app', 'hbl')   # + process diagnostics (breakdown only)


def _cols(M, T, q, u, v, ps, pp, cr, land, LA, LO, keep_dd=DD_KEEP, gw=None):
    """column() + surface_cols() on one block of columns (the Model's per-column attributes set to the block)."""
    keep = (M.land, M.LA, M.LO, M.fcor, M.gw)
    M.land, M.LA, M.LO = land, LA, LO; M.gw = gw if gw is not None else M.gw;   # SA-7: sub-grid orography cut to the block like land
    M.fcor = 2 * 7.292e-5 * jnp.sin(jnp.radians(LA)); M._pp = pp
    try:
        tnd, dd = M.column(T, q, u, v, ps, cr, rad_fresh=True, om=cr.get('om_dyn'))
        cr2 = M.surface_cols(T, q, u, v, ps, cr, tnd, dd)
    finally:
        M.land, M.LA, M.LO, M.fcor, M.gw = keep
    return tnd, cr2, {k: dd[k] for k in keep_dd if k in dd}


def run_columns_loop(M, T, q, u, v, ps, pp, cr, nblock, keep_dd):
    """R4b attempt 3 (iii): strips cut with dynamic_slice inside a fori_loop and written back with dynamic_update_slice
    into full-size outputs, so no stacked copy of the inputs or outputs is made (lax.map stacks both)."""
    nx, ny = ps.shape; assert nx % nblock == 0, (nx, nblock); w = nx // nblock
    land, LA, LO = jnp.asarray(M.land), jnp.asarray(M.LA, jnp.float32), jnp.asarray(M.LO, jnp.float32)
    ins = dict(T=T, q=q, u=u, v=v, ps=ps, pp=pp, cr=cr, land=land, LA=LA, LO=LO, **({'gw': M.gw} if M.gw is not None else {}))
    sp = lambda a: hasattr(a, 'shape') and a.ndim >= 2 and tuple(a.shape[-2:]) == (nx, ny)
    def cut(a, i):
        return jax.lax.dynamic_slice_in_dim(a, i * w, w, axis=a.ndim - 2) if sp(a) else a
    def one(i):
        a = jax.tree_util.tree_map(lambda x: cut(x, i), ins)
        return _cols(M, a['T'], a['q'], a['u'], a['v'], a['ps'], a['pp'], a['cr'], a['land'], a['LA'], a['LO'], keep_dd, a.get('gw'))
    shp = jax.eval_shape(one, 0)
    def full(sd):                                                   # full-size output buffer for a strip-shaped leaf
        s_ = tuple(sd.shape)
        if len(s_) >= 2 and s_[-2:] == (w, ny):
            return jnp.zeros(s_[:-2] + (nx, ny), sd.dtype)
        return jnp.zeros(s_, sd.dtype)
    out0 = jax.tree_util.tree_map(full, shp)
    def body(i, acc):
        o = one(i)
        def put(A, x):
            if A.ndim >= 2 and tuple(A.shape[-2:]) == (nx, ny) and tuple(x.shape[-2:]) == (w, ny):
                return jax.lax.dynamic_update_slice_in_dim(A, x, i * w, axis=A.ndim - 2)
            return x
        return jax.tree_util.tree_map(put, acc, o)
    return jax.lax.fori_loop(0, nblock, body, out0)


def run_columns(M, T, q, u, v, ps, pp, cr, nblock, keep_dd=DD_KEEP):
    """R4b attempt 2 (13 Dec): the physics over the domain in nblock x-strips with jax.lax.map (columns are
    independent), so the column temporaries exist for one strip at a time. nblock = 1: the whole domain at once."""
    nx, ny = ps.shape
    land, LA, LO = jnp.asarray(M.land), jnp.asarray(M.LA, jnp.float32), jnp.asarray(M.LO, jnp.float32)
    if nblock <= 1:
        return _cols(M, T, q, u, v, ps, pp, cr, land, LA, LO, keep_dd)
    if getattr(M, 'strip_loop', False):
        return run_columns_loop(M, T, q, u, v, ps, pp, cr, nblock, keep_dd)
    assert ny % nblock == 0, (ny, nblock); w = ny // nblock
    sp = lambda a: hasattr(a, 'shape') and a.ndim >= 2 and tuple(a.shape[-2:]) == (nx, ny)
    # strips along y (14 Dec, R4b on two GPUs: the domain is split along x between the devices; strips along x would
    # force a reshuffle across GPUs)
    def split(a):                                                  # [..., nx, ny] -> [nblock, ..., nx, w]
        b = a.reshape(a.shape[:-1] + (nblock, w)); return jnp.moveaxis(b, -2, 0)
    def merge(a):                                                  # [nblock, ..., nx, w] -> [..., nx, ny]
        b = jnp.moveaxis(a, 0, -2); return b.reshape(b.shape[:-2] + (ny,))
    ins = dict(T=T, q=q, u=u, v=v, ps=ps, pp=pp, cr=cr, land=land, LA=LA, LO=LO, **({'gw': M.gw} if M.gw is not None else {}))
    leaves, tdef = jax.tree_util.tree_flatten(ins)
    flags = [sp(l) for l in leaves]
    xs = [split(l) for l, f in zip(leaves, flags) if f]
    def body(xb):
        it = iter(xb); lv = [next(it) if f else l for l, f in zip(leaves, flags)]
        a = jax.tree_util.tree_unflatten(tdef, lv)
        return _cols(M, a['T'], a['q'], a['u'], a['v'], a['ps'], a['pp'], a['cr'], a['land'], a['LA'], a['LO'], keep_dd, a.get('gw'))
    out = jax.lax.map(body, xs)
    return jax.tree_util.tree_map(lambda a: merge(a) if (a.ndim >= 3 and a.shape[-1] == w and a.shape[-2] == nx) else a[0], out)


def omega_dyn(s, gr, c):
    """dp/dt following the air (Pa/s, [nx, ny, nz]) from the core's own mass fluxes: p_dry = B mu + ..., so
    omega = B (dmu/dt + V.grad mu) + Omega at the layer, x (1 + qv) for the vapour's weight."""
    Om, dmu = r3d.omega(s['U'], s['V'], gr); mu = r3d.mufull(s['mu'], gr); d = c['d']
    fx = d['u'] * ((r3d.xp(mu) - mu) / gr['dx'])[..., None]; fy = d['v'] * ((r3d.yp(mu) - mu) / gr['dy'])[..., None]
    adv = 0.5 * (fx + r3d.xm(fx)) + 0.5 * (fy + r3d.ym(fy))
    if r3d.MF(gr): adv = adv * r3d.m3(gr)
    return (r3d.J(gr, 'Bm') * (dmu[..., None] + adv) + 0.5 * (Om[..., :-1] + Om[..., 1:])) * (1.0 + c['qv'])


def physics(M, s, cr, gr, full_diag=False):
    """one physics call: returns the held tendencies (coupled: per unit eta, as the core's R) and the new carry."""
    c = columns(s, gr)
    pp = (top_first(c['pc']), top_first(c['dpl']), top_first(c['pw']))
    T, q, u, v = (top_first(c[k]) for k in ('T', 'q', 'u', 'v'))
    cadv = 'Qc' in s and 'cql' in cr                               # SA-5: cloud carried by the dynamics -> physics starts from the moved cloud
    if cadv:
        Mm_ = c['d']['M']
        cr = dict(cr, cql=top_first(jnp.maximum(s['Qc'] / Mm_, 0.0) / (1.0 + c['qv'])), cfa=top_first(jnp.clip(s['Qa'] / Mm_, 0.0, 1.0)))
    if 'om_dyn' in cr: cr = dict(cr, om_dyn=top_first(omega_dyn(s, gr, c)).astype(jnp.float32))
    radv = 'Qr' in s and 'qrp' in cr                               # rain_prog (22 Dec): rain and snow carried by the dynamics
    if radv:
        Mr_ = c['d']['M']
        cr = dict(cr, **{k: top_first(jnp.maximum(s[K] / Mr_, 0.0) / (1.0 + c['qv'])) for K, k in (('Qr', 'qrp'), ('Qs', 'qsp'))})
    tnd, cr2, dd = run_columns(M, T, q, u, v, c['ps'], pp, cr, getattr(M, 'nblock', 1), DD_KEEP if full_diag else DD_MIN)
    dT, dq = tnd['T'], tnd['q']
    if 'cnet' in dd:                                               # the global model's cloud_apply split step, applied as a held tendency
        dT = dT + LV / CP_PHYS * dd['cnet']; dq = dq - dd['cnet']
    Mm, Mu, Mv = c['d']['M'], c['d']['Mu'], c['d']['Mv']
    phys = dict(Th=Mm * ground_first(dT) * (P0 / c['pc']) ** KAP,
                Qv=Mm * ground_first(dq) * (1.0 + c['qv']),
                U=Mu * r3d.avx(ground_first(tnd['u'])), V=Mv * r3d.avy(ground_first(tnd['v'])))
    if r3d.MF(gr):                                                 # coupled U = M u / m (map factors, step 5)
        phys['U'] = phys['U'] / r3d.m3(gr); phys['V'] = phys['V'] / r3d.m3(gr, 'm_v')
    if M.S.get('phys_off'):                                        # dynamics-only check (physics carry still updated)
        phys = jax.tree_util.tree_map(jnp.zeros_like, phys)
    if cadv:                                                       # the physics' new cloud goes back into the dynamics state
        fq = jnp.maximum(cr2['cql'], 0.0); fa = jnp.where(fq < 1e-8, 0.0, jnp.clip(cr2['cfa'], 0.0, 1.0))
        dd = dict(dd, set_Qc=Mm * ground_first(fq) * (1.0 + c['qv']), set_Qa=Mm * ground_first(fa))
    if radv:
        dd = dict(dd, **{'set_' + K: Mm * ground_first(cr2[k]) * (1.0 + c['qv']) for K, k in (('Qr', 'qrp'), ('Qs', 'qsp'))})
    return phys, cr2, dd


def water(s, cr, gr):
    """column water (kg m-2) as the sum of vapour (core) and cloud water (physics carry)."""
    c = columns(s, gr)
    vap = jnp.sum(c['qv'] * c['d']['M'] * r3d.J(gr, 'dn'), axis=-1) / mm2.G
    cl = jnp.sum(cr['cql'] * top_first(c['dpl']), axis=0) / mm2.G if 'cql' in cr else 0.0
    return vap, cl


SETUP_ONLY = ('Db', 'Mb', 'peb', 'phibm', 'thb')                  # base-state arrays not read by the step or the physics
# (measured 14 Dec by tracing the R4a step + physics; a step that did read one would fail with KeyError, not silently)


def shard(tree, nx, mesh):
    """R4b two GPUs: arrays with the x dimension on axis 0 ([nx, ...]) or axis 1 ([L or 4, nx, ny]) are split along x
    over the devices of `mesh` (axis name 'x'); everything else replicated. XLA's SPMD partitioner then runs the
    jitted step on both GPUs and exchanges the halo columns itself."""
    from jax.sharding import NamedSharding, PartitionSpec as P
    def put(a):
        if not hasattr(a, 'shape'):
            return a
        if a.ndim >= 1 and a.shape[0] == nx:
            return jax.device_put(a, NamedSharding(mesh, P('x')))
        if a.ndim >= 3 and a.shape[1] == nx:
            return jax.device_put(a, NamedSharding(mesh, P(None, 'x')))
        return jax.device_put(a, NamedSharding(mesh, P()))
    return jax.tree_util.tree_map(put, tree)


def split_grid(gr):
    """R4b attempt 3: the grid's large arrays (base state etc.) as one shared set of device arrays, passed to the jitted
    functions as ARGUMENTS; closed over, every executable kept its own constant copy (~2 GB at 730 x 490 x 75)."""
    big = {k: jnp.asarray(v) for k, v in gr.items() if isinstance(v, np.ndarray) and v.size > 4096 and k not in SETUP_ONLY}
    small = {k: v for k, v in gr.items() if k not in big and k not in SETUP_ONLY}
    return big, small


def make_runner(gr, dt, ns, nphys, M):
    """jitted: nphys dynamics steps with the held physics tendencies, then one physics call. The grid's big arrays go in
    as arguments (one device copy); the returned functions keep the old call signatures."""
    G, small = split_grid(gr)
    if getattr(M, 'mesh', None) is not None:
        G = shard(G, gr['nx'], M.mesh)
    def interval(sc, Gd):
        g = dict(small, **Gd); step = r3d.make_step(g, dt, ns)
        s, cr = sc
        s = jax.lax.fori_loop(0, nphys, lambda _, x: step(x), s)
        phys, cr, dd = physics(M, s, cr, g)
        if 'set_Qc' in dd:
            s = dict(s, Qc=dd['set_Qc'], Qa=dd['set_Qa'])
        if 'set_Qr' in dd:
            s = dict(s, Qr=dd['set_Qr'], Qs=dd['set_Qs'])
        return (dict(s, phys=phys), cr)
    # donate the (state, carry) argument: the outputs reuse its buffers (R4b attempt 4; callers rebind s, cr)
    _many = jax.jit(lambda sc, Gd, k: jax.lax.fori_loop(0, k, lambda _, x: interval(x, Gd), sc), static_argnums=2, donate_argnums=0)
    _p1 = jax.jit(lambda s, cr, Gd: physics(M, s, cr, dict(small, **Gd), full_diag=True))
    return (lambda sc, k: _many(sc, G, k)), (lambda s, cr: _p1(s, cr, G))
