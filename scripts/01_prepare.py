# load the Hyperion export, convert to radiance and apparent reflectance, drop bad bands, join VNIR and SWIR
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ABSORPTION, OUT, SWIR_FIRST, TIF, VNIR_LAST, band_table, solar_irradiance


def load_radiance():
    with rasterio.open(TIF) as src:
        dn = src.read().astype(np.float64)
        bands = np.array([int(d[1:]) for d in src.descriptions])
    bt = band_table().loc[bands]
    valid = (dn > 0).mean(axis=0) > 0.9  # outside the scene footprint every band is 0
    # GEE EO1/HYPERION: radiance = DN / 40 (VNIR B008-B057), DN / 80 (SWIR B077-B224), W m-2 sr-1 um-1
    radiance = dn / np.where(bands <= VNIR_LAST, 40.0, 80.0)[:, None, None]
    return dn, radiance, bands, bt["wavelength_nm"].values, bt["fwhm_nm"].values, valid


def screen_bands(dn, radiance, bands, wl, valid):
    mean_rad = np.array([radiance[i][valid].mean() for i in range(len(bands))])
    keep = (wl < 2400) & ~((bands >= SWIR_FIRST) & (wl <= 935))  # B077-B079 repeat the end of the VNIR range
    for lo, hi in ABSORPTION:
        keep &= ~((wl >= lo) & (wl <= hi))
    zero_share = np.array([(dn[i][valid] <= 0).mean() for i in range(len(bands))])
    keep &= (mean_rad > 0.5) & (zero_share < 0.01)  # dead, empty or dropout-prone bands
    return keep, mean_rad


def main():
    if not os.path.exists(TIF):
        sys.exit(f"Missing {TIF}; it comes from scripts/00_gee_export.js in the Earth Engine Code Editor")
    dn, radiance, bands, wl, fwhm, valid = load_radiance()
    keep, mean_rad = screen_bands(dn, radiance, bands, wl, valid)
    esun = solar_irradiance(wl, fwhm)
    # apparent reflectance up to one constant: radiance / solar irradiance. The constant (pi d^2 / cos of the
    # solar zenith angle) is the same in every band, so it cancels in NDVI and in the band depth.
    rho = radiance / esun[:, None, None]
    # VNIR and SWIR are two detectors. Bring SWIR onto VNIR pixel by pixel, using the overlap
    # B056-B057 (915, 925 nm) against B077-B078 (912, 923 nm).
    b = list(bands)
    with np.errstate(invalid="ignore", divide="ignore"):
        join = rho[[b.index(56), b.index(57)]].mean(axis=0) / rho[[b.index(77), b.index(78)]].mean(axis=0)
    join[~valid] = 1.0
    rho[bands >= SWIR_FIRST] *= join[None]
    print(f"Pixels in AOI: {valid.sum()} ({valid.sum() * 900 / 1e6:.2f} km2) | bands: {len(bands)}, kept {keep.sum()} "
          f"| median SWIR-to-VNIR join factor {np.median(join[valid]):.3f}")

    fig, ax = plt.subplots(figsize=(10, 4))
    for sel, lab, col in [(bands <= VNIR_LAST, "VNIR", "#307B8E"), (bands >= SWIR_FIRST, "SWIR", "#B5541F")]:
        ax.plot(wl[sel], mean_rad[sel], ".-", ms=3, color=col, label=lab)
    ax.scatter(wl[~keep], mean_rad[~keep], s=14, color="black", zorder=5, label="dropped")
    ax.set(xlabel="Wavelength (nm)", ylabel="Mean radiance (W m$^{-2}$ sr$^{-1}$ µm$^{-1}$)",
           title="Noamundi, Hyperion 16 Apr 2011: scene-mean radiance and dropped bands")
    ax.legend(); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "band_qa.png"), dpi=150); plt.close(fig)

    # true colour from apparent reflectance, one common stretch for all three bands so colours stay natural
    rgb = np.dstack([rho[np.argmin(np.abs(wl - t))] for t in (650, 550, 460)])
    rgb = rgb - np.array([np.percentile(rgb[..., k][valid], 0.5) for k in range(3)])  # dark-object haze offset, display only
    lo, hi = np.percentile(rgb[valid], [2, 98])
    rgb = np.clip((rgb - lo) / (hi - lo), 0, 1) ** 0.8
    rgb[~valid] = 0
    plt.imsave(os.path.join(OUT, "true_colour.png"), rgb)

    np.savez_compressed(os.path.join(OUT, "prepared.npz"), rho=rho.astype(np.float32), wl=wl, bands=bands,
                        keep=keep, valid=valid, join=join.astype(np.float32))
    print("Saved outputs/band_qa.png, outputs/true_colour.png, outputs/prepared.npz")


if __name__ == "__main__":
    main()
