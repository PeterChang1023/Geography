#!/usr/bin/env python3
"""Continent source masks for cropping 昊天's 1990–2025 source maps (only land sources inside the continent).

Built from the files' own `land` mask (Natural Earth 1:110m land, regionmask land_110), on the global 0.25° grid
(lat 79.5 … −79.5, lon −180 … 179.75), with 4-connected land components:

  AF  Africa  = the African mainland component (Sinai and Iberia cut off: land at lat > 27.6° and 32.3°E < lon < 60°E
                is removed before labelling, and so is Spanish land at lat >= 36° between 6.5°W and 4.5°W, which
                closes the Suez and Gibraltar links at 0.25°), plus Madagascar. So the North African coast of the
                MED run group is in, Sinai, Arabia, Europe and small islands (Canaries, Cape Verde, Zanzibar, …) are out.
  AU  Australia = land in 110–155°E, 44.5–10.6°S: the mainland, Tasmania and the near-shore islands (Kangaroo,
                Melville, …); New Guinea, Timor and the other Indonesian islands are out.
  SA  South America = land inside the paper box 86.25°W–29.25°W, 50.25°S–15.75°N (the same crop as
                data/Haotian_crop_box/, written here only for the map).

Writes data/continent_masks/source_mask_global.nc (AF, AU, SA on the global grid) and, for crop_curve.py's
`mask:FILE:VAR`, one file per run group on that run group's own grid: data/continent_masks/<RG>_mask.nc (var `src`).
To change a definition, edit `masks()` and rerun; nothing else needs to change.
"""
import sys
from pathlib import Path

import netCDF4
import numpy as np
from scipy import ndimage

HT = Path("/data92/isaacgbhk/Work/AguaTrack/source_maps_1990_2025/files")
OUT = Path(__file__).resolve().parent.parent / "data/continent_masks"
GROUPS = {"AF": ["SAH", "WAF", "CAF", "NEAF", "SEAF", "WSAF", "ESAF", "MDG"], "AU": ["NAU", "CAU", "EAU", "SAU"]}
LAT = np.round(np.arange(79.5, -79.51, -0.25), 2)
LON = np.round(np.arange(-180, 179.9, 0.25), 2)


def global_land():
    L = np.zeros((LAT.size, LON.size), np.int8)
    for r in ["SAH", "CAU"]:                      # both wrap the globe; together 79.5°N–79.5°S
        with netCDF4.Dataset(HT / f"{r}_source_maps_1990_2025.nc") as d:
            i = np.round((79.5 - d["lat"][:]) / 0.25).astype(int)
            L[i] |= np.asarray(d["land"][:], np.int8)
    return L


def masks(L):
    LA, LO = np.meshgrid(LAT, LON, indexing="ij")

    def comp(M, lat, lon):
        lab, _ = ndimage.label(M)                 # 4-connected
        return lab == lab[np.argmin(abs(LAT - lat)), np.argmin(abs(LON - lon))]

    cut = L.copy()
    cut[(LA > 27.6) & (LO > 32.3) & (LO < 60)] = 0         # Sinai / Levant
    cut[(LA >= 36.0) & (LO > -6.5) & (LO < -4.5)] = 0      # Gibraltar (Spanish side)
    AF = comp(cut, 5, 20) | comp(L, -19, 46.75)           # mainland + Madagascar
    AU = (L == 1) & (LO >= 110) & (LO <= 155) & (LA >= -44.5) & (LA <= -10.6)
    SA = (L == 1) & (LO >= -86.25) & (LO <= -29.25) & (LA >= -50.25) & (LA <= 15.75)
    return {"AF": AF, "AU": AU, "SA": SA}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    L = global_land()
    M = masks(L)
    with netCDF4.Dataset(OUT / "source_mask_global.nc", "w") as d:
        d.createDimension("lat", LAT.size); d.createDimension("lon", LON.size)
        d.createVariable("lat", "f8", ("lat",))[:] = LAT
        d.createVariable("lon", "f8", ("lon",))[:] = LON
        d.createVariable("land", "i1", ("lat", "lon"), zlib=True)[:] = L
        for k, v in M.items():
            d.createVariable(k, "i1", ("lat", "lon"), zlib=True)[:] = v.astype(np.int8)
        d.description = __doc__
    for cont, rgs in GROUPS.items():
        for r in rgs:
            with netCDF4.Dataset(HT / f"{r}_source_maps_1990_2025.nc") as s:
                la, lo = s["lat"][:], s["lon"][:]
            i = np.round((79.5 - la) / 0.25).astype(int)
            j = np.round((lo + 180) / 0.25).astype(int) % 1440
            src = M[cont][np.ix_(i, j)]
            with netCDF4.Dataset(OUT / f"{r}_mask.nc", "w") as d:
                d.createDimension("lat", la.size); d.createDimension("lon", lo.size)
                d.createVariable("lat", "f8", ("lat",))[:] = la
                d.createVariable("lon", "f8", ("lon",))[:] = lo
                d.createVariable("src", "i1", ("lat", "lon"), zlib=True)[:] = src.astype(np.int8)
                d.continent = cont
            print(f"{r}: {int(src.sum())} {cont} source cells on its grid (global {int(M[cont].sum())})", flush=True)


if __name__ == "__main__":
    sys.exit(main())
