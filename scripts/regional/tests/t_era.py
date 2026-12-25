import sys, os, numpy as np, datetime as D
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); import r5_era as R
S = '/tmp/claude-0/s5/'
for nm in ('nivar_2020', 'michaung_2023', 'mandous_2022', 'gaja_2018', 'fengal_2024'):
    s = nm.split('_')[0]; fi = f'{S}cghlb/lb_{s}.npz'; fo = f'{S}erb_{s}.npz'; R.main(fi, S + nm + '.npz', fo); Z = np.load(fo, allow_pickle=True); E = np.load(S + nm + '.npz', allow_pickle=True); et = list(E['times']); O = np.load(fi, allow_pickle=True)
    dec = lambda k, n: E[k][n] * float(E[k + '__scale']) + float(E[k + '__off']); LO, LA = np.meshgrid(Z['lon'].astype(float), Z['lat'].astype(float), indexing='ij'); t0 = D.datetime.strptime(str(Z['t0']), '%Y-%m-%dT%H'); r = {}
    V = {k: (Z[k], O[k]) for k in ('u', 'v', 'T', 'q', 'ps')}
    for h in (0, 24, 48, 96):
        n = round(h * 3600 / float(Z['dt'])); e = et.index((t0 + D.timedelta(hours=h)).strftime('%Y%m%d%H'))
        for w in (0, 1):
            ps = V['ps'][w][n].astype(float); lp = np.log(np.maximum(.5 * ((Z['Ak'][1:] + Z['Ak'][:-1])[:, None, None] + (Z['Bk'][1:] + Z['Bk'][:-1])[:, None, None] * ps[None]), 1)); g = ps > 97000
            for v in 'uvTq':
                m = R.levels(V[v][w][n].astype(float), lp); x = np.stack([R.bil(E['lat'].astype(float), E['lon'].astype(float), dec(f'{v.lower()}{int(p/100)}', e) * (1e-3 if v == 'q' else 1), LA, LO) for p in R.P]); r.setdefault((v, w), []).append(((m - x)[:, g] ** 2).mean() * (1e6 if v == 'q' else 1))
            ms = R.bil(E['lat'].astype(float), E['lon'].astype(float), dec('msl', e), LA, LO); ms = ms * 100 if ms.mean() < 2000 else ms; r.setdefault(('slp', w), []).append(((R.slp(ps, V['T'][w][n].astype(float), Z['zs'].astype(float)) - ms)[g] ** 2).mean() / 1e4)
    print(s, 'rms against ERA5, corrected (uncorrected):', ' '.join('%s %.2f (%.2f)' % (v, np.sqrt(np.mean(r[v, 0])), np.sqrt(np.mean(r[v, 1]))) for v in ('u', 'v', 'T', 'q', 'slp')), '| max change on any model level:', ' '.join('%s %.3g' % (v, np.abs(V[v][0].astype(float) - V[v][1]).max()) for v in ('u', 'v', 'T', 'q')), '| finite', all(np.isfinite(V[k][0]).all() for k in V), 'q min %.1e' % V['q'][0].min())
R.main(fi, S + nm + '.npz', S + 'erb0.npz', 0.0); Z = np.load(S + 'erb0.npz', allow_pickle=True); print('c zero difference: largest change', {k: float(np.abs(Z[k] - O[k]).max()) for k in ('u', 'v', 'T', 'q', 'ps')})
