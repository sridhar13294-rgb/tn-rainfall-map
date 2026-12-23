"""One daily MEGAM cycle: download -> GPU up -> global -> 9 km -> products -> verify, GPU always deleted.
  python run_cycle.py 2027020112 --dir /tmp/run --backend dry      fake data, no network, no GPU, no process started
The live backend is deliberately NOT here: it needs Sridhar's 'E2E ready' (class Backend lists what it must provide).
State is kept in <dir>/<run>/state.json after every stage, so a stopped cycle resumes. One cycle at a time (lock file)."""
import argparse, concurrent.futures as cf, datetime as dt, fcntl, json, os, sys, time, traceback
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sources, products
ORDER = ['download', 'gpu_up', 'global', 'regional', 'products', 'verify']


class Backend:
    """what a backend provides. Every call gets the run context x (dict: run, dir, hours, sources, storm, gpu_id)."""
    def now(self): raise NotImplementedError
    def wait(self, until): raise NotImplementedError
    def present(self, name, run): raise NotImplementedError
    def download(self, x): raise NotImplementedError          # start files + SST; returns dict(storm=.. or None, sst=source)
    def gpu_up(self, x): raise NotImplementedError            # returns dict(gpu_id=..)
    def gpu_down(self, x): raise NotImplementedError          # must be safe to call twice and with no machine
    def global_(self, x): raise NotImplementedError           # writes dir/lb.npz
    def regional(self, x): raise NotImplementedError          # writes dir/reg_rain.npz (r5_run's map file)
    def verify(self, x): raise NotImplementedError


class Dry(Backend):
    """fake clock and fake fields; fail = {'regional': n, 'late': ['ECM'], ..} injects n failures of a stage."""
    def __init__(self, run, fail=None): self.t = run; self.fail = dict(fail or {}); self.calls = []
    def _c(self, n):
        self.calls.append(n)
        if self.fail.get(n, 0) > 0: self.fail[n] -= 1; raise RuntimeError(f'injected failure: {n}')
        if n in self.fail.get('hang', []): time.sleep(3)
    def now(self): return self.t
    def wait(self, until): self.t = max(self.t, until)
    def present(self, name, run): return name not in self.fail.get('late', [])
    def download(self, x): self._c('download'); return dict(storm=self.fail.get('storm'), sst='fake')
    def gpu_up(self, x): self._c('gpu_up'); return dict(gpu_id='dry-0')
    def gpu_down(self, x): self.calls.append('gpu_down')
    def _maps(self, x, fn, k):
        lon, lat = np.meshgrid(np.arange(75.0, 92.0, 0.25), np.arange(5.0, 20.0, 0.25), indexing='ij'); d = {}
        for h in range(6, x['hours'] + 1, 6):
            d[f'rain_{h:03d}'] = (k * h * np.exp(-((lon - 80) ** 2 + (lat - 12) ** 2) / 4)).astype(np.float32); d[f'mslp_{h:03d}'] = np.full(lon.shape, 1008, np.float32)
        np.savez(fn, lat=lat, lon=lon, **d)
    def global_(self, x): self._c('global'); self._maps(x, x['dir'] + '/glob_rain.npz', 0.2)
    def regional(self, x): self._c('regional'); self._maps(x, x['dir'] + '/reg_rain.npz', 0.4)
    def verify(self, x): self._c('verify')


def limited(f, x, minutes):
    """run f with a time limit. The live backend must ALSO kill its remote process: a thread cannot be killed."""
    ex = cf.ThreadPoolExecutor(1); fu = ex.submit(f, x)
    try: return fu.result(timeout=minutes * 60)
    except cf.TimeoutError: raise RuntimeError(f'time limit {minutes} min')
    finally: ex.shutdown(wait=False)


def cycle(run, root, B, cfg=None):
    cfg = cfg or sources.config(); d = os.path.join(root, f'{run:%Y%m%d%H}'); os.makedirs(d, exist_ok=True); sf = d + '/state.json'
    lock = open(os.path.join(root, 'cycle.lock'), 'w')
    try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: raise SystemExit('another cycle is running')
    S = json.load(open(sf)) if os.path.exists(sf) else dict(run=f'{run:%Y-%m-%dT%H}', status='RUNNING', done={}, log=[], x={})
    def save(): json.dump(S, open(sf + '.tmp', 'w'), indent=1, default=str); os.replace(sf + '.tmp', sf)
    def log(m): S['log'].append(f'{B.now():%Y-%m-%d %H:%M}Z {m}'); save()
    if S['status'] in ('DONE', 'DEGRADED'): lock.close(); return S
    S['status'] = 'RUNNING'; x = S['x']; x.update(dir=d, hours=cfg['hours'], run=S['run'])
    S['done'].pop('gpu_up', None)                                          # a resumed cycle never has a machine (always deleted)
    def stage(n, f):
        if n in S['done']: return True
        lim = cfg['stages'][n]
        for k in range(lim['retries'] + 1):
            t = time.time()
            try: r = limited(f, x, lim['limit_min']); x.update(r or {}); S['done'][n] = round(time.time() - t, 1); log(f'{n} ok'); return True
            except Exception as e: log(f'{n} try {k + 1} FAILED: {e!r}'[:300])
        return False
    try:
        if not x.get('sources'):
            while True:
                names, until = sources.choose(cfg, run, B.now(), lambda n: B.present(n, run))
                if names or until is None: break
                B.wait(until)
            if not names: S['status'] = 'FAILED'; S['why'] = 'no start data'; log('no start data'); return S
            x['sources'] = names; x['credits'] = sources.credits(cfg, names); log('start from ' + '+'.join(names))
        if not stage('download', B.download): S['status'] = 'FAILED'; S['why'] = 'download'; return S
        need = [n for n in ('global', 'regional') if n not in S['done']]
        if need and not stage('gpu_up', B.gpu_up): S['status'] = 'FAILED'; S['why'] = 'no GPU'; return S
        if not stage('global', B.global_): S['status'] = 'FAILED'; S['why'] = 'global run'; return S
        reg = stage('regional', B.regional)
        B.gpu_down(x); x['gpu_id'] = None; save()                           # stop paying before the CPU stages
        x['model'] = '9 km' if reg else 'global 80 km only'; x['reduced_start'] = x['sources'] != cfg['start_order'][0]
        if not stage('products', lambda y: products.write(y, d + ('/reg_rain.npz' if reg else '/glob_rain.npz'))): S['status'] = 'FAILED'; S['why'] = 'products'; return S
        stage('verify', B.verify)                                          # verification never blocks a product
        S['status'] = 'DONE' if reg and not x['reduced_start'] else 'DEGRADED'; return S
    except BaseException as e: S['status'] = 'FAILED'; S['why'] = repr(e)[:200]; log(traceback.format_exc()[-400:]); raise
    finally:
        try: B.gpu_down(x); x['gpu_id'] = None
        finally: S['finished'] = f'{B.now():%Y-%m-%dT%H:%M}Z'; save(); lock.close()


if __name__ == '__main__':
    P = argparse.ArgumentParser(); P.add_argument('run'); P.add_argument('--dir', default='/tmp/megam_ops'); P.add_argument('--backend', choices=['dry'], default='dry'); P.add_argument('--fail', default='{}')
    a = P.parse_args(); r = dt.datetime.strptime(a.run, '%Y%m%d%H'); s = cycle(r, a.dir, Dry(r, json.loads(a.fail)))
    print(json.dumps({k: s[k] for k in ('run', 'status', 'done', 'log', 'finished')}, indent=1)); sys.exit(0 if s['status'] in ('DONE', 'DEGRADED') else 1)
