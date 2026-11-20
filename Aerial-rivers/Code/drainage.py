"""Drainage curves from data/drainage_curves_land.nc and their k-means groups.

Same algorithm as Code/Reproduce.ipynb (sections 3, 4, 6, 7.1, 7.3–7.8), moved here so other
notebooks can import it without rerunning Reproduce:

* curve: ln(area + a) interpolated linearly to 1000 points of C (a = smallest positive area / 10),
  area in "equator-equivalent square degrees" = km^2 / area of 1 deg x 1 deg at the equator (no cos(lat));
* feature: 100 evenly spaced points of the 1000-point curve, linear area, not standardised;
* A50: area at C = 50 %;
* turning point: first peak of the smoothed change of the slope angle (authors' Turningpoint_peak.ipynb);
* groups: k-means (n_init=50, random_state=0, on float64 features), named G1..Gk by the median A50, smallest first.

Every curve keeps the `cell` id of the nc file, which is also the id in the Lagrangian trajectory files.
"""

import numpy as np
import xarray as xr
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks, medfilt
from sklearn.cluster import KMeans
from sklearn.metrics import calinski_harabasz_score

# IPCC AR6 run groups of each continent (same lists as Reproduce.ipynb section 7)
CONTINENTS = {
    "南美洲": ["NWS", "NSA", "SAM", "NES", "SWS", "SES", "SSA"],
    "北美洲": ["NWN", "NEN", "WNA", "CNA", "ENA", "NCA", "SCA", "CAR"],
    "歐洲": ["NEU", "WCE", "EEU", "MED"],
    "非洲": ["SAH", "WAF", "CAF", "NEAF", "SEAF", "WSAF", "ESAF", "MDG"],
    "亞洲": ["WSB", "ESB", "RFE", "WCA", "ECA", "TIB", "EAS", "ARP", "SAS", "SEA"],
    "大洋洲": ["NAU", "CAU", "EAU", "SAU", "NZ"],
}
GG_COLORS = ["#459C76", "#C07BA3", "#2E6EAD", "#DBA137"]   # paper Fig. 2 colours of G1..G4
IDX100 = np.linspace(0, 999, 100).astype(int)               # 100 feature points out of 1000
EARTH_R = 6371.0088                                          # km


def deg2_km2(lat):
    """Area (km^2) of a 1 deg x 1 deg cell centred at `lat`."""
    return EARTH_R ** 2 * np.deg2rad(1.0) * (np.sin(np.deg2rad(lat + 0.5)) - np.sin(np.deg2rad(lat - 0.5)))


def slope(x, y):
    """Authors' slope: central difference over +-2 points, shorter differences at the ends."""
    s = np.empty(len(x))
    s[0] = (y[1] - y[0]) / (x[1] - x[0])
    s[1] = (y[2] - y[0]) / (x[2] - x[0])
    s[-2] = (y[-1] - y[-3]) / (x[-1] - x[-3])
    s[-1] = (y[-1] - y[-2]) / (x[-1] - x[-2])
    s[2:-2] = (y[4:] - y[:-4]) / (x[4:] - x[:-4])
    return s


def turning(x, y):
    """Authors' turning points: returns the smoothed d(theta) curve and the C values of its peaks."""
    theta = np.degrees(np.arctan(slope(x, y / 10)))
    r = gaussian_filter1d(medfilt(np.gradient(theta), kernel_size=15), sigma=10)
    peaks, _ = find_peaks(r, prominence=0.05)
    return r, x[peaks]


def build_curves(path, run_groups=None, chunk=20000):
    """Build the curves of every cell (or only the cells whose run_group is in `run_groups`).

    Returns a dict:
      cell, lat, lon, run_group : (n,)   cell id and position from the nc file
      X    : (1000,)  C [%] of the interpolated curve
      xc   : (100,)   C [%] of the 100 feature points
      feat : (n, 100) area of the 100 feature points [equator-equivalent deg^2]
      a50  : (n,)     area at C = 50 %
      tp   : (n,)     first turning point [%] (NaN if none)
    """
    ds = xr.open_dataset(path)
    sel = np.ones(ds.sizes["cell"], bool) if run_groups is None else np.isin(ds.run_group.values, run_groups)
    idx = np.nonzero(sel)[0]
    n = len(idx)

    x = ds.level.values * 100
    X = np.linspace(x.min(), x.max(), 1000)
    j = np.clip(np.searchsorted(x, X) - 1, 0, len(x) - 2)
    w = (X - x[j]) / (x[j + 1] - x[j])
    i50 = np.argmin(np.abs(X - 50))
    unit = deg2_km2(0.0)

    feat = np.empty((n, 100), np.float32)
    a50 = np.empty(n, np.float32)
    tp = np.full(n, np.nan, np.float32)
    area = ds.area_at_level
    for s in range(0, n, chunk):
        y = area.isel(cell=idx[s:s + chunk]).values / unit
        a = np.where(y > 0, y, np.inf).min(1, keepdims=True) / 10
        L = np.log(y + a)
        Ai = np.exp(L[:, j] * (1 - w) + L[:, j + 1] * w) - a
        feat[s:s + chunk] = Ai[:, IDX100]
        a50[s:s + chunk] = Ai[:, i50]
        for k, r in enumerate(Ai):
            p = turning(X, r)[1]
            tp[s + k] = p[0] if len(p) else np.nan

    out = dict(cell=ds.cell.values[idx], lat=ds.tag_lat.values[idx], lon=ds.tag_lon.values[idx],
               run_group=ds.run_group.values[idx], X=X, xc=X[IDX100], feat=feat, a50=a50, tp=tp)
    ds.close()
    return out


def ch_scores(feat, ks=range(2, 10), n_init=10, random_state=0):
    """Calinski-Harabasz score of k-means for each k (higher is better)."""
    feat = np.asarray(feat, np.float64)
    ks = np.asarray(list(ks))
    ch = np.array([calinski_harabasz_score(feat, KMeans(k, n_init=n_init, random_state=random_state).fit_predict(feat))
                   for k in ks])
    return ks, ch


def kmeans_groups(feat, a50, k=4, n_init=50, random_state=0):
    """k-means groups 0..k-1, renamed so that group 0 (G1) has the smallest median A50.

    The features are cast to float64: with float32, k-means in sklearn gives 1-3 different border
    cells from one run to the next (multi-threaded sums); float64 gives the same result every run.
    """
    feat = np.asarray(feat, np.float64)
    lab = KMeans(n_clusters=k, n_init=n_init, random_state=random_state).fit_predict(feat)
    med = [np.median(a50[lab == g]) for g in range(k)]
    rank = np.empty(k, int)
    rank[np.argsort(med)] = np.arange(k)
    return rank[lab]
