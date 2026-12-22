"""SA-1 input (16 Dec): ~1 km real ground height for the MEGAM-R 9 km domain from NOAA ETOPO 2022 (30 arc-second,
surface elevation incl. bathymetry) through the public NOAA ERDDAP griddap subset service. Box 3-22 N, 73-94 E
(domain 75-92 E, 5-20.1 N plus margin). Writes /tmp/cyc_out/reg_oro_etopo30s.npz (lat, lon, z int16 m; z<0 = sea floor).
Workflow keyword: 'hiro fetch'."""
import os, time, io, urllib.request, numpy as np
OUT = '/tmp/cyc_out'; os.makedirs(OUT, exist_ok=True); os.makedirs('data/cyclone/wx', exist_ok=True)
LOG = open('data/cyclone/wx/hiro_fetch.txt', 'w')
def log(*a): s = ' '.join(str(x) for x in a); print(s, flush=True); LOG.write(s + '\n'); LOG.flush()
W = float(os.environ.get('HIRO_W', 73.0)); NAME = os.environ.get('HIRO_NAME', 'reg_oro_etopo30s')   # 22 Dec: HIRO_W=71 for the 72.5E extension (whole 5-point blocks: old blocks unchanged)
Q = f'z%5B(3.0):1:(22.0)%5D%5B({W}):1:(94.0)%5D'
Q60 = Q
urls = ['https://oceanwatch.pfeg.noaa.gov/noaa_wide/erddap/griddap/ETOPO_2022_v1_30s.nc?' + Q,
        'https://coastwatch.pfeg.noaa.gov/erddap/griddap/ETOPO_2022_v1_30s.nc?' + Q,
        'https://www.ngdc.noaa.gov/thredds/ncss/global/ETOPO2022/30s/30s_surface_elev_netcdf/ETOPO_2022_v1_30s_N90W180_surface.nc?var=z&north=22&south=3&west=' + str(W) + '&east=94&accept=netcdf4',
        'https://oceanwatch.pifsc.noaa.gov/erddap/griddap/ETOPO_2022_v1_60s.nc?' + Q60]
t0 = time.time(); data = None
for url in urls:
    for attempt in range(2):
        try:
            log('GET', url); req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (MEGAM research; github actions)'})
            data = urllib.request.urlopen(req, timeout=900).read(); log('bytes', len(data)); break
        except Exception as e:
            log('fail', attempt, repr(e)[:200]); time.sleep(20)
    if data: break
if data:
    import xarray as xr
    fn = OUT + '/etopo_raw.nc'; open(fn, 'wb').write(data)
    ds = xr.open_dataset(fn); log('vars', list(ds.variables)); z = ds['z'].values; lat = ds['latitude' if 'latitude' in ds else 'lat'].values; lon = ds['longitude' if 'longitude' in ds else 'lon'].values; log('res', float(abs(lat[1]-lat[0])))
    if lat[0] > lat[-1]: lat = lat[::-1]; z = z[::-1]
    np.savez_compressed(OUT + f'/{NAME}.npz', lat=lat.astype(np.float64), lon=lon.astype(np.float64), z=np.round(z).astype(np.int16))
    log('saved', z.shape, 'lat', lat[0], lat[-1], 'lon', lon[0], lon[-1], 'zmax', float(np.nanmax(z)), 'sec', round(time.time() - t0))
else:
    log('NO DATA')
