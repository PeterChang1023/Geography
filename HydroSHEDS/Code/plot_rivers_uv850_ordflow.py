"""HydroRIVERS v1.0 filtered by ORD_FLOW (discharge class; usage: python plot_rivers_uv850_ordflow.py 4 -> ORD_FLOW <= 4, i.e. >= 100 m3/s) + ERA5 850 hPa mean wind 1990-2021. Domain lon -180..180, lat -60..60."""
from pathlib import Path
import sys
import time
import numpy as np
import xarray as xr
import pyogrio
import shapely
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import cartopy.feature as cfeature

ROOT = Path("/data92/PeterChang/Geography")
RIV = ROOT / "HydroSHEDS/Data/HydroRIVERS_v10_shp/HydroRIVERS_v10.shp"
WIND = ROOT / "Aerial-rivers/Lagrangian/data/uv850_clim_1990-2021_0p25.nc"
OUT = ROOT / "HydroSHEDS/Figures"
OUT.mkdir(parents=True, exist_ok=True)

W, E, S, N = -180, 180, -60, 60
PERIOD = "1990-2021"
ARROW_STEP = 16          # 0.25 deg * 16 = arrow every 4 deg
# ORD_FLOW: 1 >= 100000 m3/s, 2 >= 10000, 3 >= 1000, 4 >= 100, 5 >= 10 ... (1971-2000 WaterGAP mean)
# NB: ORD_CLAS is the classical (main stem = 1) order, NOT a discharge class
MAX_FLOW = int(sys.argv[1]) if len(sys.argv) > 1 else 4

ds = xr.open_dataset(WIND).squeeze(drop=True)
lon_name = "lon" if "lon" in ds.dims else "longitude"
lat_name = "lat" if "lat" in ds.dims else "latitude"
ds = ds.rename({lon_name: "lon", lat_name: "lat"})
ds = ds.assign_coords(lon=((ds.lon + 180) % 360) - 180).sortby(["lon", "lat"])
ds = ds.sel(lat=slice(S, N))
u, v = ds["u"].values, ds["v"].values
spd = np.hypot(u, v)
print(f"wind grid {ds.lat.size} x {ds.lon.size}", flush=True)

t0 = time.time()
gdf = pyogrio.read_dataframe(RIV, columns=["ORD_FLOW"], bbox=(W, S, E, N),
                           where=f"ORD_FLOW <= {MAX_FLOW}", use_arrow=True)  # filter column must be read with use_arrow
print(f"read {len(gdf):,} river segments in {time.time() - t0:.0f} s", flush=True)
xy, idx = shapely.get_coordinates(gdf.geometry.values, return_index=True)
del gdf
breaks = np.flatnonzero(np.diff(idx)) + 1
xy = np.insert(xy, breaks, np.nan, axis=0)
print(f"{len(xy):,} vertices, prepared in {time.time() - t0:.0f} s", flush=True)

fig = plt.figure(figsize=(18, 7), dpi=200)
ax = plt.axes(projection=ccrs.PlateCarree())
ax.set_extent([W, E, S, N], crs=ccrs.PlateCarree())
cf = ax.pcolormesh(ds.lon, ds.lat, spd, cmap="Greys", vmin=0, vmax=14, alpha=0.55,
                   shading="nearest", transform=ccrs.PlateCarree(), rasterized=True)
ax.add_feature(cfeature.COASTLINE.with_scale("50m"), linewidth=0.4, color="0.25")
ax.plot(xy[:, 0], xy[:, 1], color="tab:blue", linewidth=0.4, alpha=0.9, rasterized=True, zorder=3)
sub = (slice(None, None, ARROW_STEP), slice(None, None, ARROW_STEP))
LON, LAT = np.meshgrid(ds.lon.values, ds.lat.values)
ax.quiver(LON[sub], LAT[sub], u[sub], v[sub], scale=300, width=0.0012, color="k",
          transform=ccrs.PlateCarree(), zorder=4)
gl = ax.gridlines(draw_labels=True, linewidth=0.3, color="0.6")
gl.top_labels = gl.right_labels = False
ax.set_title(f"HydroRIVERS v1.0, ORD_FLOW ≤ {MAX_FLOW} (≥ {10 ** (6 - MAX_FLOW):g} m³/s, {len(breaks) + 1:,} segments) + ERA5 850 hPa mean wind {PERIOD} "
             f"(0.25°, interpolated)", loc="left", fontsize=10)
fig.colorbar(cf, ax=ax, orientation="horizontal", shrink=0.4, pad=0.07, label="850 hPa wind speed (m s$^{-1}$)")
out = OUT / f"rivers_ORDFLOW{MAX_FLOW}_uv850_{PERIOD}_global.png"
fig.savefig(out, bbox_inches="tight")
print(f"saved {out}  total {time.time() - t0:.0f} s", flush=True)
