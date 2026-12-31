"""R5 build 5.6 checks LS-1 / LS-2 (registered 16 Dec 03:40 IST): land surface in the 9 km physics.
global stage  (float32, as hind2): Michaung start as r5_st.py, then the global run for HOURS saving the box columns and the
              land / sea surface every global step (r5_link.global_lbc) -> LB npz.
regional stage (float32 physics run): 9 km start from save 0 + land start from the global carry (r5_link.land_from_global),
              twice-DFI, full adopted physics (tofd off: no sub-grid orography for 9 km), rad_every 2, dt 36 s, ns 4, physics
              every 7 steps, Smagorinsky 0.25 + w damping, boundaries HELD at the start, HOURS hours.
LS-1: no missing values; 9 km land fields within the global land range over the box; land-point count = grid's.
LS-2: finite; land temperature mean over 9 km land points of 8-15 N, 76-80.5 E rises >= 5 K by 06 UTC; within 3 K of the
      global model's land temperature at 06 UTC on the same points; sea SST change <= 0.5 K mean; dry mass 1e-6.
usage: R3D_X64=0 python r5_ls.py global LIB CFG STORM HOURS LB_NPZ
       R3D_X64=0 python r5_ls.py regional LB_NPZ ORO CFG_REGIONAL HOURS OUT"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); MM = os.path.join(HERE, '..', 'cyclone', 'mm')
sys.path.insert(0, HERE); sys.path.insert(0, MM); sys.path.insert(0, os.path.join(HERE, '..', 'cyclone', 'analysis'))
import jax, jax.numpy as jnp
STAGE = sys.argv[1]; t0 = time.time()
if STAGE == 'global':
    LIB, CFG, STORM, HOURS, LBF = sys.argv[2:7]
    import mm2, ourens as O, landinit, r5_link as L
    C_ = json.load(open(CFG)); var = C_['variants'][0]
    Z = dict(np.load(LIB)); TT = [str(t) for t in Z['times']]; V3 = [str(v) for v in Z['v3']]; V2 = [str(v) for v in Z['v2']]
    SID = os.environ.get('R5_SID')                                  # 22 Dec (verify): pick the storm by best-track id (unnamed storms); unset = by name as before
    NOSTORM = os.environ.get('R5_NOSTORM') == '1'                    # 22 Dec (agent/rain): rain event without a cyclone - STORM is only a label, start = R5_T0, no bogus / relocation, no best track
    if NOSTORM: assert os.environ.get('R5_T0'), 'R5_NOSTORM=1 needs R5_T0=YYYY-MM-DDTHH'; g = None
    else: s_ = [s for s in O.LIBL if (s['sid'] == SID if SID else s['name'] == STORM)][0]; g = O.gen_time(s_)
    if os.environ.get('R5_T0'): import datetime as _dt; g = _dt.datetime.strptime(os.environ['R5_T0'], '%Y-%m-%dT%H')   # 20 Dec: later start inside the 9 km box
    key = g.strftime('%Y-%m-%dT%H'); k = TT.index(key)
    P0 = [] if NOSTORM else O.path_of(s_); st0 = next(((p[1], p[2], p[3]) for p in P0 if p[0] >= g), None)
    if os.environ.get('R5_STORM') and not NOSTORM: st0 = tuple(float(q) for q in os.environ['R5_STORM'].split(','))   # ops2 (23 Dec): 'lat,lon,vmax_kt' as a live advisory gives it, instead of the best track
    f3 = {v: Z['f3'][k, V3.index(v)] for v in V3}; F2k = Z['f2'][k]
    if os.environ.get('R5_SOILW'):                                   # LAND-10 (31 Dec): root-zone soil water (ERA5 layers 1-4, weights of a middle IFS root profile) instead of the top 7 cm; NaN over sea (the start files hold 0 there)
        from scipy.interpolate import RegularGridInterpolator as _RI
        sw_ = np.load(os.environ['R5_SOILW'])[key]; q_ = np.load(os.environ['R5_SOILW']); d_ = (sw_[0] > 0.001).astype(float); r_ = np.nan_to_num(np.tensordot(np.array([.27, .38, .28, .07]), sw_, (0, 0))) * d_
        pt_ = np.stack(np.meshgrid(Z['lats'], Z['lons'], indexing='ij'), -1); f_ = lambda y: _RI((q_['lats'], np.r_[q_['lons'], 360.0]), np.c_[y, y[:, :1]])(pt_)
        F2k = F2k.copy(); c_ = f_(d_); F2k[V2.index('volumetric_soil_water_layer_1')] = np.where(c_ > .05, f_(r_) / np.maximum(c_, .05), np.nan); print('R5_SOILW: root-zone soil water', key, flush=True)
    M = mm2.Model(var.get('grid', C_.get('grid', 'T170')), var.get('layers', 32), C_.get('dt_min', 20.0), var.get('set'))
    pk = C_.get('sst_hr_pack')
    if pk and os.path.exists(pk):
        zz = np.load(pk); kk = 's' + g.strftime('%Y%m%d%H')
        if kk in zz.files:
            np.savez('/kaggle/working/_sst_hr.npz', sst=zz[kk], lat=zz['lat'], lon=zz['lon']); M.S['sst_hr'] = '/kaggle/working/_sst_hr.npz'
        else: print('WARNING: no 0.25 deg SST for', key, 'in', pk, '- the library SST (1.5 deg) is used', flush=True)
    if NOSTORM and pk and 'sst_hr' not in M.S: raise SystemExit(f'R5_NOSTORM: 0.25 deg SST for {key} missing ({pk}) - stopped before using GPU time')
    if os.environ.get('R5_GANA'): M.S['ana_hr'] = os.environ['R5_GANA']   # 23 Dec (agent/rain): 80 km start from the ERA5 0.25 deg / 37-level pack (path) inside its box
    state, carry = M.init(f3, Z['levs'], Z['lats'], Z['lons'], F2k[V2.index('surface_pressure')], F2k[V2.index('geopotential_at_surface')] / 9.80616,
                          F2k[V2.index('sea_surface_temperature')], F2k[V2.index('land_sea_mask')],
                          storm=None if NOSTORM else dict(lat=st0[0], lon=st0[1], vmax_kt=st0[2] or 25.0), when=g, **landinit.land_kwargs(F2k, V2))
    M.build(g); state = M.dfi(state)
    kw_ = {}                                                                     # TROP-1 (30 Dec): larger cut-out / rarer output for diagnosis; default unchanged
    if os.environ.get('R5_BOX'): kw_['box'] = tuple(float(q) for q in os.environ['R5_BOX'].split(','))
    if os.environ.get('R5_EVERY'): kw_['every'] = int(os.environ['R5_EVERY'])
    LB = L.global_lbc(M, state, carry, float(HOURS), **kw_)
    np.savez(LBF, **LB, **(dict(sid=SID) if SID else {}), **({'nostorm': 1} if NOSTORM else {}), storm=STORM, t0=key, doy0=float(M.doy0), utc0=float(M.utc0), bucket=float(M.S['bucket']))
    print('global boundary data saved', {k: np.asarray(v).shape for k, v in LB.items() if np.ndim(v) > 1}, round(time.time() - t0), flush=True)
    sys.exit(0)

LBF, ORO, CFGR, HOURS, OUT = sys.argv[2:7]
import r3d, r4phys, r5_link as L
LB = dict(np.load(LBF)); hours = float(HOURS); res = dict(storm=str(LB['storm']), t0=str(LB['t0']))
gr, mp, LON, LAT, info = L.domain(ORO, **L.dom_env()); nx, ny, nz = gr['nx'], gr['ny'], gr['nz']
s, aux = L.to_regional(L.lbc_columns(LB, 0), gr, LAT, LON, latv=mp['latv'])
d0 = r3d.diag(s, gr); T_low = np.asarray(d0['th'][..., 0] * (d0['p'][..., 0] / r3d.P0) ** r3d.KAP)
G = dict(lat=LB['lat'], lon=LB['lon'], land=LB['land'], tl=LB['tl'][0], sst=LB['sst'][0], w=LB.get('w0'), ts=LB.get('ts0'))
LI = L.land_from_global(G, gr, LAT, LON, T_low, float(LB['bucket']))
land = gr['land']; lg = np.asarray(LB['land'], bool)
# ---- LS-1
miss = {k: int((~np.isfinite(LI[k])).sum()) for k in ('tl', 'w', 'ts', 'sst') if k in LI}
rng = lambda F: (float(np.min(F[lg])), float(np.max(F[lg])))
ls1 = dict(missing=miss, n_land=int(land.sum()), n_land_grid=int(gr['land'].sum()), gaps_filled_tl=LI['n_gap_tl'],
           tl_9km=[float(LI['tl'][land].min()), float(LI['tl'][land].max())], tl_glob=rng(LB['tl'][0]),
           w_9km=[float(LI['w'][land].min()), float(LI['w'][land].max())] if 'w' in LI else None,
           w_glob=rng(LB['w0']) if 'w0' in LB else None)
ls1['PASS'] = bool(sum(miss.values()) == 0 and ls1['n_land'] == ls1['n_land_grid']
                   and ls1['tl_glob'][0] - 1e-3 <= ls1['tl_9km'][0] and ls1['tl_9km'][1] <= ls1['tl_glob'][1] + 1e-3
                   and (ls1['w_9km'] is None or (ls1['w_glob'][0] - 1e-3 <= ls1['w_9km'][0] and ls1['w_9km'][1] <= ls1['w_glob'][1] + 1e-3)))
res['LS1'] = ls1; print('LS-1', json.dumps(ls1), flush=True); json.dump(res, open(OUT, 'w'), indent=1)
# ---- LS-2 run
dt, ns, nphys = 4.0 * gr['dx'] / 1000.0, 4, int(os.environ.get('R5_NPHYS', 7))
gr['smag'] = 0.25; gr['smag_dt'] = dt; gr['wdamp'] = True; gr['wdamp_dt'] = dt
gr = r3d.set_lbc(gr, dt)
B = {k: jnp.asarray(s[k]) for k in L.PROG}
B1 = {k: jnp.array(v, copy=True) for k, v in B.items()}            # separate buffers: the physics runner donates its input
s = r3d.refresh_slope(dict(s), gr); s.update(B0=B, B1=B1, tb=jnp.asarray(0.0), dtb=jnp.asarray(0.0))
s = L.tdfi(gr, s, dt, ns)
cfg = json.load(open(CFGR))['variants'][0]['set']
M = r4phys.make_physics(cfg, nx, ny, nz, dt * nphys, LAT, LON, extra=dict(evap_out=1, rad_every=2, tofd=0), land=land)
cr = r4phys.make_carry(M, T_low, LI['sst'].astype(np.float32), float(LB['doy0']), float(LB['utc0']),
                       r4phys.top_first(r4phys.columns(s, gr)['T']), land_init=LI)
many, phys1 = r4phys.make_runner(gr, dt, ns, nphys, M)
phys, cr, _ = phys1(s, cr); s = dict(s, phys=phys)
area = gr['area']; mass = lambda s: float(np.sum((np.asarray(s['mu']) + gr['mub']) * area)); m0 = mass(s)
box = land & (LAT >= 8) & (LAT <= 15) & (LON >= 76) & (LON <= 80.5); sea = ~land
tl0 = float(np.asarray(cr['tl'])[box].mean()); sst0 = np.asarray(cr['sst']).copy(); rec = []
per_h = int(round(3600 / (dt * nphys)))
for h in range(int(hours)):
    s, cr = many((s, cr), per_h); jax.block_until_ready(s['Th'])
    ok = bool(jnp.all(jnp.isfinite(s['Th'])))
    r = dict(h=h + 1, tl_box=float(np.asarray(cr['tl'])[box].mean()), dsst=float(np.abs(np.asarray(cr['sst']) - sst0)[sea].mean()),
             dmass=abs(mass(s) - m0) / m0, finite=ok, wall=round(time.time() - t0))
    rec.append(r); print(json.dumps(r), flush=True)
    if not ok: break
n6 = int(round(6 * 3600 / float(LB['dt'])))
gl6 = L.masked_bilinear(LB['lat'], LB['lon'], LB['tl'][min(n6, len(LB['tl']) - 1)], lg, LAT, LON)
gl6_box = float(np.nanmean(gl6[box]))
last = rec[-1]
ls2 = dict(rec=rec, tl_box_start=tl0, tl_box_6h=last['tl_box'], rise=last['tl_box'] - tl0, global_tl_box_6h=gl6_box,
           diff_global=last['tl_box'] - gl6_box, n_box=int(box.sum()), dsst=last['dsst'], dmass=last['dmass'], finite=last['finite'])
ls2['PASS'] = bool(last['finite'] and len(rec) >= 6 and ls2['rise'] >= 5.0 and abs(ls2['diff_global']) <= 3.0 and ls2['dsst'] <= 0.5 and ls2['dmass'] <= 1e-6)
res['LS2'] = ls2; res['sec'] = round(time.time() - t0); print('LS-2', json.dumps({k: v for k, v in ls2.items() if k != 'rec'}), flush=True)
json.dump(res, open(OUT, 'w'), indent=1)
