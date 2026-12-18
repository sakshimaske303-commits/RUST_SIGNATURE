# checks on the main result: random placement of the working areas, and sensitivity to each choice
import json
import os

import numpy as np
import pandas as pd
import rasterio

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (ACTUAL, OUT, SWIR_FIRST, TIF, VEG_PERCENTILE, band_depth, ndvi, otsu, solar_irradiance,
                    working_masks)

import importlib
prep = importlib.import_module("01_prepare")


def destripe(cube, valid, min_px=20):
    """column-wise moment matching, the destriping used in the first version (kept here only as a check)"""
    out = cube.copy()
    cols = np.flatnonzero(valid.sum(axis=0) >= min_px)
    for i in range(cube.shape[0]):
        b = cube[i]
        m, s = b[valid].mean(), b[valid].std()
        for c in cols:
            v = valid[:, c]
            cm, cs = b[v, c].mean(), b[v, c].std()
            if cs > 0:
                out[i, v, c] = (b[v, c] - cm) / cs * s + m
    return out


def run(rho, wl, keep, valid, work, ndvi_thr=None, veg_pct=VEG_PERCENTILE, **win):
    nd = ndvi(rho, wl, keep); nd[~valid] = np.nan
    f = band_depth(rho, wl, keep, **win); f[~valid] = np.nan
    t = otsu(nd[valid]) if ndvi_thr is None else ndvi_thr
    veg = valid & (nd > t); bare = valid & ~veg
    fer = bare & (f > np.nanpercentile(f[veg], veg_pct))
    rest = valid & ~work
    m = bare & np.isfinite(f)
    coef = np.linalg.lstsq(np.c_[np.ones(m.sum()), work[m], nd[m]], f[m], rcond=None)[0]
    return {"bare_km2": round(bare.sum() * 9e-4, 2), "ferric_km2": round(fer.sum() * 9e-4, 2),
            "bare_in": round(bare[work].mean(), 3), "bare_out": round(bare[rest].mean(), 3),
            "ferric_in": round(fer[work].mean(), 3), "ferric_out": round(fer[rest].mean(), 3),
            "ferric_given_bare_in": round(fer[bare & work].mean(), 3), "ferric_given_bare_out": round(fer[bare & rest].mean(), 3),
            "working_area_effect_ndvi_held": round(float(coef[1]), 4)}


def main():
    d = np.load(os.path.join(OUT, "prepared.npz"))
    ix = np.load(os.path.join(OUT, "indices.npz"))
    rho, wl, bands, keep, valid = d["rho"].astype(np.float64), d["wl"], d["bands"], d["keep"], d["valid"]
    classes, work = ix["classes"], ix["work"]
    bare, fer = classes >= 1, classes == 1
    with rasterio.open(TIF) as src:
        tr, crs = src.transform, src.crs

    # 1. random placement: the three rectangles, same sizes, dropped anywhere fully inside the scene
    areas = {k: m & valid for k, m in working_masks(valid.shape, tr, crs).items()}
    shapes = []
    for m in areas.values():
        r, c = np.nonzero(m)
        shapes.append((r.max() - r.min() + 1, c.max() - c.min() + 1))
    rng = np.random.default_rng(20110416)
    H, W = valid.shape
    sims = []
    while len(sims) < 5000:
        m = np.zeros_like(valid)
        ok = True
        for h, w in shapes:
            r0, c0 = rng.integers(0, H - h), rng.integers(0, W - w)
            if not valid[r0:r0 + h, c0:c0 + w].all():
                ok = False
                break
            m[r0:r0 + h, c0:c0 + w] = True
        if ok:
            sims.append((bare[m].mean(), fer[m].mean()))
    sims = np.array(sims)
    random_placement = {}
    for j, (name, obs) in enumerate([("bare", bare[work].mean()), ("ferric_class", fer[work].mean())]):
        random_placement[name] = {"observed": round(float(obs), 3), "random_mean": round(float(sims[:, j].mean()), 3),
                                  "random_95th_percentile": round(float(np.percentile(sims[:, j], 95)), 3),
                                  "p_one_sided": round(float(((sims[:, j] >= obs).sum() + 1) / (len(sims) + 1)), 4)}
    random_placement["draws"] = len(sims)

    # 2. sensitivity of every main number to each choice
    dn, radiance, _, _, fwhm, _ = prep.load_radiance()
    esun = solar_irradiance(wl, fwhm)
    def to_rho(rad, join=True):
        r = rad / esun[:, None, None]
        if join:
            b = list(bands)
            with np.errstate(invalid="ignore", divide="ignore"):
                j = r[[b.index(56), b.index(57)]].mean(axis=0) / r[[b.index(77), b.index(78)]].mean(axis=0)
            j[~valid] = 1.0
            r[bands >= SWIR_FIRST] *= j[None]
        return r
    work_actual = np.zeros(valid.shape, bool)
    for m in working_masks(valid.shape, tr, crs, ACTUAL).values():
        work_actual |= m & valid
    cases = [("Main result", rho, {}),
             ("With column destriping (first version)", to_rho(destripe(radiance, valid)), {}),
             ("No VNIR-SWIR join", to_rho(radiance, join=False), {}),
             ("NDVI threshold 0.15", rho, {"ndvi_thr": 0.15}),
             ("NDVI threshold 0.25", rho, {"ndvi_thr": 0.25}),
             ("Vegetation percentile 90", rho, {"veg_pct": 90}),
             ("Vegetation percentile 99", rho, {"veg_pct": 99}),
             ("Centre window 850-910 nm", rho, {"centre": (850, 910)}),
             ("Left shoulder 725-745 nm", rho, {"left": (725, 745)})]
    rows = [{"case": n, **run(r, wl, keep, valid, work, **kw)} for n, r, kw in cases]
    rows.append({"case": "'Actual work' extents instead of 'Proposals'", **run(rho, wl, keep, valid, work_actual)})
    sens = pd.DataFrame(rows)
    sens.to_csv(os.path.join(OUT, "sensitivity.csv"), index=False)
    print(sens.to_string(index=False))

    # 3. the first version's method (scene-mean IARR, threshold 0), for the record
    mean_rad = np.array([radiance[i][valid].mean() for i in range(len(bands))])
    iarr = radiance / mean_rad[:, None, None]
    nd = ndvi(radiance, wl, keep); nd[~valid] = np.nan
    f = band_depth(iarr, wl, keep, left=(740, 780), centre=(860, 910), right=(990, 1030)); f[~valid] = np.nan
    veg_i = valid & (nd > otsu(nd[valid])); bare_i = valid & ~veg_i
    ref_bare = np.array([radiance[i][bare_i].mean() for i in range(len(bands))])
    f_b = band_depth(radiance / ref_bare[:, None, None], wl, keep, left=(740, 780), centre=(860, 910), right=(990, 1030)); f_b[~valid] = np.nan
    first_version = {
        "share_bare_ground_passing_threshold_0": round(float((f[bare_i] > 0).mean()), 3),
        "share_passing_if_reference_is_bare_mean": round(float((f_b[bare_i] > 0).mean()), 3),
        "passing_given_bare_in_vs_out_bare_reference": [round(float((f_b[bare_i & work] > 0).mean()), 3),
                                                        round(float((f_b[bare_i & ~work] > 0).mean()), 3)],
    }
    out = {"random_placement": random_placement, "first_version_method": first_version}
    print(json.dumps(out, indent=2))
    with open(os.path.join(OUT, "checks.json"), "w") as fh:
        json.dump(out, fh, indent=2)
    print("Saved outputs/checks.json, outputs/sensitivity.csv")


if __name__ == "__main__":
    main()
