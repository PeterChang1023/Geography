"""用作者（Ho Tin Hung）的 aerial river toy model 擬合非洲 drainage curves。

放在 Lorenz: /data92/PeterChang/Geography/Aerial-rivers/Code/fit_africa_toymodel.py
作者程式放在 Aerial-rivers/toy_model/（exact_fit.py，gitignore，不上 GitHub）

用法（conda activate jupyter_git）：
    python fit_africa_toymodel.py --which land --test          # 先只跑 30°E 那一欄（251 條）看看
    python fit_africa_toymodel.py --which land                # 全非洲，陸源曲線（3°/200）
    python fit_africa_toymodel.py --which all                 # 全非洲，全部來源曲線（3°/200）
    python fit_africa_toymodel.py --region samerica --which land --test   # 南美，只跑 60°W 那一欄
    python fit_africa_toymodel.py --region australia --which land         # 澳洲全區

--region（2026-12-21 加）：africa（預設，行為與檔名不變）| samerica | australia
  samerica  = run_group ∈ NWS, NSA, SAM, NES, SWS, SES, SSA（Reproduce 7.3）
  australia = run_group ∈ NAU, CAU, EAU, SAU（Reproduce 7.8.1，不含 NZ）
  --test 單一經線：africa 30°E、samerica 60°W、australia 135°E

做法：完全照作者 exact_fit.py 的 area_curve_to_ranks + fit_curves。
  預設用作者的設定：3°×3° 格子（CELL_AREA_KM2 = 111,280 km²）、max_duration 200、n_ranks 700。
  使用者 2026-12-18 看完 30°E 診斷後改用作者預設 3°：1.5°/800 的 land r2 中位數只有 0.57，
  熱帶曲線會跳到 p_r 高、duration 卡上限的解；3°/200 的 r2 中位數 0.76，參數範圍也窄很多。
  1.5° 仍可用：--cell-deg 1.5 --max-duration 800 --n-ranks 3000（= CELL_AREA_KM2/4 = 27,820 km²）。
"""
import os
for _v in ["OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"]:
    os.environ.setdefault(_v, "8")              # Lorenz 是共用機

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

ROOT = Path("/data92/PeterChang/Geography/Aerial-rivers")
sys.path.insert(0, str(ROOT / "toy_model"))
from exact_fit import CELL_AREA_KM2, area_curve_to_ranks, fit_curves  # noqa: E402

NC = {"land": ROOT / "data" / "drainage_curves_land.nc",
      "all": ROOT / "data" / "drainage_curves_allsources.nc"}
OUT = ROOT / "toy_model_output"            # gitignore
CELL_15 = CELL_AREA_KM2 / 4                # 1.5° × 1.5°（赤道），和作者 3° 常數同一個基準

p = argparse.ArgumentParser()
p.add_argument("--which", choices=["land", "all"], default="land")
p.add_argument("--max-duration", type=int, default=200)
p.add_argument("--n-ranks", type=int, default=700)
p.add_argument("--jobs", type=int, default=8)         # Lorenz 是共用機，預設 8
p.add_argument("--region", choices=["africa", "samerica", "australia"], default="africa")
p.add_argument("--cell-deg", type=float, choices=[1.5, 3.0], default=3.0,
               help="模型格子：3 → 作者預設 CELL_AREA_KM2（預設）；1.5 → CELL_AREA_KM2/4")
p.add_argument("--test", action="store_true", help="只跑單一經線（africa 30°E、samerica 60°W、australia 135°E）")
a = p.parse_args()
CELL = CELL_15 if a.cell_deg == 1.5 else CELL_AREA_KM2
CELL_TAG = "cell1p5" if a.cell_deg == 1.5 else "cell3p0"
REGION = {"africa": ("Africa", "非洲", 30.0, "_test30E"),
          "samerica": ("SouthAmerica", "南美", -60.0, "_test60W"),
          "australia": ("Australia", "澳洲", 135.0, "_test135E")}
FNAME, ZH, TEST_LON, TEST_TAG = REGION[a.region]

with xr.open_dataset(NC[a.which]) as ds:
    lat, lon = ds.tag_lat.values.astype(float), ds.tag_lon.values.astype(float)
    rg = ds.run_group.values.astype(str)
    levels = ds.level.values.astype(float)            # 0.005 … 0.995，199 個

    # 非洲 = AR6 非洲 8 區 + MED 北非沿岸（和 africa_desert_curves_Weng2026S4.ipynb / Curve_groups 同一個定義）
    AF_RG = ["SAH", "WAF", "CAF", "NEAF", "SEAF", "WSAF", "ESAF", "MDG"]
    med_af = (rg == "MED") & (lon > -18) & (lon < 32.6) & (lat < 37.4) \
             & ((lon < 12) | (lat < 34)) & ~((lon < -1) & (lat > 36))
    if a.region == "africa":
        sel = np.isin(rg, AF_RG) | med_af
    elif a.region == "samerica":
        sel = np.isin(rg, ["NWS", "NSA", "SAM", "NES", "SWS", "SES", "SSA"])
    else:
        sel = np.isin(rg, ["NAU", "CAU", "EAU", "SAU"])
    if a.test:
        sel &= np.isclose(lon, TEST_LON)
    idx = np.nonzero(sel)[0]
    # 整個讀進記憶體再選（約 150 MB）：用 isel 挑不連續的 cell 會讓 netCDF 對每個 cell 重解壓整塊 chunk，極慢
    area = ds.area_at_level.values.astype(float)[idx]             # (n, 199) km²

print(f"{a.which}（{a.cell_deg}° 格子 = {CELL:,.0f} km²）: {ZH}曲線 {len(idx):,} 條{f'（測試：{TEST_TAG[5:]}）' if a.test else ''}")

# 作者的函式要求面積沿 C 不遞減；不合格的先列出來設 NaN（輸出會是 NaN），不偷偷修
bad = (np.diff(area, axis=1) < 0).any(1)
if bad.any():
    print(f"  面積沿 C 有下降的曲線 {bad.sum()} 條 → 設 NaN，cell = {idx[bad][:20]} …")
    area[bad] = np.nan

t = time.time()
ranks = area_curve_to_ranks(area, levels, cell_area=CELL, n_ranks=a.n_ranks)
fit = fit_curves(ranks, max_duration=a.max_duration, n_jobs=a.jobs)
print(f"  擬合完成 {time.time() - t:.0f} s")

fit.insert(0, "cell", idx)
fit.insert(1, "lat", lat[idx])
fit.insert(2, "lon", lon[idx])
fit.insert(3, "run_group", rg[idx])
OUT.mkdir(exist_ok=True)
name = f"toyfit_{FNAME}_{a.which}_{CELL_TAG}_dur{a.max_duration}{TEST_TAG if a.test else ''}.csv"
fit.to_csv(OUT / name, index=False)
print(f"  → {OUT / name}")

# 快速檢查：卡在上限的比例（太多就要再加大 max_duration）、r2、參數範圍寬不寬
ok = fit.r2.notna()
print(f"  duration = 上限 {a.max_duration} 的比例：{(fit.duration[ok] == a.max_duration).mean():.1%}")
print(f"  r2 中位數 {fit.r2[ok].median():.2f}，r2<0.5 的比例 {(fit.r2[ok] < 0.5).mean():.1%}")
for k in ["p_r", "p_l", "p_a"]:
    w = (fit[k + "_max"] - fit[k + "_min"])[ok]
    print(f"  {k} 範圍寬度中位數 {w.median():.0f} 個百分點（>30 的比例 {(w > 30).mean():.1%}）")
