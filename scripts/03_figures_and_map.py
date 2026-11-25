# figures, poster, interactive map and plots from the outputs of 01 and 02
import json
import os

import folium
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.express as px
import rasterio
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch, Rectangle
from rasterio.warp import transform, transform_bounds

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIF = os.path.join(BASE, "Noamundi_Hyperion_16Apr2011_mine.tif")
OUT = os.path.join(BASE, "outputs")
CLASSES = ["Vegetation", "Bare ground with iron-oxide absorption", "Bare ground without clear iron-oxide absorption"]
COLOURS = ["#3A7D44", "#B5541F", "#D9C9A8"]
WORKINGS = {
    "Hill 3&4": (22.139897, 22.145222, 85.500094, 85.503625),
    "Hill 5&6": (22.120742, 22.127586, 85.487433, 85.497889),
    "Western Pit": (22.138553, 22.143917, 85.487544, 85.493128),
}


def working_boxes(tr, crs):
    """working-area rectangles in pixel coordinates (col0, row0, width, height)"""
    boxes = {}
    inv = ~tr
    for name, (la0, la1, lo0, lo1) in WORKINGS.items():
        xs, ys = transform("EPSG:4326", crs, [lo0, lo1, lo0, lo1], [la0, la0, la1, la1])
        cols, rows = zip(*[inv * (x, y) for x, y in zip(xs, ys)])
        boxes[name] = (min(cols), min(rows), max(cols) - min(cols), max(rows) - min(rows))
    return boxes


def add_boxes(ax, boxes):
    for name, (c, r, w, h) in boxes.items():
        ax.add_patch(Rectangle((c - 0.5, r - 0.5), w, h, fill=False, ec="white", lw=1.6, ls="--"))
        ax.text(c + w / 2, r - 2, name, color="white", ha="center", va="bottom", fontsize=7, weight="bold")


