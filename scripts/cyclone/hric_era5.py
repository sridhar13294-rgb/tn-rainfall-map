"""HR-IC (21 Dec): ERA5 at its native 0.25 deg and all 37 pressure levels over the 9 km development area (+ margin),
for the 9 km model's START state - the current start comes from the 1.5 deg, 13-level library (libm_cycL*), i.e. the
9 km model starts from a ~165 km analysis. Region 65-100E, 0-28N (covers 72.5-92E x 5-20.1N + margin).
Variables: T, q, u, v, z on 37 levels; surface pressure, SST, land-sea mask, surface geopotential, soil water 1-4,
soil temperature 1-4, skin temperature. Output /tmp/cyc_out/hric_fields.npz (+ log in data/cyclone/hric_log.txt).
Times: HRIC_TIMES comma list (default: the 5 test-storm 9 km starts)."""
import os, datetime as dt, numpy as np, xarray as xr
ARCO = 'gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3'
V3 = ['temperature', 'specific_humidity', 'u_component_of_wind', 'v_component_of_wind', 'geopotential']
V2 = ['surface_pressure', 'sea_surface_temperature', 'land_sea_mask', 'geopotential_at_surface',
      'volumetric_soil_water_layer_1', 'volumetric_soil_water_layer_2', 'volumetric_soil_water_layer_3', 'volumetric_soil_water_layer_4',
      'soil_temperature_level_1', 'soil_temperature_level_2', 'soil_temperature_level_3', 'soil_temperature_level_4', 'skin_temperature', 'mean_sea_level_pressure', 'forecast_surface_roughness']
TIMES = os.environ.get('HRIC_TIMES', '2020-11-22T06,2023-12-01T00,2022-12-06T00,2024-11-26T00,2018-11-10T12').split(',')
LA0, LA1, LO0, LO1 = 0.0, 28.0, 65.0, 100.0
os.makedirs('data/cyclone', exist_ok=True); LOG = open('data/cyclone/hric_log.txt', 'w')
def log(*a): print(*a, flush=True); print(*a, file=LOG, flush=True)
A = xr.open_zarr(ARCO, storage_options={'token': 'anon'}, chunks=None)
la = A.latitude.values; lo = A.longitude.values
il = np.where((la >= LA0) & (la <= LA1))[0]; io = np.where((lo >= LO0) & (lo <= LO1))[0]
LEVS = A.level.values; log('levels', list(LEVS), 'grid', len(il), 'x', len(io))
F3 = np.full((len(TIMES), len(V3), len(LEVS), len(il), len(io)), np.nan, np.float32)
F2 = np.full((len(TIMES), len(V2), len(il), len(io)), np.nan, np.float32)
for i, t in enumerate(TIMES):
    T = np.datetime64(dt.datetime.strptime(t, '%Y-%m-%dT%H'))
    for k, v in enumerate(V3):
        try: F3[i, k] = A[v].sel(time=T).isel(latitude=il, longitude=io).transpose('level', 'latitude', 'longitude').values
        except Exception as e: log(t, v, 'missing', repr(e)[:150])
    for k, v in enumerate(V2):
        try:
            x = A[v]; x = x.sel(time=T) if 'time' in x.dims else x
            F2[i, k] = x.isel(latitude=il, longitude=io).values
        except Exception as e: log(t, v, 'missing', repr(e)[:150])
    log(i, t, 'ok' if np.isfinite(F3[i, 0]).all() else 'MISSING T', 'sst finite', float(np.isfinite(F2[i, 1]).mean()))
os.makedirs('/tmp/cyc_out', exist_ok=True)
np.savez_compressed('/tmp/cyc_out/hric_fields.npz', f3=F3, f2=F2, times=np.array(TIMES), lats=la[il], lons=lo[io], v3=np.array(V3), v2=np.array(V2), levs=LEVS)
log('saved', os.path.getsize('/tmp/cyc_out/hric_fields.npz'))
