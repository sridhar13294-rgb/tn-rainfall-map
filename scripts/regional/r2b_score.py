"""R2b scoring (registered docs/rootcause.md 9 Dec 11:11 IST): model w vs the linear steady Schar et al. (2002) solution.
usage: python3 r2b_score.py <model.npz> <out.json>"""
import sys, json, numpy as np


def linear_w(xg, zq, h, U=10.0, N=0.01, zf=None, rho=None):
    """w(x, z) of the linear steady non-hydrostatic solution for constant U, N (Boussinesq dispersion), on the periodic
    grid xg (spacing dx), at heights zq [nz_q]; amplitude scaled by sqrt(rho(0)/rho(z)) for compressibility."""
    n = len(xg); dx = xg[1] - xg[0]
    k = 2 * np.pi * np.fft.fftfreq(n, dx); l2 = (N / U) ** 2
    m = np.where(k ** 2 < l2, np.sign(k) * np.sqrt(np.maximum(l2 - k ** 2, 0)), 1j * np.sqrt(np.maximum(k ** 2 - l2, 0)))
    hh = np.fft.fft(h)
    W = np.array([np.real(np.fft.ifft(1j * k * U * hh * np.exp(1j * m * z))) for z in zq]).T   # [n, nz_q]
    if rho is not None:
        W = W * np.sqrt(rho[0] / np.interp(zq, zf, rho))[None, :]
    return W


def score(f):
    z = np.load(f); x, w, zw = z['x'], z['w'], z['z']; hs = z['hs']
    zf, Tf, pf = z['zf'], z['Tf'], z['pf']; rho = pf / (287.0 * Tf)
    # analytic on a 10x wider periodic grid with the same dx (no wrap-around), then cut to the model x
    dx = x[1] - x[0]; nbig = 10 * len(x); xb = (np.arange(nbig) - nbig // 2 + 0.5) * dx
    from r2_cases import schar_h
    zq = np.arange(0.0, 12001.0, 25.0)
    Wb = linear_w(xb, zq, schar_h(xb), zf=zf, rho=rho)
    i0 = np.argmin(np.abs(xb - x[0])); Wa = Wb[i0:i0 + len(x)]
    # model w at its own w-level heights; analytic interpolated to the same points
    wa = np.array([np.interp(zw[i], zq, Wa[i]) for i in range(len(x))])
    sel = (np.abs(x)[:, None] <= 50e3) & (zw >= 500.0) & (zw <= 9000.0)
    e = w[sel] - wa[sel]
    nrmse = float(np.sqrt(np.mean(e ** 2)) / np.sqrt(np.mean(wa[sel] ** 2)))
    corr = float(np.corrcoef(w[sel], wa[sel])[0, 1])
    # small-scale noise above 4 km: model w on constant heights, power at wavelengths < 6 km over |x| <= 50 km
    xs = np.abs(x) <= 50e3; zl = np.arange(4000.0, 9001.0, 300.0)
    wz = np.array([np.interp(zl, zw[i], w[i]) for i in np.where(xs)[0]])          # [nxs, nzl]
    wz = wz - wz.mean(axis=0)
    win = np.hanning(wz.shape[0])[:, None]
    P = np.abs(np.fft.rfft(wz * win, axis=0)) ** 2
    kk = np.fft.rfftfreq(wz.shape[0], dx)                                        # cycles per m
    small = float(P[kk > 1 / 6000.0].sum() / P[1:].sum())
    return dict(nrmse=nrmse, corr=corr, small_frac=small, n=int(sel.sum()),
                w_model=[float(w[sel].min()), float(w[sel].max())], w_lin=[float(wa[sel].min()), float(wa[sel].max())])


if __name__ == '__main__':
    sys.path.insert(0, __file__.rsplit('/', 1)[0])
    r = score(sys.argv[1]); print(json.dumps(r, indent=1))
    if len(sys.argv) > 2:
        json.dump(r, open(sys.argv[2], 'w'), indent=1)
