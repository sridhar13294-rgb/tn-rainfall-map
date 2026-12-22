"""Which start data may a live cycle use? Release times, licence gate, fallback order. No network here."""
import datetime as dt, json, os
HERE = os.path.dirname(os.path.abspath(__file__))


def config(path=None):
    c = json.load(open(path or os.path.join(HERE, 'config.json')))
    if os.environ.get('OPS_COMMERCIAL') == '0': c['commercial'] = False          # development tests only
    return c


class Refused(Exception): pass


def check(cfg, name):
    s = cfg['sources'].get(name)
    if s is None: raise Refused(f'{name}: no licence record')
    if s['use'] == 'test-only': raise Refused(f'{name}: not available in real time (test data only)')
    if cfg['commercial'] and not s['commercial']: raise Refused(f"{name}: licence '{s['licence']}' not cleared for a sold product")
    return s


def ready_at(cfg, name, run): return run + dt.timedelta(minutes=check(cfg, name)['delay_min'])


def choose(cfg, run, now, present):
    """present(name) -> bool: is the file there? Returns (names, wait_until): the best set that is ready, or ([], time to
    look again), or ([], None) when nothing can come any more. A better set is waited for only up to start_max_wait_min
    after its own release time; before that time the function never returns the lower set."""
    for want in cfg['start_order']:
        due = max(ready_at(cfg, n, run) for n in want)
        if now >= due and all(present(n) for n in want): return list(want), None
        if now < due + dt.timedelta(minutes=cfg['start_max_wait_min']): return [], max(due, now + dt.timedelta(minutes=5))
    return [], None


def credits(cfg, names): return sorted({cfg['sources'][n].get('credit', n) for n in names})
