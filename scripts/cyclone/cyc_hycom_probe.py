"""7 Dec: ESPC-D NCSS request-format probe (Fengal date). Tries variants of path / time / vertical arguments on a small box; logs status and size.
GitHub 'ocean probe' -> data/cyclone/wx/hycom_probe.json"""
import json, os, time, urllib.request, io
B = 'north=14&west=84&east=86&south=12&disableProjSubset=on&horizStride=1'
V = [('grid,time,vert=', f'https://ncss.hycom.org/thredds/ncss/grid/ESPC-D-V02/t3z/2024?var=water_temp&{B}&time=2024-11-23T18:00:00Z&vertCoord=&accept=netcdf'),
     ('grid,time,novert', f'https://ncss.hycom.org/thredds/ncss/grid/ESPC-D-V02/t3z/2024?var=water_temp&{B}&time=2024-11-23T18:00:00Z&accept=netcdf'),
     ('grid,time12', f'https://ncss.hycom.org/thredds/ncss/grid/ESPC-D-V02/t3z/2024?var=water_temp&{B}&time=2024-11-23T12:00:00Z&accept=netcdf'),
     ('grid,range', f'https://ncss.hycom.org/thredds/ncss/grid/ESPC-D-V02/t3z/2024?var=water_temp&{B}&time_start=2024-11-23T18:00:00Z&time_end=2024-11-23T18:00:00Z&accept=netcdf'),
     ('nogrid', f'https://ncss.hycom.org/thredds/ncss/ESPC-D-V02/t3z/2024?var=water_temp&{B}&time=2024-11-23T18:00:00Z&accept=netcdf'),
     ('grid,nc4', f'https://ncss.hycom.org/thredds/ncss/grid/ESPC-D-V02/t3z/2024?var=water_temp&{B}&time=2024-11-23T18:00:00Z&accept=netcdf4'),
     ('grid,dataset.xml', 'https://ncss.hycom.org/thredds/ncss/grid/ESPC-D-V02/t3z/2024/dataset.xml'),
     ('s3z,time', f'https://ncss.hycom.org/thredds/ncss/grid/ESPC-D-V02/s3z/2024?var=salinity&{B}&time=2024-11-23T18:00:00Z&accept=netcdf')]
out = []
for lab, u in V:
    t0 = time.time()
    try:
        b = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'megam'}), timeout=300).read(); r = dict(lab=lab, ok=True, bytes=len(b), s=round(time.time() - t0))
        if lab.endswith('xml'): r['head'] = b[:3000].decode('utf8', 'replace')
    except Exception as x:
        body = ''
        try: body = x.read()[:600].decode('utf8', 'replace')
        except Exception: pass
        r = dict(lab=lab, ok=False, err=repr(x)[:150], body=body, s=round(time.time() - t0))
    out.append(r); print(r, flush=True)
os.makedirs('data/cyclone/wx', exist_ok=True); json.dump(out, open('data/cyclone/wx/hycom_probe.json', 'w'), indent=1)
