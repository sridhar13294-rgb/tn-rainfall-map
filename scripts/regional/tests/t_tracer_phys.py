"""Package tracer U1 (unset = identical), P1 (real columns budget), C1 (coupled smoke). python3 t_tracer_phys.py CODE_ROOT MODE OUT.npz
MODE unset | clda | p1base | p1rain | p1lf | c1base | c1rain | c1both. Small box 60 x 48 round Michaung +48 h."""
import sys, os, json, numpy as np
R, mode, OUT = sys.argv[1:4]; sys.path[:0] = [R + '/scripts/regional', R + '/scripts/cyclone/mm']
import jax, jax.numpy as jnp, r3d, r4phys, r5_link as L
S5 = '/tmp/claude-0/s5/'; idx = 144; z = np.load(S5 + 'r5b/lb_michaung.npz'); LB = {}
for k in z.files:
    a = z[k]; LB[k] = a[idx:idx + 1].copy() if a.ndim >= 3 and a.shape[0] > 200 else a
    del a
gr, mp, LON, LAT, info = L.domain(S5 + 'sa1/reg_oro_etopo.npz', nx=60, ny=48, lon0=79.3, lat0=10.4); nx, ny, nz = gr['nx'], gr['ny'], gr['nz']
s, _ = L.to_regional(L.lbc_columns(LB, 0), gr, LAT, LON, latv=mp['latv'])
d0 = r3d.diag(s, gr); T_low = np.asarray(d0['th'][..., 0] * (d0['p'][..., 0] / r3d.P0) ** r3d.KAP)
G = dict(lat=LB['lat'], lon=LB['lon'], land=LB['land'], tl=LB['tl'][0], sst=LB['sst'][0], w=LB.get('w0'), ts=LB.get('ts0')); LI = L.land_from_global(G, gr, LAT, LON, T_low, float(LB['bucket']))
cfg = dict(json.load(open(R + '/data/cyclone/kaggle_cfg/cand2_d10_sshr_cmb1.json'))['variants'][0]['set'])
rain = mode in ('p1rain', 'p1lf', 'c1rain', 'c1both'); cad = mode in ('clda', 'c1both')
if rain: cfg.update(rain_prog=1, rain_lf=1.0 if mode == 'p1lf' else 0.0)
if mode == 'p1base': cfg.update(aut_ev=1)
CS = 'src' in mode                                                 # cloudsrc tests: [p1|c1]src[_ifs|_det|_cda|_rp] (combinable), c1ifs = IFS v1 convection without the new source
if 'ifs' in mode: cfg = dict(json.load(open(R + '/data/cyclone/kaggle_cfg/cand2_d10_sshr_cmb1_ifs%s.json' % ('2' if 'ifs2' in mode else '')))['variants'][0]['set'])
if CS: cfg.update(cld_src=1, cld_det=1 if 'det' in mode else 0)
if 'cda' in mode: cad = True
if '_rp' in mode: rain = True; cfg.update(rain_prog=1)
dt, dtp = 36.0, 252.0; gr['smag'] = 0.25; gr['smag_dt'] = dt; gr['wdamp'] = True; gr['wdamp_dt'] = dt; gr = r3d.set_lbc(gr, dt)
M = r4phys.make_physics(cfg, nx, ny, nz, dtp, LAT, LON, extra=dict(evap_out=1, rad_every=2, tofd=0, conv_every=5), land=gr['land'])
c = r4phys.columns(s, gr); tf = r4phys.top_first; T, q, u, v = (tf(c[k]) for k in 'Tquv')
cr = r4phys.make_carry(M, T_low, LI['sst'].astype(np.float32), float(LB['doy0']), float(LB['utc0']), T, land_init=LI, q_start=q)
if mode.startswith('p1'):
    pp = (tf(c['pc']), tf(c['dpl']), tf(c['pw'])); dp = np.asarray(pp[1], float); A = lambda x: np.asarray(x, float); I = lambda x: (A(x) * dp).sum(0) / r4phys.mm2.G
    if CS: cr = dict(cr, om_dyn=tf(r4phys.omega_dyn(s, gr, c)).astype(jnp.float32))
    CP, LV = r4phys.CP_PHYS, r4phys.LV; keep = r4phys.DD_KEEP + (('rfus',) if rain else ()) + (('lf_ifs',) if 'ifs' in mode else ()); Vs = []; fin = True
    for n in range(12):
        tnd, c2, dd = r4phys.run_columns(M, T, q, u, v, c['ps'], pp, cr, 1, keep); cn = A(dd['cnet']); E = A(dd['E']); P = A(dd['rain']) + A(dd['caut'])
        w = lambda k: (I(c2[k]) - I(cr[k])) / dtp if k in cr else 0.0; dq = A(tnd['q']) - cn; dT = A(tnd['T']) + LV / CP * cn
        rW = I(dq) + w('cql') + w('qrp') + w('qsp') - (E - P); fus = (CP * I(dd['rfus']) if rain else 0.0) + (A(dd['lf_ifs']) if 'ifs' in mode else 0.0)
        rE = CP * I(dT) + LV * I(dq) - (CP * I(dd['h_bl']) + LV * E + CP * I(dd['rad_app']) + fus)
        o = dict(V1m=np.abs(rW).mean(), V1s=rW.mean(), V1p=np.percentile(abs(rW), 99), V2m=np.abs(rE).mean(), V2p=np.percentile(abs(rE), 99), P=P.mean() * 86400, Pls=A(dd['caut']).mean() * 86400, wr=float(I(c2['qrp']).mean()) if rain else 0, ws=float(I(c2['qsp']).mean()) if rain else 0, clw=float(I(c2['cql']).mean()), mincl=float(c2['cql'].min()), minq=float(min(c2['qrp'].min(), c2['qsp'].min())) if rain else 0)
        fin &= all(np.isfinite(A(x)).all() for x in (tnd['T'], tnd['q'], P)); Vs.append(o); print(n + 1, {k: float('%.4g' % x) for k, x in o.items()}, flush=True)
        T = T + dtp * tnd['T']; q = jnp.maximum(q + dtp * tnd['q'], 0); u = u + dtp * tnd['u']; v = v + dtp * tnd['v']; cr = c2
    print('P1', mode, 'finite', fin, 'worst calls 2-12', {k: float('%.3g' % max(o[k] for o in Vs[1:])) for k in ('V1m', 'V1p', 'V2m', 'V2p')}, 'worst calls 3-12', {k: float('%.3g' % max(o[k] for o in Vs[2:])) for k in ('V1m', 'V1p', 'V2m', 'V2p')}, 'mean rain mm/day', round(np.mean([o['P'] for o in Vs]), 2))
