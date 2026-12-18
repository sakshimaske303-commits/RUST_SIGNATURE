# shared settings and helpers for the Rust Signature scripts
import os

import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIF = os.path.join(BASE, "Noamundi_Hyperion_16Apr2011_mine.tif")
OUT = os.path.join(BASE, "outputs")
os.makedirs(OUT, exist_ok=True)

# Band centres and widths as listed in the Earth Engine catalogue for EO1/HYPERION
BANDS_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hyperion_bands.csv")

# Working areas from the Indian Bureau of Mines MCDR inspection report of Noamundi Iron Mine,
# inspection of 16 July 2024 (Ranchi Regional Office), Section 2.0, item 2a.
# Extents as (lat min, lat max, lon min, lon max), converted from degrees-minutes-seconds.
# PROPOSED is the "Proposals" column (used for every main result), ACTUAL the "Actual work" column.
def _dms(d, m, s):
    return d + m / 60 + s / 3600

PROPOSED = {
    "Hill 3&4": (_dms(22, 8, 23.63), _dms(22, 8, 42.80), _dms(85, 30, 0.34), _dms(85, 30, 13.05)),
    "Hill 5&6": (_dms(22, 7, 14.67), _dms(22, 7, 39.31), _dms(85, 29, 14.76), _dms(85, 29, 52.40)),
    "Western Pit": (_dms(22, 8, 18.79), _dms(22, 8, 38.10), _dms(85, 29, 15.16), _dms(85, 29, 35.26)),
}
ACTUAL = {
    "Hill 3&4": (_dms(22, 8, 23.80), _dms(22, 8, 42.77), _dms(85, 30, 0.58), _dms(85, 30, 12.94)),
    "Hill 5&6": (_dms(22, 7, 29.93), _dms(22, 7, 39.15), _dms(85, 29, 23.29), _dms(85, 29, 35.79)),
    "Western Pit": (_dms(22, 8, 18.79), _dms(22, 8, 37.87), _dms(85, 29, 15.16), _dms(85, 29, 35.13)),
}
WORKINGS = PROPOSED

# Spectral windows (nm) for the ferric-iron band depth. My own choice: the centre covers the
# hematite and goethite crystal-field band, the left shoulder sits below the O2-A band at 762 nm,
# and the right shoulder sits past the strongest part of the 940 nm water-vapour band.
LEFT, CENTRE, RIGHT = (738, 756), (860, 900), (988, 1028)
RED, NIR = (640, 680), (820, 880)
ABSORPTION = [(1115, 1145), (1340, 1470), (1790, 1970), (1995, 2020)]  # water vapour and CO2
VNIR_LAST, SWIR_FIRST = 57, 77
VEG_PERCENTILE = 95  # ground that cannot hold the feature (vegetation) sets the threshold
CLASSES = ["Vegetation", "Bare ground with ferric-type absorption", "Bare ground without clear absorption"]


def band_table():
    bt = pd.read_csv(BANDS_CSV)
    bt["b"] = bt["band"].str[1:].astype(int)
    return bt.set_index("b")


def solar_irradiance(wl, fwhm):
    """extraterrestrial solar irradiance (ASTM G173-03) averaged over a Gaussian band response"""
    import pvlib
    ref = pvlib.spectrum.get_reference_spectra(standard="ASTM G173-03")
    lam, etr = ref.index.values.astype(float), ref["extraterrestrial"].values
    out = []
    for c, f in zip(wl, fwhm):
        w = np.exp(-0.5 * ((lam - c) / (f / 2.3548)) ** 2)
        out.append(np.trapezoid(w * etr, lam) / np.trapezoid(w, lam))
    return np.array(out)


def window_mean(cube, wl, keep, lo, hi):
    sel = keep & (wl >= lo) & (wl <= hi)
    return cube[sel].mean(axis=0), wl[sel].mean()


def band_depth(cube, wl, keep, left=LEFT, centre=CENTRE, right=RIGHT):
    l, wl_l = window_mean(cube, wl, keep, *left)
    c, wl_c = window_mean(cube, wl, keep, *centre)
    r, wl_r = window_mean(cube, wl, keep, *right)
    continuum = l + (wl_c - wl_l) / (wl_r - wl_l) * (r - l)
    with np.errstate(invalid="ignore", divide="ignore"):
        return 1 - c / continuum


def ndvi(cube, wl, keep):
    red, _ = window_mean(cube, wl, keep, *RED)
    nir, _ = window_mean(cube, wl, keep, *NIR)
    with np.errstate(invalid="ignore", divide="ignore"):
        return (nir - red) / (nir + red)


def otsu(x):
    hist, edges = np.histogram(x, bins=256)
    mids = (edges[:-1] + edges[1:]) / 2
    w0 = np.cumsum(hist); w1 = w0[-1] - w0
    m0 = np.cumsum(hist * mids) / np.maximum(w0, 1)
    m1 = (np.sum(hist * mids) - np.cumsum(hist * mids)) / np.maximum(w1, 1)
    return mids[np.argmax(w0 * w1 * (m0 - m1) ** 2)]


def working_masks(shape, tr, crs, areas=None):
    """one boolean mask per working area, by pixel centre"""
    from rasterio.warp import transform
    rows, cols = np.indices(shape)
    xs, ys = tr * (cols + 0.5, rows + 0.5)
    out = {}
    for name, (la0, la1, lo0, lo1) in (areas or WORKINGS).items():
        (x0, x1), (y0, y1) = transform("EPSG:4326", crs, [lo0, lo1], [la0, la1])
        out[name] = (xs >= min(x0, x1)) & (xs <= max(x0, x1)) & (ys >= min(y0, y1)) & (ys <= max(y0, y1))
    return out
