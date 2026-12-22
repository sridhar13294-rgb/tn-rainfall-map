"""Checks O-1 .. O-6, O-8 (registered in docs/agents/ops.md). python test_ops.py NIVAR_RAIN_NPZ NIVAR_FINAL_SC2_JSON"""
import copy, datetime as dt, fcntl, json, os, re, shutil, socket, subprocess, sys, tempfile, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); R = os.path.join(HERE, '..', '..')
import sources as S, run_cycle as RC, products as P, scorecard as K
run = dt.datetime(2027, 2, 1, 12); res = {}; root = tempfile.mkdtemp()
def ck(n, ok, info=''): res[n] = bool(ok); print('PASS' if ok else 'FAIL', n, info, flush=True)
def go(name, fail=None, cfg=None, B=None): B = B or RC.Dry(run, fail); return RC.cycle(run, f'{root}/{name}', B, cfg), B
os.makedirs(root, exist_ok=True); real = (socket.socket.connect, subprocess.Popen.__init__)
def no(*a, **k): raise AssertionError('outside contact')
socket.socket.connect = no; subprocess.Popen.__init__ = no
mk = lambda n: os.makedirs(f'{root}/{n}', exist_ok=True)
for n in 'a b c d e f g h i'.split(): mk(n)
s, B = go('a'); cfg = S.config(); ck('O-1 dry run', s['status'] == 'DONE' and all(cfg['stages'][n]['limit_min'] > 0 for n in RC.ORDER))
p = json.load(open(f'{root}/a/2027020112/product.json')); ck('O-1 product', len(p['days']) == 4 and len(p['days'][0]['rain_mm']) == 38 and p['model'] == '9 km')
s, B = go('b', {'late': ['ECM']}); p = json.load(open(f'{root}/b/2027020112/product.json')); ck('O-2a fallback', s['status'] == 'DEGRADED' and p['start'] == 'GFSM' and p['reduced_start'], s['log'][0])
s, B = go('c', {'late': ['ECM', 'GFSM']}); ck('O-2b no start', s['status'] == 'FAILED' and not os.path.exists(f'{root}/c/2027020112/product.json') and 'gpu_up' not in B.calls)
s, B = go('d', {'regional': 1}); p = json.load(open(f'{root}/d/2027020112/product.json')); ck('O-2c global only', s['status'] == 'DEGRADED' and p['model'] == 'global 80 km only')
s, B = go('e', {'global': 1}); ck('O-2d retry', s['status'] == 'DONE' and B.calls.count('global') == 2)
class Stop(RC.Dry):
    def regional(self, x): raise KeyboardInterrupt
Bk = Stop(run)
try: RC.cycle(run, f'{root}/f', Bk); ck('O-2e stop', False)
except KeyboardInterrupt: pass
s, B = go('f'); ck('O-2e resume', s['status'] == 'DONE' and 'download' not in B.calls and 'global' not in B.calls and B.calls.count('gpu_up') == 1, B.calls)
c2 = copy.deepcopy(cfg); c2['stages']['regional']['limit_min'] = 0.01; s, Bh = go('g', {'hang': ['regional']}, c2)
ck('O-2f GPU deleted', all('gpu_down' in b.calls[b.calls.index('gpu_up'):] for b in (Bk, Bh, B)) and 'time limit' in ' '.join(s['log']) and s['x']['gpu_id'] is None)
l = open(f'{root}/h/cycle.lock', 'w'); fcntl.flock(l, fcntl.LOCK_EX)
try: go('h'); ck('O-2g lock', False)
except SystemExit as e: ck('O-2g lock', 'another' in str(e))
bad = 0
for m in range(0, 900):
    now = run + dt.timedelta(minutes=m); n, u = S.choose(cfg, run, now, lambda q: True); bad += any(now < S.ready_at(cfg, q, run) for q in n)
def refused(c, n):
    try: S.check(c, n); return False
    except S.Refused: return True
