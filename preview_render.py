"""
Static matplotlib render of environmental_massing.3dm's geometry (site,
zoning footprint, per-floor massing in plan+elevation, the winter-
solstice-noon shadow reaching toward the target park point), so the
result is visible without Rhino installed.

Run with: python preview_render.py
Requires: matplotlib
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MplPolygon

from massing import generate_massing, get_corridor_context
from solar import solar_position, shadow_polygon, REPRESENTATIVE_DAYS


def main():
    design = generate_massing(rotation_deg=0.0)
    ctx = get_corridor_context()
    alt, az = solar_position(REPRESENTATIVE_DAYS["winter_solstice"], 12.0)
    shadow = shadow_polygon(design["ground_footprint"], design["height_achieved_m"], alt, az)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 6))

    ax1.set_title("Plan: site, zoning footprint, winter-solstice-noon shadow, target park point")
    ax1.add_patch(MplPolygon(design["site_poly"], fill=False, edgecolor="#888", linewidth=1.5, label="site"))
    ax1.add_patch(MplPolygon(design["zoning_footprint"], fill=False, edgecolor="#333", linewidth=1.2, linestyle="--"))
    if shadow:
        ax1.add_patch(MplPolygon(shadow, facecolor="#5a5ae0", alpha=0.25, edgecolor="none", label="shadow"))
    ax1.add_patch(MplPolygon(design["ground_footprint"], facecolor="#e07b5a", alpha=0.85, edgecolor="#8a3f24"))
    tp = design["target_point"]
    ax1.plot(tp[0], tp[1], "o", color="#3aa055", markersize=10, label="target park point")
    ax1.set_aspect("equal")
    ax1.legend(loc="upper right", fontsize=8)
    ax1.set_xlabel("local east (m)")
    ax1.set_ylabel("local north (m)")

    ax2.set_title("Section: %d floors, %.1fm, corridor-trimmed" % (design["floor_count"], design["height_achieved_m"]))
    all_lo, all_hi = [], []
    for f in design["floors"]:
        xs = [p[1] for p in f["footprint"]]  # use local-north extent as the section's horizontal axis
        lo, hi = min(xs), max(xs)
        all_lo.append(lo)
        all_hi.append(hi)
        ax2.add_patch(plt.Rectangle((lo, f["z0"]), hi - lo, f["z1"] - f["z0"],
                                     facecolor="#e07b5a", edgecolor="#8a3f24", linewidth=0.6))
    ax2.set_xlabel("local north extent (m)")
    ax2.set_ylabel("elevation (m)")
    pad = 5
    ax2.set_xlim(min(all_lo) - pad, max(all_hi) + pad)
    ax2.set_ylim(0, design["height_achieved_m"] + 50)

    plt.tight_layout()
    plt.savefig("preview.png", dpi=150)
    print("Wrote preview.png")


if __name__ == "__main__":
    main()
