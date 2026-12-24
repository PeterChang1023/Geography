#!/usr/bin/env python3
"""Merge 昊天's 0.25° 1990–2025 source maps onto the author's 1.5° grid (724 cells).

Same method as Code/ERA5_AguaTrack_SA.ipynb section 2 (AguaTrack):
  * receptor (target) 0.25° cells -> 1.5° cell by area-overlap weight w_r (0.5 on an edge, 0.25 on a corner);
  * source 0.25° cells -> 1.5° cell by the same overlap weight, LAND cells only (昊天's `land`, Natural
    Earth 1:110m), times the true source-cell area (km², so e_track_sum [kg m-2] becomes a mass);
  * V[R, S] = sum_r w_r(R) * sum_s e_track_sum_r(s) * area_s * w_s(S)  (mm km², = 1e6 kg)
  * P[R]   = sum_r w_r(R) * tagged_precip_mass_r                       (mm km²)
Only sources inside the 724 cells are kept (= the box, land only), as in the paper.

Output: data/Haotian_crop_box/V_1p5_724_1990-2025.npz  (V, P, lat, lon of the 724 cells)
Usage:  python haotian_to_1p5.py --workers 4
"""
import argparse
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HT = Path("/data92/isaacgbhk/Work/AguaTrack/source_maps_1990_2025/files")
ROOT = Path("/data92/PeterChang/Geography/Aerial-rivers")
OUT = ROOT / "data/Haotian_crop_box/V_1p5_724_1990-2025.npz"
SA = ["NWS", "NSA", "SAM", "NES", "SWS", "SES", "SSA"]

gg_fix = np.loadtxt(ROOT / "Original_code_from_authors/group_fix_4groups.txt")
gg_glat = np.arange(-49.5, 16, 1.5)[::-1]
gg_glon = np.arange(-85.5, -29, 1.5)
gg_ii, gg_jj = np.nonzero(gg_fix)
N = len(gg_ii)


def overlap_1d(p, centers, half_cell=0.125, half_big=0.75):
    lo = np.maximum(p[None, :] - half_cell, centers[:, None] - half_big)
    hi = np.minimum(p[None, :] + half_cell, centers[:, None] + half_big)
    return np.clip(hi - lo, 0, None) / (2 * half_cell)


def weights_points(plat, plon):
    return overlap_1d(plat, gg_glat)[gg_ii] * overlap_1d(plon, gg_glon)[gg_jj]   # (724, n)


def work(args):
    region, targets = args
    import netCDF4
    with netCDF4.Dataset(HT / f"{region}_source_maps_1990_2025.nc") as d:
        d.set_auto_mask(False)
        lat, lon = d["lat"][:], d["lon"][:]
        rows = np.nonzero((lat > gg_glat.min() - 0.875) & (lat < gg_glat.max() + 0.875))[0]
        cols = np.nonzero((lon > gg_glon.min() - 0.875) & (lon < gg_glon.max() + 0.875))[0]
        r0, r1, c0, c1 = rows.min(), rows.max() + 1, cols.min(), cols.max() + 1
        la, lo = np.meshgrid(lat[r0:r1], lon[c0:c1], indexing="ij")
        land = d["land"][r0:r1, c0:c1] != 0
        area = np.broadcast_to(d["cell_area"][r0:r1][:, None], la.shape)
        W_src = weights_points(la.ravel(), lo.ravel()) * (area * land).ravel()[None, :]   # (724, npix)
        tl, tn = d["tag_lat"][:], d["tag_lon"][:]
        W_rec = weights_points(tl[targets], tn[targets])                                  # (724, nt)
        pm = d["tagged_precip_mass"][:][targets]
        V = np.zeros((N, N)); P = W_rec @ pm
        for j, t in enumerate(targets):
            e = np.asarray(d["e_track_sum"][t, r0:r1, c0:c1], np.float64).ravel()
            V += np.outer(W_rec[:, j], W_src @ e)
    return V, P, len(targets)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    import netCDF4
    jobs = []
    for r in SA:
        with netCDF4.Dataset(HT / f"{r}_source_maps_1990_2025.nc") as d:
            d.set_auto_mask(False)
            w = weights_points(d["tag_lat"][:], d["tag_lon"][:]).sum(0)
        t = np.nonzero(w > 0)[0]                                   # targets inside the 724 cells
        jobs += [(r, b) for b in np.array_split(t, max(1, len(t) // 300)) if b.size]
    print(f"{sum(len(b) for _, b in jobs)} targets in {len(jobs)} batches", flush=True)
    t0 = time.time()
    V = np.zeros((N, N)); P = np.zeros(N); done = 0
    with ProcessPoolExecutor(a.workers) as ex:
        for v, p, n in ex.map(work, jobs):
            V += v; P += p; done += n
            print(f"  {done} targets, {time.time() - t0:.0f} s", flush=True)
    np.savez(OUT, V=V, P=P, lat=gg_glat[gg_ii], lon=gg_glon[gg_jj])
    print(f"wrote {OUT} in {time.time() - t0:.0f} s; cells without sources: {(V.sum(1) == 0).sum()}")


if __name__ == "__main__":
    sys.exit(main())