ck('O-3 no look-ahead', bad == 0 and refused(cfg, 'ERA5') and refused(cfg, 'IBTRACS'))
c3 = dict(cfg, commercial=False); ck('O-4 licence', refused(cfg, 'UKMO') and refused(cfg, 'ICON') and not refused(c3, 'UKMO') and not refused(cfg, 'ECM'))
socket.socket.connect, subprocess.Popen.__init__ = real
Z = np.load(sys.argv[1]); q = json.load(open(sys.argv[2]))['storms']['Nivar']; I = np.load(R + '/data/cases/nivar_2020/imd_rain.npz'); D = dt.date.fromisoformat(q['rain_day'])
v = P.district_day(Z, dt.datetime(2020, 11, 22, 6), D, 'nearest'); o = P.districts(I['lon'].astype(float), I['lat'].astype(float), I['rain'][[str(x) for x in I['days']].index(str(D))].T.astype(float)); ok = np.isfinite(v) & np.isfinite(o)
hit = K.rates(K.table(v, o, 64.5))['pod']; cor = np.corrcoef(v[ok], o[ok])[0, 1]; ck('O-5 products', hit == q['hit_reg'] and abs(cor - q['rain_corr_reg']) < 1e-6, (hit, q['hit_reg'], cor, q['rain_corr_reg']))
v2 = P.district_day(Z, dt.datetime(2020, 11, 22, 6), D); print('INFO nearest vs interpolated 03 UTC: district mean', np.nanmean(v).round(1), np.nanmean(v2).round(1), 'corr', cor.round(3), np.corrcoef(v2[ok], o[ok])[0, 1].round(3))
r = K.rates(np.array([10., 5, 5, 80])); h = 15 * 15 / 100; ck('O-6 rates', abs(r['pod'] - 2 / 3) < 1e-12 and abs(r['far'] - 1 / 3) < 1e-12 and abs(r['ets'] - (10 - h) / (20 - h)) < 1e-12)
g = np.random.default_rng(0); O = g.gamma(0.4, 40, (92, 38)); A = np.maximum(O + g.normal(0, 10, O.shape), 0); W = np.maximum(O + g.normal(0, 30, O.shape), 0)
same = [K.compare(A, A, O, m) for m in ('mae', 'pod', 'far', 'ets')]; bet = [K.compare(A, W, O, m) for m in ('mae', 'ets')]; wor = K.compare(W, A, O, 'mae')
ck('O-6 margins', all(abs(x['margin']) < 1e-12 and not x['better'] for x in same) and all(x['better'] for x in bet) and not wor['better'])
ck('O-6 reliability', not K.reliability([dict(status='DONE', run='2027-02-01T12', finished='2027-02-01T22:00Z')] * 27 + [dict(status='DEGRADED', run='', finished='')] * 3, 12)['pass_'])
src = open(R + '/scripts/regional/r5_run.py').read(); IB = {x['name'].upper(): x for x in json.load(open(R + '/data/cyclone/ibtracs_bob.json'))}; old = [x for x in IB['NIVAR']['pts'] if x[0] == '2020-11-22T06'][0]
b = src[src.index("if os.environ.get('R5_VI') in"):src.index('C0 = L.lbc_columns(LB, 0)')]; out = []
for e in ({}, {'R5_STORM': f'{old[1]},{old[2]},{old[3]}'}):
    os.environ.pop('R5_STORM', None); os.environ.update(e, R5_VI='1'); ns = dict(os=os, json=json, HERE=R + '/scripts/regional', LB=dict(storm='Nivar', t0='2020-11-22T06'), res={}); exec(b, ns); out.append(ns['VX'])
ck('O-8 option', out[0] == out[1] and out[0]['lat0'] == old[1] and abs(out[0]['vmax_ms'] - old[3] * .5144) < 1e-12, out[0]); shutil.rmtree(root); print(sum(res.values()), 'of', len(res), 'passed'); sys.exit(0 if all(res.values()) else 1)
