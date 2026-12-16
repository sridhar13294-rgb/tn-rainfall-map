"""SA-1 input (16 Dec): ~1 km real ground height for the MEGAM-R 9 km domain from NOAA ETOPO 2022 (30 arc-second,
surface elevation incl. bathymetry) through the public NOAA ERDDAP griddap subset service. Box 3-22 N, 73-94 E
(domain 75-92 E, 5-20.1 N plus margin). Writes /tmp/cyc_out/reg_oro_etopo30s.npz (lat, lon, z int16 m; z<0 = sea floor).
Workflow keyword: 'hiro fetch'."""
import os, time, io, urllib.request, numpy as np
OUT = '/tmp/cyc_out'; os.makedirs(OUT, exist_ok=True); os.makedirs('data/cyclone/wx', exist_ok=True)
LOG = open('data/cyclone/wx/hiro_fetch.txt', 'w')
def log(*a): s = ' '.join(str(x) for x in a); print(s, flush=True); LOG.write(s + '\n'); LOG.flush()
Q = 'z%5B(3.0):1:(22.0)%5D%5B(73.0):1:(94.0)%5D'
hosts = ['https://oceanwatch.pfeg.noaa.gov/erddap', 'https://coastwatch.pfeg.noaa.gov/erddap']
t0 = time.time(); data = None
for h in hosts:
    url = f'{h}/griddap/ETOPO_2022_v1_30s.nc?{Q}'
    for attempt in range(3):
        try:
            log('GET', url); data = urllib.request.urlopen(url, timeout=900).read(); log('bytes', len(data)); break
        except Exception as e:
            log('fail', h, attempt, repr(e)[:200]); time.sleep(30)
    if data: break
if data:
    import xarray as xr
    fn = OUT + '/etopo_raw.nc'; open(fn, 'wb').write(data)
    ds = xr.open_dataset(fn); z = ds['z'].values; lat = ds['latitude'].values; lon = ds['longitude'].values
    if lat[0] > lat[-1]: lat = lat[::-1]; z = z[::-1]
    np.savez_compressed(OUT + '/reg_oro_etopo30s.npz', lat=lat.astype(np.float64), lon=lon.astype(np.float64), z=np.round(z).astype(np.int16))
    log('saved', z.shape, 'lat', lat[0], lat[-1], 'lon', lon[0], lon[-1], 'zmax', float(np.nanmax(z)), 'sec', round(time.time() - t0))
else:
    log('NO DATA')
