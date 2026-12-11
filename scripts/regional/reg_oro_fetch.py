"""Real ground heights for the MEGAM-R 9 km domain (40-100 E, 5 S-35 N, spec section 4) from the public ARCO ERA5 copy
on Google Cloud (0.25 deg, the source the global model already uses): surface geopotential, land-sea mask and sub-grid
orography standard deviation over 6 S-36 N, 39-101 E. Writes /tmp/cyc_out/reg_oro_era5.npz; log data/cyclone/wx/reg_oro_fetch.txt.
Workflow keyword: 'regoro fetch'."""
import os, time, numpy as np, xarray as xr
ARCO = 'gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3'
OUT = '/tmp/cyc_out'; os.makedirs(OUT, exist_ok=True); os.makedirs('data/cyclone/wx', exist_ok=True)
LOG = open('data/cyclone/wx/reg_oro_fetch.txt', 'w')
def log(*a): s = ' '.join(str(x) for x in a); print(s, flush=True); LOG.write(s + '\n'); LOG.flush()
t0 = time.time(); A = xr.open_zarr(ARCO, storage_options={'token': 'anon'}, chunks=None)
lat = A.latitude.values; lon = A.longitude.values
la = (lat >= -6.0) & (lat <= 36.0); lo = (lon >= 39.0) & (lon <= 101.0)
out = dict(lat=lat[la].astype(np.float32), lon=lon[lo].astype(np.float32))
for v, k in [('geopotential_at_surface', 'zs'), ('land_sea_mask', 'lsm'), ('standard_deviation_of_orography', 'sdor')]:
    x = A[v].sel(time='2020-01-01T00').values[np.ix_(la, lo)].astype(np.float32)
    if k == 'zs': x = x / 9.80665
    out[k] = x; log(k, x.shape, 'min/max', float(np.nanmin(x)), float(np.nanmax(x)))
np.savez_compressed(f'{OUT}/reg_oro_era5.npz', **out)
log('reg_oro_era5.npz written', round(time.time() - t0), 's')
