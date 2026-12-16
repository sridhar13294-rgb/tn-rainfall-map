"""SA-1b input: ETOPO 2022 30" (reg_oro_etopo30s.npz) block-averaged to 1/24 deg (5x5 points, ~4.6 km) in the SAME format
as reg_oro_era5.npz (lat, lon, zs m, lsm land fraction, sdor m), so r5_link.domain() uses it unchanged (bilinear to 9 km,
then lowpass(6 dx)). zs = mean of max(z, 0); lsm = share of points with z > 0; sdor = std of max(z, 0) in the block.
Usage: oro_etopo_pack.py IN.npz OUT.npz"""
import sys, numpy as np
E = np.load(sys.argv[1]); z = E['z'].astype(np.float32); la = E['lat']; lo = E['lon']; b = 5
ny, nx = (z.shape[0] // b) * b, (z.shape[1] // b) * b
z = z[:ny, :nx]; zp = np.maximum(z, 0)
blk = lambda a: a.reshape(ny // b, b, nx // b, b)
zs = blk(zp).mean((1, 3)); lsm = blk((z > 0).astype(np.float32)).mean((1, 3)); sd = blk(zp).std((1, 3))
lat = la[:ny].reshape(-1, b).mean(1); lon = lo[:nx].reshape(-1, b).mean(1)
np.savez_compressed(sys.argv[2], lat=lat.astype(np.float32), lon=lon.astype(np.float32), zs=zs.astype(np.float32), lsm=lsm.astype(np.float32), sdor=sd.astype(np.float32))
print('packed', zs.shape, 'zs max', float(zs.max()), 'lat', lat[0], lat[-1], 'lon', lon[0], lon[-1])
