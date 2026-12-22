"""Operational global run (as regional/r5_ls.py 'global', without ERA5 library, storm list or best track).
python global_run.py LIVE_DIR RUN(YYYYMMDDHH) CFG HOURS OUT_LB [VITALS_JSON] [SST_NPZ]     env OPS_GRID overrides the grid (tests)
Start = consensus of the centre files in LIVE_DIR that the licence gate allows (all share the live_GFSM layout); storm = the advisory position (vitals.pick) or none;
SST_NPZ = sst, lat, lon at 0.25 deg or finer, gaps filled (model option sst_hr)."""
import sys, os, json, time, datetime as dt, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); S = os.path.join(HERE, '..'); sys.path[:0] = [HERE, S + '/regional', S + '/cyclone/mm', S + '/cyclone']
os.environ['R3D_X64'] = '0'   # single precision, as every r5_ls run (r3d defaults to double and breaks the radiation scan)
import sources, consensus as CS, vitals as VT, landinit, mm2, r5_link as L
LIVE, RUN, CFG, HOURS, OUT = sys.argv[1:6]; VIT = sys.argv[6] if len(sys.argv) > 6 and sys.argv[6] != '-' else None; SST = sys.argv[7] if len(sys.argv) > 7 else None
g = dt.datetime.strptime(RUN, '%Y%m%d%H'); t = time.time(); C = json.load(open(CFG)); var = C['variants'][0]; oc = sources.config(); cen = {}
for n, c in CS.load_centres(LIVE, RUN).items():
    try: sources.check(oc, n); cen[n] = c
    except sources.Refused as e: print('not used -', e, flush=True)
if 'GFSM' not in cen: raise SystemExit('GFSM is needed: it carries terrain, land mask and land state')
CN = CS.consensus(cen); f3, ps = CS.member_start(CN, 0); Z = np.load(f'{LIVE}/live_GFSM_{RUN}.npz'); V2 = [str(v) for v in Z['v2']]; F2 = Z['f2'][0]
REC = {'NCEP tcvitals': 'TCV', 'JTWC b-deck': 'BDECK'}; rec = []
for r in json.load(open(VIT)) if VIT else []:
    try: sources.check(oc, REC.get(r['source'], r['source'])); rec.append(r)
    except sources.Refused as e: print('storm record not used -', e, flush=True)
st = VT.pick(rec, g)
if st:
    from scipy.interpolate import RegularGridInterpolator as RGI                        # a remnant over land is not inserted
    if float(RGI((Z['lats'], Z['lons']), F2[V2.index('land_sea_mask')])([[st['lat'], st['lon']]])[0]) > 0.5: print('storm over land: not inserted'); st = None
grid = os.environ.get('OPS_GRID') or var.get('grid', C.get('grid', 'T170')); M = mm2.Model(grid, var.get('layers', 32), min(C.get('dt_min', 20.0), 60.0), var.get('set'))
if SST: M.S['sst_hr'] = SST
state, carry = M.init(f3, Z['levs'], Z['lats'], Z['lons'], ps, F2[V2.index('geopotential_at_surface')] / 9.80616, F2[V2.index('sea_surface_temperature')], F2[V2.index('land_sea_mask')],
                      storm=st, when=g, **landinit.land_kwargs(F2, V2))
M.build(g); state = M.dfi(state); LB = L.global_lbc(M, state, carry, float(HOURS))
if not all(np.isfinite(v).all() for k, v in LB.items() if k in ('T', 'q', 'u', 'v', 'ps')): raise SystemExit('global run not finite')
np.savez(OUT, **LB, storm=json.dumps(st) if st else '', t0=g.strftime('%Y-%m-%dT%H'), doy0=float(M.doy0), utc0=float(M.utc0), bucket=float(M.S['bucket']))
print(json.dumps(dict(centres=CN['used'], storm=st, grid=grid, sec=round(time.time() - t))), flush=True)
