"""Toy model（作者 exact_fit.py）擬合昊天 1990–2025、只算洲內陸地來源的曲線（ERA5_Haotian_continents.ipynb 存的 npz）。

設定和 fit_africa_toymodel.py 相同：3° 格子（CELL_AREA_KM2）、max_duration 200、n_ranks 700。Lorenz 最多 4 核。
用法：python fit_toymodel_cont.py --region SA|AF|AU [--jobs 4]
輸出：toy_model_output/toyfit_{SouthAmerica|Africa|Australia}_land_cont1990-2025_cell3p0_dur200.csv
"""
import os
N = 4
os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:N])
for _v in ["OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"]:
    os.environ[_v] = "1"
import argparse, sys, time
from pathlib import Path
import numpy as np

ROOT = Path("/data92/PeterChang/Geography/Aerial-rivers")
sys.path.insert(0, str(ROOT / "toy_model"))
from exact_fit import CELL_AREA_KM2, area_curve_to_ranks, fit_curves  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--region", choices=["SA", "AF", "AU"], required=True)
p.add_argument("--jobs", type=int, default=N)
p.add_argument("--max-duration", type=int, default=200)
p.add_argument("--n-ranks", type=int, default=700)
a = p.parse_args()
NAME = {"SA": "SouthAmerica", "AF": "Africa", "AU": "Australia"}[a.region]

z = np.load(ROOT / "data/Haotian_crop_continent/curves_groups_1990-2025_cont.npz")
area = z[f"{a.region}_A"].astype(float); levels = z["level"].astype(float)
bad = (np.diff(area, axis=1) < 0).any(1) | np.isnan(area).any(1)
if bad.any():
    print(f"  面積沿 C 有下降或缺值的曲線 {bad.sum()} 條 → NaN")
    area[bad] = np.nan
t = time.time()
ranks = area_curve_to_ranks(area, levels, cell_area=CELL_AREA_KM2, n_ranks=a.n_ranks)
fit = fit_curves(ranks, max_duration=a.max_duration, n_jobs=a.jobs)
print(f"{NAME}: {len(area):,} 條，擬合 {time.time() - t:.0f} s")
fit.insert(0, "cell", z[f"{a.region}_cell"]); fit.insert(1, "lat", z[f"{a.region}_lat"])
fit.insert(2, "lon", z[f"{a.region}_lon"]); fit.insert(3, "G4", z[f"{a.region}_g4"] + 1)
if a.region == "AF":
    fit.insert(4, "G5", z["AF_g5"] + 1)
out = ROOT / "toy_model_output" / f"toyfit_{NAME}_land_cont1990-2025_cell3p0_dur{a.max_duration}.csv"
fit.to_csv(out, index=False); print("  →", out)
ok = fit.r2.notna()
print(f"  卡 {a.max_duration} 的比例 {(fit.duration[ok] == a.max_duration).mean():.1%}，r2 中位數 {fit.r2[ok].median():.2f}，r2<0.5 {(fit.r2[ok] < 0.5).mean():.1%}")
