"""R4b (registered 13 Dec 09:40 IST): speed and memory of MEGAM-R WITH the MEGAM column physics on the R2c-3 set-up
(730 x 490 x 75 at 9 km, dt 54 s, 4 acoustic steps, single precision, one T4). Limit: <= 120 min per 5-day forecast,
<= 12 GB.  Start: the R2c atmosphere and synthetic terrain plus the Reed-Jablonowski humidity profile as vapour; ground
above 50 m is land (land physics branch included), the rest sea at 302.15 K.
usage: python3 r4b_bench.py <hours> <out.json> [nphys] [rad_every] [nblock]   (physics every nphys dynamics steps)
Timing: the first chunk (compile) excluded; the rest timed with block_until_ready."""
import os, sys, json, time, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r3d, r2_cases as C, r4phys, r4_cases as R4, r2c_bench as B
import jax, jax.numpy as jnp
import subprocess, threading

SMI = {'peak': 0.0}


def smi_watch():
    """R4b attempt 7: whole-GPU memory peak (MiB) from nvidia-smi every 200 ms - counts XLA buffers, library workspaces
    (cuSPARSE) and the CUDA context, i.e. everything."""
    try:
        pr = subprocess.Popen(['nvidia-smi', '--query-gpu=memory.used', '--format=csv,noheader,nounits', '-lms', '200'], stdout=subprocess.PIPE, text=True)
        for line in pr.stdout:
            try:
                SMI['peak'] = max(SMI['peak'], float(line.strip().split()[0]) / 1024.0)
            except Exception:
                pass
    except Exception:
        SMI['peak'] = -1.0


def gpu_mem(tag):
    """device memory in use / peak so far (GB), printed as a diagnostic (R4b attempt 3)."""
    for dv in jax.devices():
        try:
            m = dv.memory_stats(); print('MEM %s %s in_use %.2f peak %.2f GB' % (tag, dv, m.get('bytes_in_use', 0) / 1e9, m.get('peak_bytes_in_use', 0) / 1e9), flush=True)
        except Exception:
            pass


