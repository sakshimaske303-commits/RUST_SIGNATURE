# NDVI, ferric-iron and Al-OH band depths, a 3-class surface map, and a check against the mine's working areas
import json
import os

import numpy as np
import pandas as pd
import rasterio
from rasterio.warp import transform

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIF = os.path.join(BASE, "Noamundi_Hyperion_16Apr2011_mine.tif")
OUT = os.path.join(BASE, "outputs")
CLASSES = ["Vegetation", "Bare ground with iron-oxide absorption", "Bare ground without clear iron-oxide absorption"]
# working areas listed in the Indian Bureau of Mines inspection report (lat min, lat max, lon min, lon max)
WORKINGS = {
    "Hill 3&4": (22.139897, 22.145222, 85.500094, 85.503625),
    "Hill 5&6": (22.120742, 22.127586, 85.487433, 85.497889),
    "Western Pit": (22.138553, 22.143917, 85.487544, 85.493128),
}


def mean_band(cube, wl, keep, lo, hi):
    sel = keep & (wl >= lo) & (wl <= hi)
    return cube[sel].mean(axis=0), wl[sel].mean()


def band_depth(cube, wl, keep, left, centre, right):
    l, wl_l = mean_band(cube, wl, keep, *left)
    c, wl_c = mean_band(cube, wl, keep, *centre)
    r, wl_r = mean_band(cube, wl, keep, *right)
    continuum = l + (wl_c - wl_l) / (wl_r - wl_l) * (r - l)
    return 1 - c / continuum


def otsu(x):
    hist, edges = np.histogram(x, bins=256)
    mids = (edges[:-1] + edges[1:]) / 2
    w0 = np.cumsum(hist); w1 = w0[-1] - w0
    m0 = np.cumsum(hist * mids) / np.maximum(w0, 1)
    m1 = (np.sum(hist * mids) - np.cumsum(hist * mids)) / np.maximum(w1, 1)
    return mids[np.argmax(w0 * w1 * (m0 - m1) ** 2)]


def main():
    d = np.load(os.path.join(OUT, "prepared.npz"))
    rad, iarr, wl, keep, valid = d["radiance"], d["iarr"], d["wl"], d["keep"], d["valid"]

    red, _ = mean_band(rad, wl, keep, 640, 680)
    nir, _ = mean_band(rad, wl, keep, 820, 880)
    ndvi = (nir - red) / (nir + red)
    ferric = band_depth(iarr, wl, keep, (740, 780), (860, 910), (990, 1030))
    aloh = band_depth(iarr, wl, keep, (2120, 2150), (2190, 2220), (2240, 2270))
    for a in (ndvi, ferric, aloh):
        a[~valid] = np.nan

    veg_thr = otsu(ndvi[valid])
    veg = valid & (ndvi > veg_thr)
    bare = valid & ~veg
    fe_thr = 0.0  # a band deeper than the scene average, i.e. a real dip near 900 nm
    classes = np.full(valid.shape, -1, np.int16)
    classes[veg] = 0
    classes[bare & (ferric > fe_thr)] = 1
    classes[bare & (ferric <= fe_thr)] = 2

    with rasterio.open(TIF) as src:
        profile, tr, crs = src.profile, src.transform, src.crs
    rows, cols = np.indices(valid.shape)
    xs, ys = tr * (cols + 0.5, rows + 0.5)
    work = np.zeros(valid.shape, bool)
    for la0, la1, lo0, lo1 in WORKINGS.values():
        (x0, x1), (y0, y1) = transform("EPSG:4326", crs, [lo0, lo1], [la0, la1])
        work |= (xs >= min(x0, x1)) & (xs <= max(x0, x1)) & (ys >= min(y0, y1)) & (ys <= max(y0, y1))
    work &= valid

    px_km2 = abs(tr.a * tr.e) / 1e6
    summary = {
        "aoi_km2": round(valid.sum() * px_km2, 2),
        "ndvi_threshold_otsu": round(float(veg_thr), 3),
        "ferric_threshold": fe_thr,
        "area_km2": {c: round(float((classes == i).sum() * px_km2), 2) for i, c in enumerate(CLASSES)},
        "working_area_pixels": int(work.sum()),
        "ferric_median_working_areas": round(float(np.nanmedian(ferric[work & bare])), 4) if (work & bare).any() else None,
        "ferric_median_bare_outside_working_areas": round(float(np.nanmedian(ferric[bare & ~work])), 4),
        "share_iron_class_in_working_areas": round(float((classes[work] == 1).mean()), 3) if work.any() else None,
        "share_iron_class_rest_of_aoi": round(float((classes[valid & ~work] == 1).mean()), 3),
        "ferric_median_vegetation": round(float(np.nanmedian(ferric[veg])), 4),
        "ferric_vs_ndvi_r": round(float(np.corrcoef(ferric[valid], ndvi[valid])[0, 1]), 3),
    }
    print(json.dumps(summary, indent=2))

    rows_ = []
    for i, c in enumerate(CLASSES):
        m = classes == i
        rows_ += [{"class": c, "wavelength_nm": round(float(w), 1), "mean_iarr": float(iarr[k][m].mean()),
                   "mean_radiance": float(rad[k][m].mean())} for k, w in enumerate(wl) if keep[k]]
    pd.DataFrame(rows_).to_csv(os.path.join(OUT, "class_spectra.csv"), index=False)
    with open(os.path.join(OUT, "summary.json"), "w") as f:
        json.dump(summary, f, indent=2)

    out = profile.copy()
    out.update(count=1, dtype="int16", nodata=-1, compress="lzw")
    with rasterio.open(os.path.join(OUT, "classification.tif"), "w", **out) as dst:
        dst.write(classes, 1)
    out.update(dtype="float32", nodata=np.nan)
    with rasterio.open(os.path.join(OUT, "ferric_band_depth.tif"), "w", **out) as dst:
        dst.write(ferric.astype(np.float32), 1)
    np.savez_compressed(os.path.join(OUT, "indices.npz"), ndvi=ndvi, ferric=ferric, aloh=aloh,
                        classes=classes, valid=valid, work=work)
    print("Saved outputs/summary.json, class_spectra.csv, classification.tif, ferric_band_depth.tif, indices.npz")


if __name__ == "__main__":
    main()
