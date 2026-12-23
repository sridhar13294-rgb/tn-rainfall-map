"""P-5: run the REAL r5_run.py on a small domain (40 x 36 points around 80E 12N) twice, with and without R5_RAIN03.
python test_rain03.py LB_NPZ ORO CFG WORKDIR"""
import json, os, runpy, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE + '/../regional'); os.environ.update(R3D_X64='0', R5_TOFD='1', R5_CONVEV='5', R5_NPHYS='7')
LB, ORO, CFG, W = sys.argv[1:5]
if len(sys.argv) > 5:                                                      # child: one run
    tag = sys.argv[5]; import r5_link as L; d0 = L.domain; L.domain = lambda o: d0(o, lon0=79.0, lat0=10.5, nx=40, ny=36)
    import r4phys; mk = r4phys.make_runner; log = []
    def spy(*a, **k):
        many, ph = mk(*a, **k)
        def m2(c, n): r = many(c, n); log.append(np.asarray(r[1]['rain'], np.float64).copy()); return r
        return m2, ph
    r4phys.make_runner = spy; sys.argv = ['r5_run.py', LB, ORO, CFG, '6.1', f'{W}/{sys.argv[5]}.json', '1']; runpy.run_path(HERE + '/../regional/r5_run.py', run_name='__main__'); np.save(f'{W}/{tag}_all.npy', np.stack(log)); sys.exit()
import subprocess
Z = np.load(LB); f = f'{W}/lb00.npz'; n = 25; np.savez(f, **{k: (Z[k][:n] if Z[k].ndim >= 3 and Z[k].shape[0] > 100 else Z[k]) for k in Z.files if k != 't0'}, t0=str(Z['t0'])[:11] + '00')   # pretend a 00 UTC start: 03 UTC comes at hour 3
for tag, e in (('off', {}), ('on', {'R5_RAIN03': '1'})):
    if not os.path.exists(f'{W}/{tag}_all.npy'): subprocess.run([sys.executable, '-W', 'ignore', __file__, f, ORO, CFG, W, tag], env=dict(os.environ, **e), check=True, stdout=subprocess.DEVNULL)
a, b = np.load(f'{W}/off_rain.npz'), np.load(f'{W}/on_rain.npz'); same = all(np.array_equal(a[k], b[k]) for k in a.files); extra = sorted(set(b.files) - set(a.files)); A = np.load(f'{W}/on_all.npy'); dt = 252.0; k = int(10800 // dt); w = 10800 / dt - k
want = (1 - w) * A[k - 1] + w * A[k] if w > 0 else A[k - 1]; e = float(np.abs(b['rainx_003'] - want).max()); ja, jb = (json.load(open(f'{W}/{t}.json')) for t in ('off', 'on')); strip = lambda j: [{q: v for q, v in r.items() if q != 'wall'} for r in j['rec']]
ok = same and extra == ['rainx_003'] and e <= 1e-5 * max(1.0, float(want.max())) and strip(ja) == strip(jb) and not any(q.startswith('rain_') and q not in a.files for q in b.files)
print('P-5', 'PASS' if ok else 'FAIL', dict(identical=same, extra=extra, max_diff=e, rain_max=float(want.max()), hours=ja['rec'][-1]['h'])); sys.exit(0 if ok else 1)
