"""8 Dec (S2-2 diagnostic D7): ERA5 6-hourly surface forcing for an offline column-ocean run over the S2-2 box, 18 exam starts, days 0-10.
WeatherBench2 ERA5 1.5 deg 6-h: 6-h mean surface sensible/latent heat flux, net LW/SW (downward positive), 10 m wind, turbulent stress if present,
SST. Box 0-27N 37.5-102E. GitHub 'flux10 truth' -> data/cyclone/wx/flux10_2020.npz (<YYYYMMDD>_<var> [41 times, lat, lon]; lat, lon)."""
import os, json, datetime as dt, numpy as np, xarray as xr
ERA = 'gs://weatherbench2/datasets/era5/1959-2023_01_10-6h-240x121_equiangular_with_poles_conservative.zarr'
E = xr.open_zarr(ERA, storage_options={'token': 'anon'}, chunks=None)
VARS = {'shf': 'mean_surface_sensible_heat_flux', 'lhf': 'mean_surface_latent_heat_flux', 'snlw': 'mean_surface_net_long_wave_radiation_flux',
        'snsw': 'mean_surface_net_short_wave_radiation_flux', 'u10': '10m_u_component_of_wind', 'v10': '10m_v_component_of_wind',
        'tx': 'mean_eastward_turbulent_surface_stress', 'ty': 'mean_northward_turbulent_surface_stress', 'sst': 'sea_surface_temperature'}
have = {k: v for k, v in VARS.items() if v in E}; print('available', sorted(have), 'missing', sorted(set(VARS) - set(have)), flush=True)
ST = [c['time'] for c in json.load(open('data/cyclone/ocean_starts.json')) if c['name'] == 'exam']
la = E.latitude.values; lo = E.longitude.values; jj = (la >= -1.6) & (la <= 27.1); ii = (lo >= 37.4) & (lo <= 102.1)
out = {'lat': la[jj].astype(np.float32), 'lon': lo[ii].astype(np.float32)}
for s in ST:
    t0 = dt.datetime.strptime(s, '%Y-%m-%dT%H'); ts = [np.datetime64(t0 + dt.timedelta(hours=6 * h)) for h in range(41)]
    for k, v in have.items():
        try:
            x = E[v].sel(time=ts).transpose('time', 'latitude', 'longitude').values[:, jj][:, :, ii]
            out[f'{t0:%Y%m%d}_{k}'] = x.astype(np.float32)
        except Exception as e: print('err', s, k, repr(e)[:150], flush=True)
    print(s, 'ok', flush=True)
os.makedirs('data/cyclone/wx', exist_ok=True); np.savez_compressed('data/cyclone/wx/flux10_2020.npz', **out); print('saved', flush=True)
