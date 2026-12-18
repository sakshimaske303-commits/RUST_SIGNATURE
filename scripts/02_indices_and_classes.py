# NDVI, ferric-iron band depth, a 3-class surface map, and the comparison with the mine's working areas
import json
import os

import numpy as np
import pandas as pd
import rasterio

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CLASSES, OUT, TIF, VEG_PERCENTILE, band_depth, ndvi, otsu, working_masks


def main():
    d = np.load(os.path.join(OUT, "prepared.npz"))
    rho, wl, keep, valid = d["rho"].astype(np.float64), d["wl"], d["keep"], d["valid"]

    nd = ndvi(rho, wl, keep)
    ferric = band_depth(rho, wl, keep)
    nd[~valid] = np.nan
    ferric[~valid] = np.nan

    veg_thr = otsu(nd[valid])
    veg = valid & (nd > veg_thr)
    bare = valid & ~veg
    fe_thr = float(np.nanpercentile(ferric[veg], VEG_PERCENTILE))
    fer = bare & (ferric > fe_thr)
    classes = np.full(valid.shape, -1, np.int16)
    classes[veg] = 0
    classes[fer] = 1
    classes[bare & ~fer] = 2

    with rasterio.open(TIF) as src:
        profile, tr, crs = src.profile, src.transform, src.crs
    areas = {k: m & valid for k, m in working_masks(valid.shape, tr, crs).items()}
    work = np.zeros(valid.shape, bool)
    for m in areas.values():
        work |= m
    rest = valid & ~work

    # within bare ground, does a working area add depth once vegetation (NDVI) is held fixed?
    m = bare & np.isfinite(ferric)
    X = np.c_[np.ones(m.sum()), work[m], nd[m]]
    coef = np.linalg.lstsq(X, ferric[m], rcond=None)[0]

    px_km2 = abs(tr.a * tr.e) / 1e6
    r4 = lambda x: round(float(x), 4)
    r3 = lambda x: round(float(x), 3)
    summary = {
        "aoi_km2": round(valid.sum() * px_km2, 2),
        "bands_kept": int(keep.sum()),
        "ndvi_threshold_otsu": r3(veg_thr),
        "ferric_threshold_vegetation_p95": r4(fe_thr),
        "area_km2": {c: round(float((classes == i).sum() * px_km2), 2) for i, c in enumerate(CLASSES)},
        "bare_km2": round(bare.sum() * px_km2, 2),
        "working_area_pixels": int(work.sum()),
        "working_area_pixels_each": {k: int(v.sum()) for k, v in areas.items()},
        "share_bare_in_working_areas": r3(bare[work].mean()),
        "share_bare_rest_of_aoi": r3(bare[rest].mean()),
        "share_ferric_class_in_working_areas": r3(fer[work].mean()),
        "share_ferric_class_rest_of_aoi": r3(fer[rest].mean()),
        "share_ferric_given_bare_in_working_areas": r3(fer[bare & work].mean()),
        "share_ferric_given_bare_rest_of_aoi": r3(fer[bare & rest].mean()),
        "ferric_median_vegetation": r4(np.nanmedian(ferric[veg])),
        "ferric_median_bare": r4(np.nanmedian(ferric[bare])),
        "ferric_median_bare_working_areas": r4(np.nanmedian(ferric[bare & work])),
        "ferric_median_bare_rest_of_aoi": r4(np.nanmedian(ferric[bare & rest])),
        "within_bare_working_area_effect_ndvi_held": r4(coef[1]),
        "within_bare_ndvi_slope": r4(coef[2]),
        "ferric_vs_ndvi_r_bare": r3(np.corrcoef(ferric[m], nd[m])[0, 1]),
        "per_area": {k: {"share_bare": r3(bare[v].mean()), "share_ferric_class": r3(fer[v].mean())} for k, v in areas.items()},
        "median_swir_join_factor": r3(np.median(d["join"][valid])),
    }
    print(json.dumps(summary, indent=2))
    with open(os.path.join(OUT, "summary.json"), "w") as f:
        json.dump(summary, f, indent=2)

    rows = []
    for i, c in enumerate(CLASSES):
        mk = classes == i
        rows += [{"class": c, "band": int(b), "wavelength_nm": round(float(w), 2), "mean_apparent_reflectance": float(rho[k][mk].mean())}
                 for k, (b, w) in enumerate(zip(d["bands"], wl)) if keep[k]]
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "class_spectra.csv"), index=False, float_format="%.6f")

    out = profile.copy()
    out.update(count=1, dtype="int16", nodata=-1, compress="lzw")
    with rasterio.open(os.path.join(OUT, "classification.tif"), "w", **out) as dst:
        dst.write(classes, 1)
    out.update(dtype="float32", nodata=np.nan)
    with rasterio.open(os.path.join(OUT, "ferric_band_depth.tif"), "w", **out) as dst:
        dst.write(ferric.astype(np.float32), 1)
    np.savez_compressed(os.path.join(OUT, "indices.npz"), ndvi=nd, ferric=ferric, classes=classes, valid=valid, work=work)
    print("Saved outputs/summary.json, class_spectra.csv, classification.tif, ferric_band_depth.tif, indices.npz")


if __name__ == "__main__":
    main()
