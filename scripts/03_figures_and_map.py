# figures, poster, interactive map and plots from the outputs of 01, 02 and 04
import json
import os

import folium
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import rasterio
import matplotlib.patheffects as pe
from matplotlib.colors import ListedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle
from rasterio.warp import transform, transform_bounds

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import CENTRE, CLASSES, LEFT, OUT, RIGHT, TIF, WORKINGS

COLOURS = ["#3A7D44", "#B5541F", "#D9C9A8"]
LINE_COLOURS = ["#3A7D44", "#B5541F", "#9C8460"]  # the pale class gets a darker line
BOX = "#00D5FF"
CREDIT = "EO-1 Hyperion, 16 Apr 2011 (USGS, via Google Earth Engine) · UTM 45N · working areas: IBM inspection report, 16 Jul 2024"
plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "legend.fontsize": 8})


def working_boxes(tr, crs):
    """working-area rectangles in pixel coordinates (col0, row0, width, height)"""
    boxes = {}
    inv = ~tr
    for name, (la0, la1, lo0, lo1) in WORKINGS.items():
        xs, ys = transform("EPSG:4326", crs, [lo0, lo1, lo0, lo1], [la0, la0, la1, la1])
        cols, rows = zip(*[inv * (x, y) for x, y in zip(xs, ys)])
        boxes[name] = (min(cols), min(rows), max(cols) - min(cols), max(rows) - min(rows))
    return boxes


def add_boxes(ax, boxes, labels=True):
    for name, (c, r, w, h) in boxes.items():
        ax.add_patch(Rectangle((c - 0.5, r - 0.5), w, h, fill=False, ec=BOX, lw=1.6, ls="--"))
        if labels:
            ax.text(c + w / 2, r - 2, name, color="white", ha="center", va="bottom", fontsize=7, weight="bold",
                    path_effects=[pe.withStroke(linewidth=2, foreground="black")])


def add_furniture(ax, shape, px_m=30, colour="white"):
    """1 km scale bar and north arrow (the grid is UTM, so north is up)"""
    h, w = shape
    n = 1000 / px_m
    x0, y0 = w * 0.05, h * 0.95
    ax.plot([x0, x0 + n], [y0, y0], color=colour, lw=2.5, solid_capstyle="butt")
    ax.text(x0 + n / 2, y0 - h * 0.015, "1 km", color=colour, ha="center", va="bottom", fontsize=7, weight="bold")
    ax.annotate("N", xy=(w * 0.93, h * 0.05), xytext=(w * 0.93, h * 0.14), color=colour, ha="center", va="center",
                fontsize=8, weight="bold", arrowprops=dict(arrowstyle="-|>", color=colour, lw=1.2))


def mark_atmosphere(ax):
    """name the atmospheric absorptions that are not removed in apparent reflectance"""
    for x, lab in [(762, "O$_2$"), (820, "H$_2$O"), (940, "H$_2$O")]:
        ax.text(x, 0.97, lab, transform=ax.get_xaxis_transform(), ha="center", va="top", fontsize=7, color="#555555")


def spectrum_segments(s, ycol):
    """break the line at removed bands and at the VNIR/SWIR detector join"""
    s = s.sort_values("wavelength_nm")
    seg = ((s["wavelength_nm"].diff() > 15) | ((s["band"] >= 77) & (s["band"].shift() <= 57))).cumsum()
    return [(g["wavelength_nm"].values, g[ycol].values) for _, g in s.groupby(seg)]


def continuum_removed(s):
    s = s.sort_values("wavelength_nm")
    w, y = s["wavelength_nm"].values, s["mean_apparent_reflectance"].values
    l = y[(w >= LEFT[0]) & (w <= LEFT[1])].mean(); wl_l = w[(w >= LEFT[0]) & (w <= LEFT[1])].mean()
    r = y[(w >= RIGHT[0]) & (w <= RIGHT[1])].mean(); wl_r = w[(w >= RIGHT[0]) & (w <= RIGHT[1])].mean()
    sel = (w >= 700) & (w <= 1060)
    cont = l + (w - wl_l) / (wl_r - wl_l) * (r - l)
    out = s[sel].copy()
    out["continuum_removed"] = (y / cont)[sel]
    return out


