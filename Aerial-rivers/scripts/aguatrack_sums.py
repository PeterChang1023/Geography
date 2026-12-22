"""Stream the AguaTrack-ARCO-SA yearly e_track store and keep only period sums.

Store: HF dataset AguaTrackSA/AguaTrack-ARCO-SA-Aggregated, AguaTrack_ARCO_SA_yearly.zarr (pinned revision).
Each e_track chunk is (30 years, 100 receptors, 301 lat, 261 lon). For every chunk that holds at least one
receptor inside the Weng et al. (2026) box (1.5° cells 15N..49.5S, 85.5W..30W, i.e. edges 15.75N..50.25S,
86.25W..29.25W), the chunk is downloaded, decoded, summed over 2006-2015 and 1990-2019, and the two
(100, 301, 261) float32 sums are written to parts/. Raw chunks are never kept on disk.

Run:  PYTHONPATH=/data92/PeterChang/pylib_aguatrack python scripts/aguatrack_sums.py [--workers 4] [--test]
Then: python scripts/aguatrack_sums.py --assemble   (writes the two 0.25° nc files)
"""
import argparse, json, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np
from numcodecs import Blosc, Zstd

REV = "309e57bd2972241c921094ae18913fd048a8df5a"
BASE = f"https://huggingface.co/datasets/AguaTrackSA/AguaTrack-ARCO-SA-Aggregated/resolve/{REV}/AguaTrack_ARCO_SA_yearly.zarr"
OUT = "/data92/PeterChang/Geography/Aerial-rivers/data/AguaTrack"
PARTS = f"{OUT}/parts"
BOX = dict(lat=(-50.25, 15.75), lon=(-86.25, -29.25))
NR = 100
SHAPE = (30, NR, 301, 261)


def get(url, tries=6):
    for k in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=300) as r:
                return r.read()
        except Exception as e:
            if k == tries - 1:
                raise
            print(f"retry {k+1} {url[-30:]}: {e}", flush=True)
            time.sleep(10 * 2 ** k)


def small(name, dtype, codec):
    return np.frombuffer(codec.decode(get(f"{BASE}/{name}/c/" + "/".join(["0"] * {"lsm": 2}.get(name, 1)))), dtype)


def meta():
    lat = small("latitude", "<f4", Zstd()); lon = small("longitude", "<f4", Zstd())
    tlat = small("tag_lat", "<f4", Zstd()); tlon = small("tag_lon", "<f4", Zstd())
    t = small("time", "<i8", Zstd()).astype("datetime64[ns]")
    lsm = small("lsm", "i1", Blosc()).reshape(301, 261).astype(bool)
    tp = np.frombuffer(Blosc().decode(get(f"{BASE}/tagged_precip/c/0/0")), "<f4").reshape(30, -1)
    return lat, lon, tlat, tlon, t, lsm, tp


def chunk_ids(tlat, tlon):
    inbox = (tlat >= BOX["lat"][0]) & (tlat <= BOX["lat"][1]) & (tlon >= BOX["lon"][0]) & (tlon <= BOX["lon"][1])
    return sorted(set(np.nonzero(inbox)[0] // NR))


def do_chunk(c, years, i10):
    f = f"{PARTS}/c{c:03d}.npz"
    if os.path.exists(f):
        return c, 0.0, "skip"
    t0 = time.time()
    raw = get(f"{BASE}/e_track/c/0/{c}/0/0")
    a = np.frombuffer(Blosc().decode(raw), "<f4")
    n = a.size // (30 * 301 * 261)
    a = a.reshape(30, n, 301, 261)
    s10 = a[i10].sum(0, dtype=np.float64).astype(np.float32)
    s30 = a.sum(0, dtype=np.float64).astype(np.float32)
    np.savez(f + ".tmp.npz", s10=s10, s30=s30)
    os.replace(f + ".tmp.npz", f)
    return c, time.time() - t0, f"{len(raw)/1e6:.0f} MB"


def assemble():
    import xarray as xr
    m = np.load(f"{OUT}/meta.npz")
    ids = [int(f[1:4]) for f in sorted(os.listdir(PARTS)) if f.endswith(".npz") and not f.endswith("tmp.npz")]
    assert ids == list(m["chunks"]), "missing chunks"
    rec = np.concatenate([np.arange(c * NR, min((c + 1) * NR, len(m["tag_lat"]))) for c in ids])
    for key, lab in [("s10", "2006-2015"), ("s30", "1990-2019")]:
        e = np.concatenate([np.load(f"{PARTS}/c{c:03d}.npz")[key] for c in ids])
        yrs = slice(16, 26) if key == "s10" else slice(0, 30)
        ds = xr.Dataset(
            dict(e_track=(("receptor", "latitude", "longitude"), e,
                          dict(units="kg m-2 (sum over period)", long_name=f"tracked evaporation summed {lab}",
                               note="per unit area of the source cell; AguaTrack yearly store, WAM2layers v3, ERA5")),
                 tagged_precip=(("receptor",), m["tp"][yrs, rec].sum(0), dict(units="kg m-2 (sum over period)")),
                 tag_lat=(("receptor",), m["tag_lat"][rec]), tag_lon=(("receptor",), m["tag_lon"][rec]),
                 tagging_mask=(("receptor",), rec), lsm=(("latitude", "longitude"), m["lsm"])),
            coords=dict(latitude=m["lat"], longitude=m["lon"]),
            attrs=dict(source=f"HF AguaTrackSA/AguaTrack-ARCO-SA-Aggregated@{REV}", period=lab,
                       receptors="all receptors of the e_track chunks that touch the Weng et al. 2026 box"))
        enc = {"e_track": dict(zlib=True, complevel=4, chunksizes=(1, 301, 261))}
        ds.to_netcdf(f"{OUT}/etrack_sum_{lab}_0p25.nc", encoding=enc)
        print("wrote", lab, e.shape, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--assemble", action="store_true")
    a = ap.parse_args()
    if a.assemble:
        assemble(); sys.exit()
    os.makedirs(PARTS, exist_ok=True)
    lat, lon, tlat, tlon, t, lsm, tp = meta()
    years = t.astype("datetime64[Y]").astype(int) + 1970
    i10 = np.nonzero((years >= 2006) & (years <= 2015))[0]
    assert len(years) == 30 and years[0] == 1990 and list(i10) == list(range(16, 26)), years
    ids = chunk_ids(tlat, tlon)
    np.savez(f"{OUT}/meta.npz", lat=lat, lon=lon, tag_lat=tlat, tag_lon=tlon, lsm=lsm, tp=tp, chunks=np.array(ids))
    print(f"{len(ids)} of {int(np.ceil(len(tlat)/NR))} chunks needed; years {years[0]}-{years[-1]}", flush=True)
    if a.test:
        ids = ids[:1]
    t0 = time.time()
    with ThreadPoolExecutor(a.workers) as ex:
        futs = [ex.submit(do_chunk, c, years, i10) for c in ids]
        for k, fu in enumerate(as_completed(futs), 1):
            c, dt, msg = fu.result()
            print(f"[{k}/{len(ids)}] chunk {c} {msg} {dt:.0f}s  elapsed {(time.time()-t0)/60:.1f} min", flush=True)
    print("done", flush=True)