def main():
    p = np.load(os.path.join(OUT, "prepared.npz"))
    ix = np.load(os.path.join(OUT, "indices.npz"))
    with open(os.path.join(OUT, "summary.json")) as f:
        S = json.load(f)
    spectra = pd.read_csv(os.path.join(OUT, "class_spectra.csv"))
    rgb = plt.imread(os.path.join(OUT, "true_colour.png"))[..., :3]
    classes, ferric, ndvi, valid = ix["classes"], ix["ferric"], ix["ndvi"], ix["valid"]
    with rasterio.open(TIF) as src:
        tr, crs, (h, w) = src.transform, src.crs, (src.height, src.width)
    boxes = working_boxes(tr, crs)
    cmap = ListedColormap(COLOURS)
    cls_masked = np.ma.masked_less(classes, 0)
    legend = [Patch(color=c, label=n) for c, n in zip(COLOURS, CLASSES)]
    legend.append(Patch(fill=False, ec="black", ls="--", label="Mine working areas (IBM)"))

    # 1. classification over true colour
    fig, ax = plt.subplots(figsize=(7, 7))
    ax.imshow(rgb)
    ax.imshow(cls_masked, cmap=cmap, vmin=0, vmax=2, alpha=0.55, interpolation="nearest")
    add_boxes(ax, boxes)
    ax.set_title("Noamundi, 16 Apr 2011: surface classes from Hyperion")
    ax.legend(handles=legend, loc="lower left", fontsize=7, framealpha=0.9)
    ax.axis("off"); fig.tight_layout()
    fig.savefig(os.path.join(OUT, "classification_map.png"), dpi=170); plt.close(fig)

    # 2. ferric band depth
    fig, ax = plt.subplots(figsize=(7.4, 7))
    lo, hi = np.nanpercentile(ferric[valid], [2, 98])
    im = ax.imshow(ferric, cmap="YlOrBr", vmin=lo, vmax=hi)
    add_boxes(ax, boxes)
    fig.colorbar(im, ax=ax, shrink=0.75, label="Ferric-iron band depth near 900 nm (relative)")
    ax.set_title("Ferric-iron absorption depth (IARR relative reflectance)")
    ax.axis("off"); fig.tight_layout()
    fig.savefig(os.path.join(OUT, "ferric_depth_map.png"), dpi=170); plt.close(fig)

    # 3. class mean spectra
    fig, ax = plt.subplots(figsize=(10, 4.5))
    for c, col in zip(CLASSES, COLOURS):
        s = spectra[spectra["class"] == c]
        y = s["mean_iarr"].where(s["wavelength_nm"].diff().fillna(10) < 40)
        ax.plot(s["wavelength_nm"], y, color=col if c != CLASSES[2] else "#9C8460", lw=2, label=c)
    for x0, x1, lab in [(740, 780, ""), (860, 910, "Fe$^{3+}$"), (990, 1030, ""), (2190, 2220, "Al-OH")]:
        ax.axvspan(x0, x1, color="grey", alpha=0.15 if lab else 0.07)
        if lab:
            ax.text((x0 + x1) / 2, 0.98, lab, transform=ax.get_xaxis_transform(), ha="center", va="top", fontsize=8)
    ax.axhline(1, color="black", lw=0.6, ls=":")
    ax.set(xlabel="Wavelength (nm)", ylabel="Relative reflectance (pixel / scene mean)",
           title="Mean spectrum of each class (water-vapour bands removed)")
    ax.legend(fontsize=8); ax.grid(alpha=0.3); fig.tight_layout()
    fig.savefig(os.path.join(OUT, "class_spectra.png"), dpi=170); plt.close(fig)

    # 4. poster
    fig = plt.figure(figsize=(16, 10))
    gs = fig.add_gridspec(2, 3, height_ratios=[1.25, 1])
    a = fig.add_subplot(gs[0, 0]); a.imshow(rgb); add_boxes(a, boxes); a.set_title("True colour (Hyperion)"); a.axis("off")
    b = fig.add_subplot(gs[0, 1]); b.imshow(ferric, cmap="YlOrBr", vmin=lo, vmax=hi); add_boxes(b, boxes)
    b.set_title("Ferric-iron band depth"); b.axis("off")
    c = fig.add_subplot(gs[0, 2]); c.imshow(rgb); c.imshow(cls_masked, cmap=cmap, vmin=0, vmax=2, alpha=0.55)
    add_boxes(c, boxes); c.set_title("Surface classes"); c.axis("off")
    d = fig.add_subplot(gs[1, :2])
    for cl, col in zip(CLASSES, COLOURS):
        s = spectra[spectra["class"] == cl]
        d.plot(s["wavelength_nm"], s["mean_iarr"].where(s["wavelength_nm"].diff().fillna(10) < 40),
               color=col if cl != CLASSES[2] else "#9C8460", lw=2, label=cl)
    d.axvspan(860, 910, color="grey", alpha=0.15); d.axhline(1, color="black", lw=0.6, ls=":")
    d.set(xlabel="Wavelength (nm)", ylabel="Relative reflectance"); d.legend(fontsize=8); d.grid(alpha=0.3)
    e = fig.add_subplot(gs[1, 2]); e.axis("off")
    txt = (f"Area analysed: {S['aoi_km2']} km² around the Noamundi workings\n\n"
           + "\n".join(f"{k}: {v} km²" for k, v in S["area_km2"].items())
           + f"\n\nFerric band depth, median\n  vegetation: {S['ferric_median_vegetation']}"
           f"\n  bare, mine working areas: {S['ferric_median_working_areas']}"
           f"\n  bare, elsewhere: {S['ferric_median_bare_outside_working_areas']}"
           + (f"\n\nPixels with iron-oxide absorption\n  inside mine working areas: {S['share_iron_class_in_working_areas']:.0%}"
              f"\n  rest of the area: {S['share_iron_class_rest_of_aoi']:.0%}" if S["working_area_pixels"] else "\n\nNo working-area pixels inside the image"))
    e.text(0, 1, txt, va="top", fontsize=10.5, family="monospace")
    fig.legend(handles=legend, loc="lower right", fontsize=9, ncol=2, bbox_to_anchor=(0.99, 0.02))
    fig.suptitle("Rust Signature: iron-oxide mapping at Noamundi with EO-1 Hyperion (16 April 2011)", fontsize=16, weight="bold")
    fig.tight_layout(rect=[0, 0.05, 1, 0.96])
    fig.savefig(os.path.join(OUT, "rust_signature_poster.png"), dpi=130); plt.close(fig)

    # 5. interactive map
    west, south, east, north = transform_bounds(crs, "EPSG:4326", *rasterio.transform.array_bounds(h, w, tr))
    m = folium.Map(location=[(south + north) / 2, (west + east) / 2], zoom_start=14, tiles=None)
    folium.TileLayer("OpenStreetMap", name="Map").add_to(m)
    folium.TileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
                     attr="Esri World Imagery", name="Satellite (today)").add_to(m)
    rgba = np.zeros((h, w, 4))
    for i, col in enumerate(COLOURS):
        rgba[classes == i] = matplotlib.colors.to_rgba(col, 0.65)
    folium.raster_layers.ImageOverlay(rgba, bounds=[[south, west], [north, east]], name="Surface classes 2011",
                                      mercator_project=True).add_to(m)
    fl = matplotlib.colormaps["YlOrBr"]((np.clip((ferric - lo) / (hi - lo), 0, 1)))
    fl[~valid] = 0
    folium.raster_layers.ImageOverlay(fl, bounds=[[south, west], [north, east]], name="Ferric-iron band depth",
                                      opacity=0.75, show=False, mercator_project=True).add_to(m)
    for name, (la0, la1, lo0, lo1) in WORKINGS.items():
        folium.Rectangle([[la0, lo0], [la1, lo1]], color="white", weight=2, dash_array="6", fill=False,
                         tooltip=f"{name} (working area, IBM inspection report)").add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)
    rows = "".join(f'<div><span style="background:{c};width:12px;height:12px;display:inline-block;margin-right:6px"></span>{n}</div>'
                   for c, n in zip(COLOURS, CLASSES))
    m.get_root().html.add_child(folium.Element(
        f'<div style="position:fixed;bottom:24px;left:12px;z-index:9999;background:white;padding:8px 10px;'
        f'font:12px sans-serif;border-radius:4px;box-shadow:0 1px 4px #0004"><b>Noamundi, 16 Apr 2011</b>{rows}'
        f'<div>- - - mine working areas</div></div>'))
    m.save(os.path.join(OUT, "noamundi_classification_map.html"))

    # 6. interactive plots
    px.line(spectra, x="wavelength_nm", y="mean_iarr", color="class", color_discrete_sequence=COLOURS,
            labels={"wavelength_nm": "Wavelength (nm)", "mean_iarr": "Relative reflectance"},
            title="Mean spectrum of each class").write_html(os.path.join(OUT, "spectral_signature.html"), include_plotlyjs="cdn")
    rng = np.random.default_rng(0)
    idx = np.flatnonzero(valid.ravel())
    idx = rng.choice(idx, min(5000, len(idx)), replace=False)
    sc = pd.DataFrame({"NDVI": ndvi.ravel()[idx], "Ferric band depth": ferric.ravel()[idx],
                       "class": [CLASSES[k] for k in classes.ravel()[idx]],
                       "in working area": ix["work"].ravel()[idx]})
    px.scatter(sc, x="NDVI", y="Ferric band depth", color="class", symbol="in working area", opacity=0.6,
               color_discrete_sequence=COLOURS, category_orders={"class": CLASSES},
               title="NDVI against ferric-iron band depth (5,000 random pixels)").write_html(
        os.path.join(OUT, "index_scatter.html"), include_plotlyjs="cdn")
    ar = pd.DataFrame({"class": CLASSES, "area_km2": [S["area_km2"][c] for c in CLASSES]})
    px.bar(ar, x="class", y="area_km2", color="class", color_discrete_sequence=COLOURS, text="area_km2",
           labels={"area_km2": "Area (km²)", "class": ""}, title="Area of each class").write_html(
        os.path.join(OUT, "class_area.html"), include_plotlyjs="cdn")
    print("Saved classification_map.png, ferric_depth_map.png, class_spectra.png, rust_signature_poster.png,")
    print("      noamundi_classification_map.html, spectral_signature.html, index_scatter.html, class_area.html")


if __name__ == "__main__":
    main()
