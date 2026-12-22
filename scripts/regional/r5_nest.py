"""9 km -> 3 km link (package km3, 22 Dec 2026): the 9 km run writes its own columns over the 3 km area; the 3 km run
(the SAME r5_run.py / r5_link.to_regional) starts from and is driven by them.

Writer (R5_NEST_OUT=<dir> in the 9 km run): every R5_NEST_DT s (default 1800) from hour R5_NEST_T0 (whole hours, default 0)
until R5_NEST_T1 (default: end) it saves, over R5_NEST_BOX (lon0,lon1,lat0,lat1; default = 3 km preset 'tn3' + 0.25 deg):
T (from the layer heights), q at mass points, u and v AT THEIR OWN FACES (no averaging), full dry column mass mu. The save times do not fall on the
9 km physics intervals (252 s), so each save is the linear interpolation in time between the two interval ends around it.
Reader: load_lb(dir) -> dict with the keys r5_run uses from the global file, columns(LB, n) -> to_regional() input with the
9 km model's true interface pressures (key 'pb3': the core's discrete moist hydrostatic relation, not A + B ps) and staggered wind positions."""
import os, json, datetime as dt, numpy as np
import r3d
TN3_BOX = (74.4 - 0.25, 82.3 + 0.25, 6.2 - 0.25, 15.45 + 0.25)


def core_pb(mu, qv, g):
    """the core's own discrete full pressure at interfaces [nz+1, ...], k = 0 ground (as r5_link.to_regional / moist_rebalance).
    r4phys.columns sums the vapour weight differently (up to 7 Pa) - using it here made the round trip inexact (T2, first version)."""
    ex = (slice(None),) + (None,) * mu.ndim; nz = qv.shape[0]; a = {k: np.asarray(g[k], np.float64)[ex] for k in ('Bw', 'eta_w', 'c1w', 'c2w', 'dn', 'dnw')}
    pt = float(g['pt']); pd = a['Bw'] * mu[None] + (a['eta_w'] - a['Bw']) * (r3d.P0 - pt) + pt
    qw = np.concatenate([(a['dn'][1:] * qv[:-1] + a['dn'][:-1] * qv[1:]) / (a['dn'][:-1] + a['dn'][1:]), qv[-1:]], 0)
    Mw = a['c1w'][1:] * mu[None] + a['c2w'][1:]; D = np.zeros((nz + 1,) + mu.shape)
    for k in range(nz, 0, -1): D[k - 1] = D[k] + a['dnw'][k] * qw[k - 1] * Mw[k - 1]
    return pd + D


class Writer:
    def __init__(self, out, gr, mp, LB, hours):
        e = os.environ.get
        self.out = out; os.makedirs(out, exist_ok=True); self.gr = gr
        self.dt = float(e('R5_NEST_DT', 1800.0)); self.h0 = int(e('R5_NEST_T0', 0)); h1 = float(e('R5_NEST_T1', hours))
        box = tuple(float(x) for x in e('R5_NEST_BOX', ','.join(map(str, TN3_BOX))).split(','))
        lon, lat = np.asarray(mp['lon']), np.asarray(mp['lat'])
        ix = np.where((lon >= box[0]) & (lon <= box[1]))[0]; iy = np.where((lat >= box[2]) & (lat <= box[3]))[0]
        assert lon[5] < box[0] and lon[-6] > box[1] and lat[5] < box[2] and lat[-6] > box[3], 'nest box reaches the 9 km boundary zone'
        self.sl = (slice(ix[0], ix[-1] + 1), slice(iy[0], iy[-1] + 1)); self.n = 0; self.t = [self.h0 * 3600.0 + k * self.dt for k in range(int(round((h1 - self.h0) * 3600 / self.dt)) + 1)]
        t0 = dt.datetime.strptime(str(LB['t0']), '%Y-%m-%dT%H') + dt.timedelta(hours=self.h0); u = float(LB['utc0']) + self.h0
        dl = lon[1] - lon[0]
        self.meta = dict(lon=lon[self.sl[0]], lat=lat[self.sl[1]], lon_u=lon[self.sl[0]] + 0.5 * dl, lat_v=np.asarray(mp['latv'])[self.sl[1]],
                         zs=np.asarray(gr['hs'])[self.sl], land=np.asarray(gr['land'])[self.sl], **{k: gr[k] for k in ('Bw', 'eta_w', 'c1w', 'c2w', 'dn', 'dnw', 'pt')}, dx=gr['dx'],
                         storm=str(LB['storm']), t0=t0.strftime('%Y-%m-%dT%H'), dt=self.dt, bucket=float(LB['bucket']),
                         doy0=float(LB['doy0']) + np.floor(u / 24.0), utc0=u % 24.0)

    def want(self, t, te):
        """does a save time fall in (t, te] (or at the very start)?"""
        return self.n < len(self.t) and (self.t[self.n] <= te + 1e-6)

    def cols(self, s):
        d = r3d.diag(s, self.gr); sl = self.sl; up = lambda a: np.moveaxis(np.asarray(a, np.float64)[sl], -1, 0)          # k = 0 ground
        mu = (np.asarray(s['mu'], np.float64) + self.gr['mub'])[sl]; qv = np.maximum(up(d['qv']), 0.0); q = qv / (1 + qv)
        pe = core_pb(mu, qv, self.gr); dphi = np.diff(up(s['phi']) + up(self.gr['phib']), axis=0)
        T = dphi / (r3d.RD * (1 + 0.608 * q) * np.log(pe[:-1] / pe[1:]))                                # the temperature that gives back the 9 km layer heights
        f = lambda a: a[::-1].astype(np.float32)                                                    # top first
        return dict(T=f(T), q=f(q), u=f(up(d['u'])), v=f(up(d['v'])), mu=mu)

    def put(self, t, te, a, b, cr):
        """a, b = cols() at t and te; writes every save time inside [t, te]"""
        while self.n < len(self.t) and self.t[self.n] <= te + 1e-6:
            w = (self.t[self.n] - t) / (te - t) if te > t else 0.0
            np.savez(f'{self.out}/c{self.n:04d}.npz', **{k: ((1 - w) * a[k] + w * b[k]).astype(a[k].dtype) for k in a})
            if self.n == 0:                                                       # surface state at the nest start (carry fields [.., X, Y])
                g = lambda k: np.asarray(cr[k], np.float32)[(Ellipsis,) + self.sl]
                self.meta.update(tl0=g('tl'), sst0=g('sst'), w0=g('w'), **({'ts0': g('ts')} if 'ts' in cr else {}))
            self.n += 1; np.savez(f'{self.out}/meta.npz', n=self.n, **self.meta)


def load_lb(path):
    if not os.path.isdir(path): return dict(np.load(path))
    M = dict(np.load(path + '/meta.npz')); M['nest_dir'] = path
    M['ps'] = np.zeros(int(M['n'])); M['tl'] = M['tl0'][None]; M['sst'] = M['sst0'][None]                 # ps: only its length is used
    return M


def columns(LB, n):
    d = np.load(f"{LB['nest_dir']}/c{n:04d}.npz"); C = {k: np.asarray(d[k], np.float64) for k in ('T', 'q', 'u', 'v')}
    C['pb3'] = core_pb(np.asarray(d['mu'], float), (C['q'] / (1 - C['q']))[::-1], LB)[::-1]                 # full pressure at interfaces, top first
    C['ps'] = C['pb3'][-1]
    C.update(zs=np.asarray(LB['zs'], float), lon=LB['lon'], lat=LB['lat'], lon_u=LB['lon_u'], lat_v=LB['lat_v'])
    return C
