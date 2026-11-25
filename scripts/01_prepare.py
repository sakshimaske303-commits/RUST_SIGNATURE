# load the Hyperion export, apply the GEE scale factors, drop bad bands, and build relative reflectance (IARR)
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIF = os.path.join(BASE, "Noamundi_Hyperion_16Apr2011_mine.tif")
OUT = os.path.join(BASE, "outputs")
os.makedirs(OUT, exist_ok=True)

# GEE EO1/HYPERION: radiance = DN / 40 (VNIR B008-B057), DN / 80 (SWIR B077-B224)
VNIR_LAST, SWIR_FIRST = 57, 77
WATER_VAPOUR = [(1115, 1145), (1340, 1470), (1790, 1970), (1995, 2020)]  # water vapour and CO2
SWIR_OVERLAP_END = 935  # B077-B079 repeat the end of the VNIR range


def wavelength(b):
    return 355.59 + (b - 1) * 10.0184 if b <= 70 else 852.44 + (b - 71) * 10.0862


def destripe(cube, valid, min_px=20):
    """Hyperion's pushbroom detectors leave vertical stripes; match each column's mean and spread to the band's"""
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


def main():
    if not os.path.exists(TIF):
        sys.exit(f"Missing {TIF}; it comes from scripts/00_gee_export.js in the Earth Engine Code Editor")
    with rasterio.open(TIF) as src:
        dn = src.read().astype(np.float64)
        bands = np.array([int(d[1:]) for d in src.descriptions])
        profile = src.profile
    wl = np.array([wavelength(b) for b in bands])
    valid = (dn > 0).mean(axis=0) > 0.9  # outside the scene footprint every band is 0
    radiance = dn / np.where(bands <= VNIR_LAST, 40.0, 80.0)[:, None, None]
    radiance = destripe(radiance, valid)

    mean_rad = np.array([radiance[i][valid].mean() for i in range(len(bands))])
    keep = (wl < 2400) & ~((bands >= SWIR_FIRST) & (wl <= SWIR_OVERLAP_END))
    for lo, hi in WATER_VAPOUR:
        keep &= ~((wl >= lo) & (wl <= hi))
    zero_share = np.array([(dn[i][valid] <= 0).mean() for i in range(len(bands))])
    keep &= (mean_rad > 0.5) & (zero_share < 0.01)  # dead, empty or dropout-prone bands

    iarr = radiance / mean_rad[:, None, None]  # internal average relative reflectance
    print(f"Pixels in AOI: {valid.sum()} ({valid.sum() * 900 / 1e6:.2f} km2) | bands: {len(bands)}, kept {keep.sum()}")

    fig, ax = plt.subplots(figsize=(10, 4))
    for sel, lab, col in [(bands <= VNIR_LAST, "VNIR", "#307B8E"), (bands >= SWIR_FIRST, "SWIR", "#B5541F")]:
        ax.plot(wl[sel], mean_rad[sel], ".-", ms=3, color=col, label=lab)
    ax.scatter(wl[~keep], mean_rad[~keep], s=14, color="black", zorder=5, label="dropped")
    ax.set(xlabel="Wavelength (nm)", ylabel="Mean radiance (W m$^{-2}$ sr$^{-1}$ µm$^{-1}$)",
           title="Noamundi, Hyperion 16 Apr 2011: scene-mean radiance and dropped bands")
    ax.legend(); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "band_qa.png"), dpi=150); plt.close(fig)

    def stretch(b):
        x = radiance[np.argmin(np.abs(wl - b))]
        lo, hi = np.percentile(x[valid], [2, 98])
        return np.clip((x - lo) / (hi - lo), 0, 1)
    rgb = np.dstack([stretch(650), stretch(550), stretch(460)])
    rgb[~valid] = 0
    plt.imsave(os.path.join(OUT, "true_colour.png"), rgb)

    np.savez_compressed(os.path.join(OUT, "prepared.npz"), radiance=radiance.astype(np.float32),
                        iarr=iarr.astype(np.float32), wl=wl, bands=bands, keep=keep, valid=valid)
    print("Saved outputs/band_qa.png, outputs/true_colour.png, outputs/prepared.npz")


if __name__ == "__main__":
    main()