else:
    B = {k: jnp.asarray(s[k]) for k in L.PROG}; s = r3d.refresh_slope(dict(s), gr); s.update(B0=B, B1=B, tb=jnp.asarray(0.), dtb=jnp.asarray(0.))
    if cad: gr['xtr'] = ('Qc', 'Qa'); s.update(Qc=jnp.zeros_like(s['Qv']), Qa=jnp.zeros_like(s['Qv']))
    if rain: gr['xtr'] = tuple(gr.get('xtr', ())) + ('Qr', 'Qs'); s.update(Qr=jnp.zeros_like(s['Qv']), Qs=jnp.zeros_like(s['Qv']))
    if mode in ('c1rain', 'c1both') or 'cda' in mode or '_rp' in mode: gr['xtr_open'] = True
    many, p1 = r4phys.make_runner(gr, dt, 4, 7, M); ph, cr, dd = p1(s, cr); s = dict(s, phys=ph, mflux=jnp.asarray(0.))
    for k in ('Qc', 'Qa', 'Qr', 'Qs'):
        if 'set_' + k in dd: s[k] = dd['set_' + k]
    N = 3 if mode in ('unset', 'clda') else 28; s, cr = many(jax.tree_util.tree_map(lambda x: jnp.array(x, copy=True), (s, cr)), N); Mm = np.asarray(r3d.masses(s['mu'], gr)[0]); f = Mm * gr['dn'] / r3d.G
    print('C', mode, 'finite', all(bool(jnp.isfinite(s[k]).all()) for k in s if hasattr(s[k], 'ndim')), 'rain mean %.3f max %.1f mm' % (float(cr['rain'].mean()), float(cr['rain'].max())), {k: (round(float((np.asarray(s[k] / Mm) * f).sum(-1).mean()), 4), float(s[k].min())) for k in ('Qc', 'Qr', 'Qs') if k in s})
    c = r4phys.columns(s, gr); q_ = np.asarray(cr['cql'], float); a_ = np.asarray(cr['cfa'], float); dp_ = np.asarray(tf(c['dpl']), float); cw = (q_ * dp_).sum(0) / r3d.G
    print('   cloud water column mean %.3f p99 %.2f max %.2f kg/m2; largest cell value %.2f g/kg, min %.1e; cover>0.5 share %.2f; mslp-like ps min %.1f hPa' % (cw.mean(), np.percentile(cw, 99), cw.max(), 1e3 * q_.max(), q_.min(), (a_.max(0) > .5).mean(), float(np.asarray(c['ps']).min()) / 100))
    if CS:
        o = np.asarray(r4phys.omega_dyn(s, gr, c), float); w = np.asarray(c['d']['w'], float); wm = 0.5 * (w[..., :-1] + w[..., 1:]); rho = np.asarray(c['pc'], float) / (r3d.RD * np.asarray(c['T'], float)); g_ = -rho * r3d.G * wm
        b = np.zeros(o.shape, bool); b[6:-6, 6:-6] = True; b &= np.abs(wm) > .05; print('   O1b omega vs -rho g w: n %d corr %.4f slope %.3f' % (b.sum(), np.corrcoef(o[b], g_[b])[0, 1], (o[b] * g_[b]).sum() / (g_[b] ** 2).sum()))
    np.savez(OUT, **{k: np.asarray(s[k]) for k in ('mu', 'U', 'V', 'W', 'Th', 'phi', 'Qv')}, rain=np.asarray(cr['rain']), cql=np.asarray(cr['cql']), **{k: np.asarray(s[k]) for k in ('Qc', 'Qa') if k in s})
