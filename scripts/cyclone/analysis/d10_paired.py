"""Day-10 gate scorer (rewritten 7 Dec after a container restart lost the scratchpad copy). Usage: python d10_paired.py 'tn-d10-vctop-p{p}' 1 [0 2 3]
Paired by start date with the reference tn-lcm-wx{p}/wx_{p}.json (lc_mix). Prints, pooled over the given parts: day-10 RMSE of z500 globe, mslp globe,
t850 tropics (candidate mean, reference mean, paired mean +- SE, PASS if paired <= 2 SE; for mslp also the fix-candidate rule <= +19.8), failed starts, and day 5."""
import json, sys, numpy as np
pat = sys.argv[1]; parts = [int(x) for x in sys.argv[2:]]
A, C, fail = [], [], 0
for p in parts:
    rr = json.load(open(f'data/cyclone/kaggle/{pat.format(p=p)}/wx_{p}.json')); fail += sum('days' not in r for r in rr)
    R = {r['start']: r for r in rr if 'days' in r}; L = {r['start']: r for r in json.load(open(f'data/cyclone/kaggle/tn-lcm-wx{p}/wx_{p}.json')) if 'days' in r}
    for k in sorted(set(R) & set(L)): A.append(R[k]); C.append(L[k])
print(pat, 'parts', parts, 'paired starts', len(A), 'failed', fail)
g = lambda r, d, v, b: r['days'][str(d)][v][b]['rmse']
for d in (10, 5):
    for v, b in (('z500', 'globe'), ('mslp', 'globe'), ('t850', 'tropics')):
        a = np.array([g(r, d, v, b) for r in A]); c = np.array([g(r, d, v, b) for r in C]); x = a - c; se = x.std(ddof=1) / np.sqrt(len(x))
        tag = ('PASS' if x.mean() <= 2 * se else 'FAIL') if d == 10 else ''
        if d == 10 and v == 'mslp': tag += ' | fix-candidate rule (<= +19.8): ' + ('PASS' if x.mean() <= 19.8 else 'FAIL')
        print(f'  d{d} {v} {b}: cand {a.mean():.2f} ref {c.mean():.2f} paired {x.mean():+.2f} +- {se:.2f} {tag}')