def main():
    ix = np.load(os.path.join(OUT, "indices.npz"))
    with open(os.path.join(OUT, "summary.json")) as f:
        S = json.load(f)
    with open(os.path.join(OUT, "checks.json")) as f:
        K = json.load(f)
    spectra = pd.read_csv(os.path.join(OUT, "class_spectra.csv"))
    rgb = plt.imread(os.path.join(OUT, "true_colour.png"))[..., :3]
    classes, ferric, ndvi, valid = ix["classes"], ix["ferric"], ix["ndvi"], ix["valid"]
    with rasterio.open(TIF) as src:
        tr, crs, (h, w) = src.transform, src.crs, (src.height, src.width)
    boxes = working_boxes(tr, crs)
    cmap = ListedColormap(COLOURS)
    cls_masked = np.ma.masked_less(classes, 0)
    legend = [Patch(color=c, label=n) for c, n in zip(COLOURS, CLASSES)]
    legend.append(Line2D([], [], color=BOX, ls="--", lw=1.6, label="Mine working areas (IBM, 2024)"))
    lo, hi = np.nanpercentile(ferric[valid], [2, 98])

    # 1. classification map (opaque, so the colours match the legend)
    fig, ax = plt.subplots(figsize=(7, 7.4))
    ax.imshow(np.where(valid[..., None], 0.15, 1.0) * np.ones(3))
    ax.imshow(cls_masked, cmap=cmap, vmin=0, vmax=2, interpolation="nearest")
    add_boxes(ax, boxes); add_furniture(ax, (h, w), colour="black")
    ax.set_title("Noamundi, 16 Apr 2011: surface classes from Hyperion")
    ax.legend(handles=legend, loc="lower right", fontsize=7, framealpha=0.95)
    ax.axis("off")
    fig.text(0.01, 0.01, CREDIT, fontsize=6, color="#555555")
    fig.tight_layout(rect=[0, 0.02, 1, 1])
    fig.savefig(os.path.join(OUT, "classification_map.png"), dpi=170); plt.close(fig)

    # 2. ferric band depth
    fig, ax = plt.subplots(figsize=(7.4, 7.4))
    im = ax.imshow(ferric, cmap="YlOrBr", vmin=lo, vmax=hi)
    add_boxes(ax, boxes); add_furniture(ax, (h, w), colour="black")
    fig.colorbar(im, ax=ax, shrink=0.75, label="Band depth near 880 nm (1 − centre / continuum)")
    ax.set_title("Depth of the absorption near 880 nm, apparent reflectance")
    ax.axis("off")
    fig.text(0.01, 0.01, CREDIT, fontsize=6, color="#555555")
    fig.tight_layout(rect=[0, 0.02, 1, 1])
    fig.savefig(os.path.join(OUT, "ferric_depth_map.png"), dpi=170); plt.close(fig)

    # 3. class mean spectra: full range, and continuum-removed around the feature
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.2), gridspec_kw={"width_ratios": [1.6, 1]})
    for c, col in zip(CLASSES, LINE_COLOURS):
        s = spectra[spectra["class"] == c]
        for i, (x, y) in enumerate(spectrum_segments(s, "mean_apparent_reflectance")):
            a1.plot(x, y, color=col, lw=1.8, label=c if i == 0 else None)
        cr = continuum_removed(s)
        for i, (x, y) in enumerate(spectrum_segments(cr, "continuum_removed")):
            a2.plot(x, y, color=col, lw=1.8, marker="o", ms=2.5)
    for ax_ in (a1, a2):
        for (x0, x1) in (LEFT, CENTRE, RIGHT):
            ax_.axvspan(x0, x1, color="grey", alpha=0.15 if (x0, x1) == CENTRE else 0.07, lw=0)
        ax_.grid(alpha=0.3)
    a1.set(xlabel="Wavelength (nm)", ylabel="Apparent reflectance (relative units)",
           title="Mean spectrum of each class (absorption bands removed)")
    a1.legend(fontsize=7, loc="upper right")
    a2.axhline(1, color="black", lw=0.6, ls=":")
    a2.set(xlabel="Wavelength (nm)", ylabel="Continuum-removed", xlim=(700, 1060),
           title="Around the feature: shaded = shoulders and centre")
    mark_atmosphere(a2)
    # colours as in the left panel's legend
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "class_spectra.png"), dpi=170); plt.close(fig)

    # 4. poster
    rp = K["random_placement"]
    fig = plt.figure(figsize=(16, 10.4))
    gs = fig.add_gridspec(2, 3, height_ratios=[1.25, 1], hspace=0.28)
    a = fig.add_subplot(gs[0, 0]); a.imshow(rgb); add_boxes(a, boxes); add_furniture(a, (h, w))
    a.set_title("True colour (apparent reflectance, one stretch)"); a.axis("off")
    b = fig.add_subplot(gs[0, 1]); b.imshow(ferric, cmap="YlOrBr", vmin=lo, vmax=hi); add_boxes(b, boxes, False)
    b.set_title("Band depth near 880 nm"); b.axis("off")
    c = fig.add_subplot(gs[0, 2]); c.imshow(np.where(valid[..., None], 0.15, 1.0) * np.ones(3))
    c.imshow(cls_masked, cmap=cmap, vmin=0, vmax=2, interpolation="nearest")
    add_boxes(c, boxes, False); c.set_title("Surface classes"); c.axis("off")
    d = fig.add_subplot(gs[1, :2])
    for cl, col in zip(CLASSES, LINE_COLOURS):
        cr = continuum_removed(spectra[spectra["class"] == cl])
        for i, (x, y) in enumerate(spectrum_segments(cr, "continuum_removed")):
            d.plot(x, y, color=col, lw=2, marker="o", ms=3, label=cl if i == 0 else None)
    for (x0, x1) in (LEFT, CENTRE, RIGHT):
        d.axvspan(x0, x1, color="grey", alpha=0.15 if (x0, x1) == CENTRE else 0.07, lw=0)
    d.axhline(1, color="black", lw=0.6, ls=":"); mark_atmosphere(d)
    d.set_title("Continuum-removed spectra. O$_2$ and H$_2$O dips are atmospheric (no atmospheric correction)", fontsize=10)
    d.set(xlabel="Wavelength (nm)", ylabel="Continuum-removed apparent reflectance", xlim=(700, 1060))
    d.legend(fontsize=9, loc="lower left"); d.grid(alpha=0.3)
    e = fig.add_subplot(gs[1, 2]); e.axis("off")
    A = S["area_km2"]
    txt = (f"Area analysed: {S['aoi_km2']} km²\n"
           f"  vegetation {A[CLASSES[0]]} km², bare {S['bare_km2']} km²\n"
           f"  bare with the 880 nm dip {A[CLASSES[1]]} km²\n\n"
           f"Band depth, median\n  vegetation {abs(S['ferric_median_vegetation']):.3f}, bare {S['ferric_median_bare']:.3f}\n\n"
           f"Inside the working areas vs the rest\n"
           f"  bare ground       {S['share_bare_in_working_areas']:.0%} vs {S['share_bare_rest_of_aoi']:.0%}\n"
           f"  random placement  p = {rp['bare']['p_one_sided']}\n"
           f"  bare with dip     {S['share_ferric_given_bare_in_working_areas']:.0%} vs "
           f"{S['share_ferric_given_bare_rest_of_aoi']:.0%} of bare\n"
           f"  NDVI held fixed   no deeper ({S['within_bare_working_area_effect_ndvi_held']:+.3f})")
    e.text(0, 1, txt, va="top", fontsize=10.5, family="monospace")
    fig.legend(handles=legend, loc="lower right", fontsize=9, ncol=2, bbox_to_anchor=(0.99, 0.03))
    fig.text(0.01, 0.01, CREDIT + " · 1 km bar and north arrow on the first map", fontsize=8, color="#555555")
    fig.suptitle("Rust Signature: the Noamundi mine footprint and its 880 nm absorption, EO-1 Hyperion (16 April 2011)",
                 fontsize=16, weight="bold")
    fig.subplots_adjust(left=0.04, right=0.98, top=0.92, bottom=0.12)
    fig.savefig(os.path.join(OUT, "rust_signature_poster.png"), dpi=130); plt.close(fig)

    # 5. interactive map
    west, south, east, north = transform_bounds(crs, "EPSG:4326", *rasterio.transform.array_bounds(h, w, tr))
    m = folium.Map(location=[(south + north) / 2, (west + east) / 2], zoom_start=14, tiles=None)
    folium.TileLayer("OpenStreetMap", name="Map").add_to(m)
    folium.TileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
                     attr="Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community",
                     name="Esri World Imagery (recent, date varies)").add_to(m)
    rgba = np.zeros((h, w, 4))
    for i, col in enumerate(COLOURS):
        rgba[classes == i] = matplotlib.colors.to_rgba(col, 0.75)
    folium.raster_layers.ImageOverlay(rgba, bounds=[[south, west], [north, east]], name="Surface classes, 16 Apr 2011",
                                      mercator_project=True).add_to(m)
    fl = matplotlib.colormaps["YlOrBr"]((np.clip((ferric - lo) / (hi - lo), 0, 1)))
    fl[~valid] = 0
    folium.raster_layers.ImageOverlay(fl, bounds=[[south, west], [north, east]], name="Band depth near 880 nm",
                                      opacity=0.75, show=False, mercator_project=True).add_to(m)
    for name, (la0, la1, lo0, lo1) in WORKINGS.items():
        folium.Rectangle([[la0, lo0], [la1, lo1]], color=BOX, weight=2, dash_array="6", fill=False,
                         tooltip=f"{name} (working area, IBM inspection report of 16 Jul 2024)").add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)
    rows = "".join(f'<div><span style="background:{c};width:12px;height:12px;display:inline-block;margin-right:6px"></span>{n}</div>'
                   for c, n in zip(COLOURS, CLASSES))
    m.get_root().html.add_child(folium.Element(
        f'<div style="position:fixed;bottom:24px;left:12px;z-index:9999;background:white;padding:8px 10px;'
        f'font:12px sans-serif;border-radius:4px;box-shadow:0 1px 4px #0004"><b>Classes: 16 Apr 2011</b>{rows}'
        f'<div><span style="color:{BOX};font-weight:bold">- - -</span> mine working areas (2024)</div>'
        f'<div style="color:#555">Basemap imagery is recent, not 2011</div></div>'))
    m.save(os.path.join(OUT, "noamundi_classification_map.html"))

    # 6. interactive plots
    fig_s = go.Figure()
    for c, col in zip(CLASSES, LINE_COLOURS):
        s = spectra[spectra["class"] == c]
        xs, ys = [], []
        for x, y in spectrum_segments(s, "mean_apparent_reflectance"):
            xs += list(x) + [None]; ys += list(y) + [None]
        fig_s.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name=c, line=dict(color=col), connectgaps=False))
    fig_s.update_layout(title="Mean spectrum of each class (gaps = removed bands and the VNIR/SWIR join)",
                        xaxis_title="Wavelength (nm)", yaxis_title="Apparent reflectance (relative units)")
    fig_s.write_html(os.path.join(OUT, "spectral_signature.html"), include_plotlyjs="cdn")
    rng = np.random.default_rng(0)
    idx = np.flatnonzero(valid.ravel())
    idx = rng.choice(idx, min(5000, len(idx)), replace=False)
    sc = pd.DataFrame({"NDVI": ndvi.ravel()[idx], "Band depth near 880 nm": ferric.ravel()[idx],
                       "class": [CLASSES[k] for k in classes.ravel()[idx]],
                       "in working area": ix["work"].ravel()[idx]})
    px.scatter(sc, x="NDVI", y="Band depth near 880 nm", color="class", symbol="in working area", opacity=0.6,
               color_discrete_sequence=COLOURS, category_orders={"class": CLASSES},
               title="NDVI against band depth (5,000 random pixels). The classes split along NDVI because vegetation is set first").write_html(
        os.path.join(OUT, "index_scatter.html"), include_plotlyjs="cdn")
    ar = pd.DataFrame({"class": CLASSES, "area_km2": [S["area_km2"][c] for c in CLASSES]})
    px.bar(ar, x="class", y="area_km2", color="class", color_discrete_sequence=COLOURS, text="area_km2",
           labels={"area_km2": "Area (km²)", "class": ""}, title="Area of each class").write_html(
        os.path.join(OUT, "class_area.html"), include_plotlyjs="cdn")
    print("Saved classification_map.png, ferric_depth_map.png, class_spectra.png, rust_signature_poster.png,")
    print("      noamundi_classification_map.html, spectral_signature.html, index_scatter.html, class_area.html")


if __name__ == "__main__":
    main()
