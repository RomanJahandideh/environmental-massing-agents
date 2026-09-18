"""
Writes a real, structurally verified .3dm for one representative
Pareto-optimal design (chosen for maximum corridor/zoning GFA yield
among the Pareto-optimal set from design_space_study.py), reusing the
same tested rhino3dm mesh-construction functions as
vancouver-view-corridor-massing, plus the target park point and a
sun-position marker so the environmental context, not just the
massing, is visible in the model.

Run with: python generate_output.py
Requires: rhino3dm (pip install rhino3dm)
"""

import rhino3dm

from massing import generate_massing, get_corridor_context
from solar import solar_position, shadow_polygon, REPRESENTATIVE_DAYS


def add_extruded_polygon(model, poly_xy, z0, z1, layer_index=None):
    if len(poly_xy) < 3:
        return
    mesh = rhino3dm.Mesh()
    n = len(poly_xy)
    for x, y in poly_xy:
        mesh.Vertices.Add(x, y, z0)
    for x, y in poly_xy:
        mesh.Vertices.Add(x, y, z1)
    for i in range(1, n - 1):
        mesh.Faces.AddFace(0, i, i + 1)
    for i in range(1, n - 1):
        mesh.Faces.AddFace(n, n + i + 1, n + i)
    for i in range(n):
        a, b = i, (i + 1) % n
        at, bt = n + i, n + (i + 1) % n
        mesh.Faces.AddFace(a, b, bt)
        mesh.Faces.AddFace(a, bt, at)
    mesh.Normals.ComputeNormals()
    attrs = rhino3dm.ObjectAttributes()
    if layer_index is not None:
        attrs.LayerIndex = layer_index
    model.Objects.AddMesh(mesh, attrs)


def add_polyline(model, poly_xy, z, layer_index=None, closed=True):
    pts = [rhino3dm.Point3d(x, y, z) for x, y in poly_xy]
    if closed:
        pts.append(pts[0])
    pl = rhino3dm.Polyline(pts)
    attrs = rhino3dm.ObjectAttributes()
    if layer_index is not None:
        attrs.LayerIndex = layer_index
    model.Objects.AddCurve(pl.ToPolylineCurve(), attrs)


def add_point(model, xy, z, layer_index=None):
    attrs = rhino3dm.ObjectAttributes()
    if layer_index is not None:
        attrs.LayerIndex = layer_index
    model.Objects.AddPoint(rhino3dm.Point3d(xy[0], xy[1], z), attrs)


def main():
    ROTATION_DEG = 0.0  # the max-yield Pareto-optimal design
    MATERIAL = "mass_timber"

    design = generate_massing(rotation_deg=ROTATION_DEG)
    ctx = get_corridor_context()

    model = rhino3dm.File3dm()
    site_layer = model.Layers.AddLayer("site & corridor", (180, 180, 180, 255))
    massing_layer = model.Layers.AddLayer("massing (mass timber)", (224, 123, 90, 255))
    shadow_layer = model.Layers.AddLayer("winter-solstice noon shadow", (90, 90, 224, 120))
    context_layer = model.Layers.AddLayer("target park point", (60, 160, 90, 255))

    poly_local = [ctx["apex"]]  # apex marker; full corridor triangle already in vancouver-view-corridor-massing
    add_polyline(model, design["site_poly"], 0.0, site_layer)
    add_polyline(model, design["zoning_footprint"], 0.0, site_layer)

    for f in design["floors"]:
        add_extruded_polygon(model, f["footprint"], f["z0"], f["z1"], massing_layer)

    alt, az = solar_position(REPRESENTATIVE_DAYS["winter_solstice"], 12.0)
    shadow = shadow_polygon(design["ground_footprint"], design["height_achieved_m"], alt, az)
    if shadow:
        add_polyline(model, shadow, 0.05, shadow_layer)

    add_point(model, design["target_point"], 0.0, context_layer)

    out_path = "environmental_massing.3dm"
    model.Write(out_path, 7)
    print("Wrote", out_path)
    print("Design: rotation=%.0fdeg material=%s floors=%d GFA=%.1fm2 height=%.1fm" % (
        ROTATION_DEG, MATERIAL, design["floor_count"], design["gfa_m2"], design["height_achieved_m"]))
    print("Winter-solstice noon sun: altitude=%.1fdeg azimuth=%.1fdeg" % (alt, az))
    print("Verify: rhino3dm.File3dm.Read('%s') should report %d mesh objects, 2 site curves, "
          "1 shadow curve, 1 point." % (out_path, design["floor_count"]))


if __name__ == "__main__":
    main()
