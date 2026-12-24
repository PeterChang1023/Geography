import os
os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:4])
import numpy as np, netCDF4, xarray as xr, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
plt.rcParams["font.sans-serif"] = ["Noto Sans CJK TC", "Noto Sans CJK JP", "WenQuanYi Zen Hei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
B = "/data92/PeterChang/Geography/Aerial-rivers/"
d = netCDF4.Dataset(B + "data/continent_masks/source_mask_global.nc")
lat, lon, L = d["lat"][:], d["lon"][:], d["land"][:].astype(int)
old = xr.open_dataset(B + "data/drainage_curves_land.nc")
rg, tl, to = old.run_group.values, old.tag_lat.values, old.tag_lon.values
G = {"AF": ["SAH", "WAF", "CAF", "NEAF", "SEAF", "WSAF", "ESAF", "MDG"], "AU": ["NAU", "CAU", "EAU", "SAU"],
     "SA": ["NWS", "NSA", "SAM", "NES", "SWS", "SES", "SSA"]}
EXT = {"AF": (-25, 60, -40, 42), "AU": (108, 158, -46, -5), "SA": (-95, -25, -60, 18)}
TITLE = {"AF": "非洲：非洲大陸（含地中海南岸）＋馬達加斯加\n不含西奈半島、阿拉伯半島、歐洲、外海小島",
         "AU": "澳洲：本土＋塔斯馬尼亞＋近岸島嶼（110–155°E、44.5–10.6°S）\n不含新幾內亞、帝汶等印尼島嶼",
         "SA": "南美：論文框（86.25–29.25°W、50.25°S–15.75°N）內陸地\n（和先前 Haotian_crop_box 相同）"}
cmap = ListedColormap(["white", "#D9D9D9", "#9EC5E8", "#2E6EAD", "#E67E22"])
norm = BoundaryNorm(np.arange(-0.5, 5.5, 1), 5)
fig, axs = plt.subplots(1, 3, figsize=(19, 7.2), gridspec_kw={"width_ratios": [85 / 82, 50 / 41, 70 / 78]})
for ax, k in zip(axs, ["AF", "AU", "SA"]):
    M = d[k][:].astype(bool)
    C = L.copy(); C[M] = 2
    s = np.isin(rg, G[k]); i = np.round((79.5 - tl[s]) / 0.25).astype(int); j = np.round((to[s] + 180) / 0.25).astype(int) % 1440
    C[i, j] = np.where(M[i, j], 3, 4)
    x0, x1, y0, y1 = EXT[k]
    jj = (lon >= x0) & (lon <= x1); ii = (lat >= y0) & (lat <= y1)
    ax.pcolormesh(lon[jj], lat[ii], C[np.ix_(ii, jj)], cmap=cmap, norm=norm, shading="nearest")
    if k == "SA":
        ax.plot([-86.25, -29.25, -29.25, -86.25, -86.25], [-50.25, -50.25, 15.75, 15.75, -50.25], "k--", lw=0.8)
    ax.set_aspect("equal"); ax.set_xlim(x0, x1); ax.set_ylim(y0, y1)
    nin = int((C[i, j] == 3).sum()); nout = int((C[i, j] == 4).sum())
    ax.set_title(TITLE[k] + f"\n來源格 {int(M.sum()):,}；目標格 {s.sum():,}（落在遮罩外 {nout}）", fontsize=10)
    ax.set_xlabel("經度"); ax.set_ylabel("緯度"); ax.grid(alpha=0.3)
for c, lab in zip(["#9EC5E8", "#2E6EAD", "#E67E22", "#D9D9D9"],
                  ["來源遮罩（保留的陸地來源）", "目標格點（在遮罩內）", "目標格點（在遮罩外，多為海岸格；也含西奈、帝汶、新幾內亞尖端）", "遮罩外陸地（裁掉的來源）"]):
    axs[0].plot([], [], "s", c=c, ms=10, label=lab)
fig.legend(loc="lower center", ncol=4, fontsize=10, frameon=False)
fig.suptitle("只算洲內陸地來源：三洲的來源遮罩（Natural Earth 1:110m 陸地，0.25°，和昊天檔內 land 相同）", fontsize=13)
plt.tight_layout(rect=(0, 0.05, 1, 0.97))
os.makedirs(B + "Figures/ERA5_Haotian_continents", exist_ok=True)
plt.savefig(B + "Figures/ERA5_Haotian_continents/source_masks_3continents.png", dpi=150, bbox_inches="tight")