def main(hours, out, nphys=7, rad_every=2, nblock=10, nx=730, ny=490, nz=75, dx=9000.0, dt=36.0, ns=4, ngpu=2):
    threading.Thread(target=smi_watch, daemon=True).start()
    hs = B.terrain(nx, ny, dx); zf, Tf, pf = C.rest_profile()
    gr = r3d.set_damping(r3d.make_grid(nx, ny, nz, dx, dx, hs, zf, pf, 0.0, levels=r3d.tp_eta(75)), 7000.0)
    gr['f'] = np.full((nx, ny), 2 * 7.292e-5 * np.sin(np.radians(15.0)))
    gr['smag'] = 0.25; gr['smag_dt'] = dt; gr['wdamp'] = True; gr['wdamp_dt'] = dt   # adopted step-4 settings (R4a PASS)
    s = r3d.init_state(gr, zf, Tf, pf, u0=10.0)
    M_ = np.asarray(r3d.masses(s['mu'], gr)[0]); phi = np.asarray(s['phi']) + gr['phib']
    zm = 0.5 * (phi[..., 1:] + phi[..., :-1]) / r3d.G                 # height above SEA LEVEL (attempts 1-7 used height above the
    # ground: sea-level humidity, 16 g/kg, on top of the 5.5 km ridge at -15 C -> instant condensation of ~14 g/kg, 330 K/h)
    d0 = r3d.diag(s, gr); T0_ = np.asarray(d0['th'] * (d0['p'] / r3d.P0) ** r3d.KAP); p0_ = np.asarray(d0['p'])
    es = 611.2 * np.exp(17.67 * (T0_ - 273.15) / (T0_ - 29.65)); qs = 0.622 * es / np.maximum(p0_ - 0.378 * es, 1.0)
    q = np.minimum(R4.rj_q(zm), 0.8 * qs); s['Qv'] = jnp.asarray(M_ * q / (1 - q))   # capped at 80 % relative humidity
    s = R4.moist_rebalance(s, gr)                                   # R4b attempt 8: balanced moist start (attempts 1-7 were not)
    s = r3d.refresh_slope(s, gr)
    if not r3d.X64:
        s = jax.tree_util.tree_map(lambda a: a.astype(jnp.float32) if hasattr(a, 'dtype') else a, s)
    dtp = dt * nphys
    cfg = R4.load_cfg(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'cyclone', 'kaggle_cfg', 'cand2_d10_sshr.json'))
    M = r4phys.make_physics(cfg, nx, ny, nz, dtp, 15.0, 80.0, extra=dict(evap_out=1, rad_every=rad_every))
    M.land = jnp.asarray(hs > 50.0); M.nblock = nblock                # physics in strips along y (10 x 35,770 columns)
    mesh = None
    if ngpu > 1 and len(jax.devices()) >= ngpu:                      # R4b attempt 9: domain split along x over the GPUs
        from jax.sharding import Mesh
        mesh = Mesh(np.array(jax.devices()[:ngpu]), ('x',)); M.mesh = mesh
    d = r3d.diag(s, gr); T_low = np.asarray(d['th'][..., 0] * (d['p'][..., 0] / r3d.P0) ** r3d.KAP)
    cr = r4phys.make_carry(M, T_low, np.where(hs > 50.0, 0.0, 302.15).astype(np.float32), 160.0, 0.0, r4phys.top_first(r4phys.columns(s, gr)['T']))
    gpu_mem('state+carry')
    if mesh is not None:
        s = r4phys.shard(s, nx, mesh); cr = r4phys.shard(cr, nx, mesh)
    many, phys1 = r4phys.make_runner(gr, dt, ns, nphys, M)
    phys, cr, dd0 = phys1(s, cr); s = dict(s, phys=phys); jax.block_until_ready(phys['Th']); del dd0; gpu_mem('after start physics')
    if mesh is not None:                                            # attempt 10: the start call returns some arrays (cinit) replicated;
        s = r4phys.shard(s, nx, mesh); cr = r4phys.shard(cr, nx, mesh)   # re-impose the x split so call 2 does not recompile

    k = max(1, int(round(3600.0 / dtp)))                            # physics intervals per output chunk (~1 h)
    nch = int(round(hours * 3600.0 / (k * dtp)))
    rec = []; marks = []; t0 = time.time()
    for n in range(nch):
        s, cr = many((s, cr), k); jax.block_until_ready(s['Th']); now = time.time(); marks.append(now)
        dd = r3d.diag(s, gr)
        r = dict(h=(n + 1) * k * dtp / 3600, umax=float(jnp.max(jnp.abs(dd['u']))), wmax=float(jnp.max(jnp.abs(dd['w']))),
                 rain_mean=float(jnp.mean(cr['rain'])), finite=bool(jnp.all(jnp.isfinite(s['Th']))), wall=round(now - t0, 1))
        rec.append(r); print(json.dumps(r), flush=True)
        if n == 0: gpu_mem('after first chunk'); print('SMI peak so far %.2f GiB' % SMI['peak'], flush=True)
    per_h = (marks[-1] - marks[0]) / (len(marks) - 1) * 3600.0 / (k * dtp)
    dev = jax.devices()[0]
    try:
        peak = max(d_.memory_stats().get('peak_bytes_in_use', 0) for d_ in jax.devices()[:max(1, ngpu)]) / 1e9
    except Exception:
        peak = None
    res = dict(case='R4b', device=str(dev), kind=getattr(dev, 'device_kind', ''), x64=r3d.X64, grid=[nx, ny, nz], dt=dt, ns=ns,
               nphys=nphys, rad_every=rad_every, nblock=nblock, ngpu=(ngpu if mesh is not None else 1), smi_peak_gib=SMI['peak'], allocator=os.environ.get('XLA_PYTHON_CLIENT_ALLOCATOR', 'default'), sec_per_model_hour=per_h, min_per_5day=per_h * 120 / 60, peak_gb=peak, rec=rec)
    json.dump(res, open(out, 'w'), indent=1); print(json.dumps({k_: v for k_, v in res.items() if k_ != 'rec'}), flush=True)


if __name__ == '__main__':
    a = sys.argv
    main(float(a[1]), a[2], *(int(x) for x in a[3:6]), ngpu=int(a[6]) if len(a) > 6 else 2)
