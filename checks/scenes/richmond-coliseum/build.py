"""Richmond Coliseum (Richmond, Virginia, 1971): procedural reference scene for Blender 5.2.

  blender --background --factory-startup -t 2 --python build.py -- [options]

    --render all|none|cam_a,cam_b   cameras to render (default all)
    --view NAME=AZ,DIST,Z,PITCH,LENS  extra camera that looks at the axis, for photo comparisons (repeatable)
    --samples N --scale PCT         Cycles samples (default 192), resolution percentage (100)
    --out DIR                       output folder (default <this folder>/reference)
    --stats --glb --blend           also write stats.json / richmond-coliseum.glb / .blend
    --device auto|cpu               auto = OptiX when present, else CPU

Units are metres. Origin = centre of the arena at plaza level. +X east, +Y north, +Z up.
(S) = sourced, (E) = estimated from photographs; see README.md for links.
Site data (footprint radii, planter and street positions): (c) OpenStreetMap contributors, ODbL.
"""
import argparse
import hashlib
import json
import math
import os
import random
import struct
import sys
import time

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

# ------------------------------------------------------------------ parameters

BAYS = 32                    # (S) sides of the mapped footprint; (E) agrees with fins in photos
AXIS_DEG = 52.6              # (S) compass-math angle of the short axis, parallel to 5th/7th Streets
HALF = math.pi / BAYS        # half of one bay
SEAM_PITCH = 0.70            # (E) spacing of the raised metal seams

# Radii are measured at the bay lines (polygon vertices), not at the flats.
SKIRT_A, SKIRT_B = 64.1, 56.0    # (S) lower skirt eave: semi-axes of the ellipse (fit, RMS 0.31 m)
SKIRT_TOP = (50.6, 13.0)         # (E) radius, height where the skirt meets the columns
SKIRT_EAVE_Z = 7.6               # (E) eave height at the short axis
SKIRT_EAVE_DROP = 0.47           # (E) eave drop per metre of extra radius
SKIRT_FASCIA = 1.20              # (E) height of the vertical seamed fascia
GLASS_SETBACK = 3.6              # (E) from the eave back to the glass line
WALL_BAYS_EAVE = 5.8             # (E) bays with a lower eave get a brick wall and doors

BUTTRESS_T = 1.05                # (E) brick thickness
COLUMN_R = (48.9, 51.0)          # (E) inner and outer radius of the brick column
COLUMN_TOP = 17.6                # (E)

BAND_R = 54.7                    # (S) mapped radius of the overhanging band
BAND_Z = (18.35, 21.10)          # (E) bottom and top of the two box rails
SOFFIT_FASCIA_Z = 16.80          # (E) bottom of the seamed strip below the band
SOFFIT_IN = (50.3, 13.5)         # (E) lower inner end of the sloping soffit
FIN_T = 0.55                     # (E) thickness of the steel fins
FIN_BAND_TOP, FIN_ROOF_TOP = 21.8, 28.0  # (E)

ROOF_R = 50.0                    # (E) roof edge radius
PARAPET_Z = (25.6, 27.2)         # (E)
ROOF_EDGE_Z, ROOF_RISE = 26.7, 8.6   # (E)
ROOF_SEGMENTS = 5                # radial facets of the shallow dome
MONITOR_R, MONITOR_H = 10.5, 2.1     # (E) crenellated ring at the crown

CANOPY_BAYS = (15, 16, 17)       # (E) Sixth Street entrance, centred on the south-west short axis
CANOPY_R, CANOPY_Z = 60.4, (2.75, 4.15)  # (E)

LOWER_PLAZA_Z = -0.75            # (E) five risers of 0.15
GROUND = 3000.0                  # half-size of the ground, so the horizon looks right
STREET_Z = -0.15                 # (E)
STEP_RISE, STEP_TREAD = 0.15, 0.36   # (E)

# Plaza features in world metres. (S) from the map.
PLANTER_CHAIN = [(-83.2, -22.5, 6.1), (-65.7, -37.7, 1.5), (-67.1, -49.1, 2.1), (-56.1, -61.1, 2.2),
                 (-43.1, -70.5, 2.1), (-28.7, -78.1, 2.1), (-19.9, -72.6, 1.6), (3.1, -83.8, 6.0)]
PLAZA_REST = [(24, -98), (40, -101), (66, -76), (92, -43), (109, -9), (100, 11), (83, 33), (57, 59),
              (32, 77), (11, 89), (-4, 95), (-35, 106), (-54, 83), (-56, 64), (-76, 37), (-99, 24),
              (-112, 7), (-121, -9), (-100, -20)]
TURNAROUND = (72.3, -54.9, 9.9)      # island radius; the drive runs around it
GREEN_POLYS = [[(-108, 6), (-96, 22), (-84, 28), (-68, 23), (-76, -2)],
               [(23, -93), (24, -65), (42, -60), (54, -79), (38, -99)],
               [(66, -23), (69, -7), (69, 3), (61, 22), (72, 32), (86, 16), (89, 2), (102, -9), (93, -29)]]
GREEN_ROUND = [(-36.6, 77.8, 10.7), (-4.0, 78.8, 8.7)]
FLAT_ROUND = [(23.9, 65.5, 4.6), (56.4, 40.9, 4.8)]
TREE_SPACING = 7.5

# Neighbours: name, u0, u1, v0, v1, height. u = along the short axis (north-east), v = south-east.
NEIGHBOURS = [("Biotech_Block", 131, 200, -89, 82, 31), ("Biotech_Rear", 224, 281, -91, -12, 24),
              ("Labs_NW", 102, 197, -187, -110, 17), ("Convention_Centre", -184, 65, -287, -112, 15),
              ("Parking_SW", -180, -96, -89, -18, 15), ("Armory", -182, -132, -5, 46, 18),
              ("Office_S", -179, -138, 53, 91, 30), ("Parking_SE", -36, 59, 127, 183, 14),
              ("Office_SE", -173, -87, 122, 185, 26), ("Parking_NE", 271, 364, 8, 86, 18),
              ("Hotel", -288, -202, -88, -7, 55)]

SUN_AZIMUTH_DEG, SUN_ELEVATION_DEG = -98.0, 43.0    # direction to the sun, angle from +X
SEED = 1971

# name: location (or site u,v,z), target, lens mm (None = orthographic, then scale)
CAMERAS = {
    "street_hero": dict(loc=(-79.5, -45.0, 0.95), target=(-9.5, -4.0, 15.0), lens=19.0),
    "aerial": dict(loc=(-82.0, -206.0, 122.0), target=(3.0, 0.0, 7.0), lens=40.0),
    "front_elevation": dict(site=(-92.0, 0.0, 36.9), site_target=(0.0, 0.0, 36.9), ortho=134.0),
    "bay_closeup": dict(loc=(-84.0, -26.0, 6.2), target=(-37.0, -32.5, 10.6), lens=33.0),
}

# Base colour (linear), metallic, roughness
MATERIALS = {
    "Brick": ((0.252, 0.114, 0.060), 0.0, 0.88),
    "Metal_Bronze": ((0.118, 0.087, 0.064), 0.05, 0.50),
    "Metal_Trim": ((0.165, 0.126, 0.096), 0.05, 0.48),
    "Metal_Dark": ((0.022, 0.019, 0.018), 0.3, 0.60),
    "Roof_Metal": ((0.165, 0.099, 0.054), 0.05, 0.65),
    "Roof_Cap": ((0.060, 0.064, 0.072), 0.0, 0.80),
    "Glass_Dark": ((0.012, 0.014, 0.016), 0.0, 0.08),
    "Limestone": ((0.520, 0.420, 0.300), 0.0, 0.80),
    "Coping_Stone": ((0.600, 0.570, 0.520), 0.0, 0.75),
    "Canopy_Metal": ((0.220, 0.112, 0.074), 0.0, 0.60),
    "Paver_Tan": ((0.275, 0.200, 0.135), 0.0, 0.90),
    "Paver_Dark": ((0.085, 0.060, 0.055), 0.0, 0.90),
    "Concrete": ((0.360, 0.345, 0.315), 0.0, 0.88),
    "Asphalt": ((0.070, 0.070, 0.072), 0.0, 0.92),
    "Grass": ((0.070, 0.095, 0.032), 0.0, 0.95),
    "Soil": ((0.055, 0.034, 0.022), 0.0, 0.95),
    "Foliage": ((0.040, 0.082, 0.020), 0.0, 0.85),
    "Bark": ((0.080, 0.055, 0.038), 0.0, 0.92),
    "Neighbour_Window": ((0.150, 0.155, 0.160), 0.0, 0.40),
    "Neighbour": ((0.420, 0.405, 0.380), 0.0, 0.85),
    "Neighbour_Brick": ((0.270, 0.130, 0.085), 0.0, 0.88),
}

COS_H, SIN_H = math.cos(HALF), math.sin(HALF)
AXIS = math.radians(AXIS_DEG)

# ------------------------------------------------------------------ helpers


def site(u, v):
    """Site frame (short axis, long axis) to world XY."""
    return (u * math.cos(AXIS) + v * math.sin(AXIS), u * math.sin(AXIS) - v * math.cos(AXIS))


def collection(path):
    parent = bpy.context.scene.collection
    for name in path.split("/"):
        child = bpy.data.collections.get(name)
        if child is None:
            child = bpy.data.collections.new(name)
            parent.children.link(child)
        parent = child
    return parent


def material(name):
    mat = bpy.data.materials.get(name)
    if mat is None:
        colour, metallic, rough = MATERIALS[name]
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        shader = mat.node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = (*colour, 1.0)
        shader.inputs["Metallic"].default_value = metallic
        shader.inputs["Roughness"].default_value = rough
        mat.diffuse_color = (*colour, 1.0)
    return mat


def place(name, mesh, coll, loc=(0, 0, 0), rot=0.0, scale=1.0):
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.rotation_euler = (0, 0, rot)
    obj.scale = (scale,) * 3
    collection(coll).objects.link(obj)
    return obj


class Builder:
    """Accumulates closed shells in one bmesh and turns them into a mesh datablock."""

    def __init__(self):
        self.bm = bmesh.new()
        self.mats = []

    def slot(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def add(self, verts, faces, mat):
        slot = self.slot(mat)
        vs = [self.bm.verts.new(v) for v in verts]
        out = []
        for f in faces:
            face = self.bm.faces.new([vs[i] for i in f])
            face.material_index = slot
            out.append(face)
        bmesh.ops.recalc_face_normals(self.bm, faces=out)
        return vs, out

    def box(self, x0, x1, y0, y1, z0, z1, mat):
        v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
        f = [(0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)]
        return self.add(v, f, mat)

    def prism(self, outline, lo, hi, mat, axis="Z"):
        """Extrude a simple polygon. axis Z: outline is (x, y); axis Y: outline is (x, z)."""
        n = len(outline)
        point = (lambda a, b, h: (a, b, h)) if axis == "Z" else (lambda a, b, h: (a, h, b))
        v = [point(a, b, h) for h in (lo, hi) for a, b in outline]
        f = [tuple(range(n)), tuple(range(n, 2 * n))]
        f += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        return self.add(v, f, mat)

    def sweep(self, path, inset, mat, pitch=0.0, rib_h=0.09, rib_w=0.05, thick=0.12):
        """Folded panel across one bay. path = [(R, z)...] from top to bottom, outside on the left.

        The slab follows the bay width, so panels keep a constant gap `inset` to the bay line.
        Raised seams run parallel to the bay centre and stop where the slanted side cuts them off.
        """
        pts = [Vector((r * COS_H, z)) for r, z in path]
        halves = [r * SIN_H - inset for r, _ in path]
        dirs = [(b - a).normalized() for a, b in zip(pts, pts[1:])]
        normals = [Vector((-d.y, d.x)) for d in dirs]
        miters = [normals[0]]
        for a, b in zip(normals, normals[1:]):
            m = (a + b).normalized()
            miters.append(m / m.dot(a))
        miters.append(normals[-1])

        def loft(stations):     # stations: (point, mitre, y0, y1, lift0, lift1)
            verts = []
            for p, m, y0, y1, h0, h1 in stations:
                lo, hi = p + m * h0, p + m * h1
                verts += [(lo.x, y0, lo.y), (lo.x, y1, lo.y), (hi.x, y1, hi.y), (hi.x, y0, hi.y)]
            k = len(stations)
            faces = [(0, 1, 2, 3), tuple(4 * (k - 1) + i for i in range(4))]
            faces += [(4 * s + i, 4 * s + (i + 1) % 4, 4 * s + 4 + (i + 1) % 4, 4 * s + 4 + i)
                      for s in range(k - 1) for i in range(4)]
            return self.add(verts, faces, mat)

        loft([(p, m, -w, w, -thick, 0.0) for p, m, w in zip(pts, miters, halves)])
        count = int(max(halves) / pitch) if pitch else -1
        for i in range(-count, count + 1):
            y, need = i * pitch, abs(i * pitch) + rib_w / 2 + 0.02
            stations = []
            for j, (p, m, w) in enumerate(zip(pts, miters, halves)):
                if j and (halves[j - 1] < need) != (w < need):
                    t = (need - halves[j - 1]) / (w - halves[j - 1])
                    stations.append((pts[j - 1].lerp(p, t), normals[j - 1]))
                if w >= need:
                    stations.append((p, m))
            if len(stations) > 1 and (stations[0][0] - stations[-1][0]).length > 0.15:
                loft([(p, m, y - rib_w / 2, y + rib_w / 2, -0.02, rib_h) for p, m in stations])

    def bar(self, path, y, width, height, mat):
        """Rectangular bar along a path in the XZ plane, at tangential offset y."""
        verts = []
        for x, z in path:
            for dy, dz in ((-width / 2, 0), (width / 2, 0), (width / 2, height), (-width / 2, height)):
                verts.append((x, y + dy, z + dz))
        k = len(path)
        faces = [(0, 1, 2, 3), tuple(4 * (k - 1) + i for i in range(4))]
        faces += [(4 * s + i, 4 * s + (i + 1) % 4, 4 * s + 4 + (i + 1) % 4, 4 * s + 4 + i)
                  for s in range(k - 1) for i in range(4)]
        return self.add(verts, faces, mat)

    def lathe(self, profile, segments, mat, closed=True, centre=(0, 0)):
        """Revolve a closed (r, z) profile. Points with r == 0 become a single pole vertex."""
        verts, rows = [], []
        for r, z in profile:
            if r == 0:
                rows.append([len(verts)] * segments)
                verts.append((centre[0], centre[1], z))
            else:
                rows.append(list(range(len(verts), len(verts) + segments)))
                verts += [(centre[0] + r * math.cos(2 * math.pi * i / segments),
                           centre[1] + r * math.sin(2 * math.pi * i / segments), z) for i in range(segments)]
        faces = []
        pairs = list(zip(rows, rows[1:] + rows[:1])) if closed else list(zip(rows, rows[1:]))
        for a, b in pairs:
            for i in range(segments):
                j = (i + 1) % segments
                f = []
                for v in (a[i], a[j], b[j], b[i]):
                    if v not in f:
                        f.append(v)
                if len(f) > 2:
                    faces.append(tuple(f))
        return self.add(verts, faces, mat)

    def bevel(self, faces, width, segments=1, min_angle=30):
        edges = {e for f in faces for e in f.edges if e.calc_face_angle(0) > math.radians(min_angle)}
        bmesh.ops.bevel(self.bm, geom=sorted(edges, key=lambda e: e.index if e.index >= 0 else 0),
                        offset=width, segments=segments, affect="EDGES", profile=0.5)

    def mesh(self, name):
        if "Foliage" in self.mats:
            leaf = self.mats.index("Foliage")
            for f in self.bm.faces:
                f.smooth = f.material_index == leaf
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(material(m))
        return me


# ------------------------------------------------------------------ arena geometry

def skirt_radius(angle):
    """Eave radius of the elliptical skirt; angle measured from the short axis."""
    return SKIRT_A * SKIRT_B / math.hypot(SKIRT_A * math.cos(angle), SKIRT_B * math.sin(angle))


def eave_z(radius):
    return SKIRT_EAVE_Z - (radius - SKIRT_B) * SKIRT_EAVE_DROP


def fold(index, count):
    """Map a position around the ellipse to 0..count/4 so mirrored positions share a mesh."""
    i = index % (count // 2)
    return min(i, count // 2 - i)


def roof_z(r):
    t = (r - MONITOR_R) / (ROOF_R - MONITOR_R)
    return ROOF_EDGE_Z + ROOF_RISE * (1.0 - t ** 1.10)


def roof_stations():
    return [MONITOR_R - 0.4 + (ROOF_R - 0.3 - MONITOR_R + 0.4) * i / ROOF_SEGMENTS for i in range(ROOF_SEGMENTS + 1)]


def roof_sector_mesh():
    b = Builder()
    b.sweep([(r, roof_z(max(r, MONITOR_R))) for r in roof_stations()], 0.10, "Roof_Metal",
            pitch=SEAM_PITCH, thick=0.30)
    return b.mesh("Roof_Sector")


def roof_rib_mesh():
    b = Builder()
    path = [(r, roof_z(max(r, MONITOR_R)) - 0.10) for r in roof_stations()]
    b.bar(path, 0.0, 0.42, 0.42, "Roof_Metal")
    return b.mesh("Roof_Rib")


def fin_mesh():
    b = Builder()
    lo, top = BAND_Z[0] - 0.05, FIN_BAND_TOP
    outline = [(BAND_R + 0.35, lo), (BAND_R + 0.35, top), (BAND_R - 0.35, top), (BAND_R - 0.45, 21.15),
               (ROOF_R + 0.75, 25.05), (ROOF_R + 0.40, 25.75), (ROOF_R + 0.40, FIN_ROOF_TOP),
               (ROOF_R - 0.50, FIN_ROOF_TOP), (ROOF_R - 0.50, 24.60), (BAND_R - 0.80, 20.20), (BAND_R - 0.80, lo)]
    _, faces = b.prism(outline, -FIN_T / 2, FIN_T / 2, "Metal_Trim", axis="Y")
    b.bevel(faces, 0.035)
    return b.mesh("Fin")


def upper_tier_mesh():
    """Everything metal between the columns and the roof edge, for one bay."""
    b = Builder()
    fin = FIN_T / 2 - 0.02
    # parapet: seamed face plus a plain cap
    b.sweep([(ROOF_R, PARAPET_Z[1]), (ROOF_R, PARAPET_Z[0])], fin, "Metal_Bronze", SEAM_PITCH, rib_h=0.07)
    b.sweep([(ROOF_R + 0.12, PARAPET_Z[1] + 0.14), (ROOF_R + 0.12, PARAPET_Z[1] - 0.02)], fin, "Metal_Trim", thick=0.40)
    # sloping tier
    b.sweep([(ROOF_R - 0.5, 25.30), (BAND_R - 0.6, 20.70)], fin, "Metal_Bronze", SEAM_PITCH, thick=0.20)
    # two box rails
    mid = (BAND_Z[0] + BAND_Z[1]) / 2
    b.sweep([(BAND_R, BAND_Z[1]), (BAND_R, mid + 0.04)], fin, "Metal_Trim", thick=0.55)
    b.sweep([(BAND_R - 0.14, mid + 0.04), (BAND_R - 0.14, BAND_Z[0])], fin, "Metal_Trim", thick=0.45)
    # seamed strip and sloping soffit
    b.sweep([(BAND_R - 0.75, BAND_Z[0] + 0.10), (BAND_R - 0.75, SOFFIT_FASCIA_Z), SOFFIT_IN], 0.42,
            "Metal_Bronze", SEAM_PITCH, rib_h=0.07, thick=0.35)
    return b.mesh("Upper_Tier")


def bracket_mesh():
    """Dark steel block that closes the gap between two soffit panels, above the brick column."""
    b = Builder()
    lo, hi, out = COLUMN_TOP - 0.2, BAND_Z[1] - 0.6, BAND_R - 1.15
    outline = [(COLUMN_R[0], lo), (out, lo), (out, hi), (COLUMN_R[0], hi)]
    b.prism(outline, -0.55, 0.55, "Metal_Dark", axis="Y")
    return b.mesh("Outrigger")


def skirt_line(radius):
    """(slope, eave radius, eave z) of the skirt plane that ends at `radius`."""
    z = eave_z(radius)
    return (SKIRT_TOP[1] - z) / (radius - SKIRT_TOP[0]), radius, z


def buttress_mesh(kind, passage):
    angles = [2 * HALF * kind, 2 * HALF * (kind + 1)]     # the two neighbouring bay centres
    reach = max(skirt_radius(a) for a in angles)
    slope, _, _ = skirt_line(reach)
    front = reach + 0.40
    lift = 0.42
    knee = SKIRT_TOP[1] - slope * (front - SKIRT_TOP[0]) + lift
    shoulder = SKIRT_TOP[1] - slope * (COLUMN_R[1] - SKIRT_TOP[0]) + lift
    b = Builder()
    outline = [(front, -0.10), (front, knee), (COLUMN_R[1], shoulder), (COLUMN_R[1], COLUMN_TOP),
               (COLUMN_R[0], COLUMN_TOP), (COLUMN_R[0], -0.10)]
    b.prism(outline, -BUTTRESS_T / 2, BUTTRESS_T / 2, "Brick", axis="Y")
    name = f"Buttress_{kind}" + ("_Passage" if passage else "")
    me = b.mesh(name)
    if passage:     # boolean: walk-through behind the front pier, under the entrance canopy
        cut = Builder()
        cut.box(front - 4.0, front - 1.25, -2, 2, -1.0, CANOPY_Z[0] - 0.15, "Brick")
        me = boolean_difference(me, cut.mesh("cutter"), name)
    return me


def boolean_difference(target, cutter, name):
    a, c = bpy.data.objects.new("bool_a", target), bpy.data.objects.new("bool_b", cutter)
    for o in (a, c):
        bpy.context.scene.collection.objects.link(o)
    mod = a.modifiers.new("cut", "BOOLEAN")
    mod.operation, mod.solver, mod.object = "DIFFERENCE", "EXACT", c
    result = bpy.data.meshes.new_from_object(a.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    for o in (a, c):
        bpy.data.objects.remove(o)
    for m in (target, cutter):
        bpy.data.meshes.remove(m)
    result.name = name
    return result


def skirt_mesh(kind):
    radius = skirt_radius(2 * HALF * kind)
    _, r, z = skirt_line(radius)
    b = Builder()
    b.sweep([(SKIRT_TOP[0] - 0.15, SKIRT_TOP[1] + 0.75), SKIRT_TOP, (r, z), (r, z - SKIRT_FASCIA)],
            BUTTRESS_T / 2 - 0.03, "Metal_Bronze", SEAM_PITCH, thick=0.18)
    return b.mesh(f"Skirt_{kind}")


def facade_mesh(kind):
    """Glazed (or, under the low eaves, brick) wall set back below the skirt."""
    radius = skirt_radius(2 * HALF * kind)
    slope, r, z = skirt_line(radius)
    x = (r - GLASS_SETBACK) * COS_H
    w = (r - GLASS_SETBACK) * SIN_H - BUTTRESS_T / 2 + 0.05
    top = SKIRT_TOP[1] - slope * (r - GLASS_SETBACK - SKIRT_TOP[0]) - 0.35
    b = Builder()
    if z < WALL_BAYS_EAVE:
        b.box(x - 0.4, x, -w, w, -0.10, top, "Brick")
        for i in range(6):
            c = (i - 2.5) * 1.35
            b.box(x - 0.1, x + 0.06, c - 0.62, c + 0.62, -0.05, 2.35, "Metal_Dark")
        b.box(x - 0.1, x + 0.14, -4.25, 4.25, 2.35, 2.60, "Metal_Trim")
        return b.mesh(f"Facade_{kind}_Wall")
    b.box(x - 0.30, x + 0.45, -w, w, -0.10, 0.28, "Limestone")
    b.box(x - 0.10, x, -w, w, 0.28, 3.00, "Glass_Dark")
    b.box(x - 0.30, x + 0.35, -w, w, 3.00, 4.00, "Limestone")
    b.box(x - 0.10, x, -w, w, 4.00, top, "Glass_Dark")
    for lo, hi, n in ((0.28, 3.00, 6), (4.00, top, 6)):
        for i in range(n + 1):
            c = -w + 0.06 + (2 * w - 0.12) * i / n
            b.box(x - 0.05, x + 0.09, c - 0.045, c + 0.045, lo, hi, "Metal_Dark")
    return b.mesh(f"Facade_{kind}_Glass")


def canopy_mesh(name, trim_right=0.0, trim_left=0.0):
    """Tray canopy: T-shaped plan that passes in front of the inner buttresses, with a raised rim.

    The trims shorten the outer ends of the row so they stop beside the end buttresses.
    """
    front = max(skirt_radius(0), skirt_radius(4 * HALF)) + 0.45
    x0, x1, x2 = (SKIRT_B - GLASS_SETBACK) * COS_H - 0.05, front + 0.05, CANOPY_R * COS_H
    narrow = x0 * math.tan(HALF) - BUTTRESS_T / 2 + 0.03
    wide = lambda x: x * math.tan(HALF) - 0.02
    neck = wide(x1) - BUTTRESS_T / 2
    outline = [(x0, -narrow), (x1, -neck), (x1, trim_right - wide(x1)), (x2, trim_right - wide(x2)),
               (x2, wide(x2) - trim_left), (x1, wide(x1) - trim_left), (x1, neck), (x0, narrow)]
    # a trimmed end is flush with the neck, so drop the zero-length step there
    outline = [p for i, p in enumerate(outline) if not (trim_right and i == 2) and not (trim_left and i == 5)]
    b = Builder()
    _, faces = b.prism(outline, *CANOPY_Z, "Canopy_Metal")
    lid = max(faces, key=lambda f: f.calc_center_median().z)
    if lid.normal.z < 0:
        lid.normal_flip()
    bmesh.ops.inset_region(b.bm, faces=[lid], thickness=0.22, depth=0.0, use_even_offset=True)
    lid.material_index = b.slot("Concrete")
    for v in bmesh.ops.extrude_discrete_faces(b.bm, faces=[lid])["faces"][0].verts:
        v.co.z -= 0.40
    return b.mesh(name)


def monitor_mesh():
    b = Builder()
    base = roof_z(MONITOR_R) - 0.6
    top = roof_z(MONITOR_R) + MONITOR_H
    b.lathe([(0, base), (MONITOR_R - 0.35, base), (MONITOR_R - 0.35, top - 0.75), (0, top - 0.55)], BAYS * 2, "Roof_Cap", closed=False)
    return b.mesh("Monitor_Drum")


def monitor_post_mesh():
    b = Builder()
    base, top = roof_z(MONITOR_R) - 0.4, roof_z(MONITOR_R) + MONITOR_H
    _, faces = b.box(MONITOR_R - 0.45, MONITOR_R + 0.30, -0.46, 0.46, base, top, "Metal_Trim")
    b.bevel(faces, 0.04)
    return b.mesh("Monitor_Post")


def build_arena():
    shared = {"Roof_Sector": roof_sector_mesh(), "Roof_Rib": roof_rib_mesh(), "Fin": fin_mesh(),
              "Upper_Tier": upper_tier_mesh(), "Outrigger": bracket_mesh(), "Monitor_Post": monitor_post_mesh(),
              "Canopy": [canopy_mesh("Canopy_End_Right", trim_right=BUTTRESS_T / 2), canopy_mesh("Canopy_Middle"),
                         canopy_mesh("Canopy_End_Left", trim_left=BUTTRESS_T / 2)]}
    cache = {}

    def get(key, make):
        if key not in cache:
            cache[key] = make()
        return cache[key]

    core = Builder()
    core.lathe([(0, -0.10), (49.3, -0.10), (49.3, 24.2), (48.6, 26.0), (0, 26.0)], BAYS * 2, "Metal_Dark", closed=False)
    place("Core_Drum", core.mesh("Core_Drum"), "Arena/Structure")
    place("Monitor_Drum", monitor_mesh(), "Arena/Roof")
    for i in range(BAYS):
        flat = AXIS + 2 * HALF * i            # bay centre; i = 0 is north-east, 16 south-west
        line = flat + HALF                    # bay line (buttress) after bay i
        tag = f"{i:02d}"
        place(f"Roof_Sector_{tag}", shared["Roof_Sector"], "Arena/Roof", rot=flat)
        place(f"Roof_Rib_{tag}", shared["Roof_Rib"], "Arena/Roof", rot=line)
        place(f"Monitor_Post_{tag}", shared["Monitor_Post"], "Arena/Roof", rot=line)
        place(f"Upper_Tier_{tag}", shared["Upper_Tier"], "Arena/UpperTier", rot=flat)
        place(f"Fin_{tag}", shared["Fin"], "Arena/UpperTier", rot=line)
        place(f"Outrigger_{tag}", shared["Outrigger"], "Arena/UpperTier", rot=line)
        k = fold(i, BAYS)
        place(f"Skirt_{tag}", get(("s", k), lambda: skirt_mesh(k)), "Arena/Skirt", rot=flat)
        place(f"Facade_{tag}", get(("f", k), lambda: facade_mesh(k)), "Arena/Facade", rot=flat)
        j = i % (BAYS // 2)
        j = min(j, BAYS // 2 - 1 - j)
        passage = i in CANOPY_BAYS and i + 1 in CANOPY_BAYS
        place(f"Buttress_{tag}", get(("b", j, passage), lambda: buttress_mesh(j, passage)), "Arena/Structure", rot=line)
        if i in CANOPY_BAYS:
            place(f"Canopy_{tag}", shared["Canopy"][CANOPY_BAYS.index(i)], "Arena/Entrance", rot=flat)


# ------------------------------------------------------------------ plaza and surroundings

def simple(name, coll, fn):
    b = Builder()
    fn(b)
    return place(name, b.mesh(name), coll)


def ring_planter(b, x, y, r, base, top, wall=0.45, segments=96):
    """Brick drum, stone coping with a small overhang, soil inside."""
    c = (x, y)
    b.lathe([(r, base), (r + wall, base), (r + wall, top - 0.14), (r, top - 0.14)], segments, "Brick", centre=c)
    b.lathe([(r - 0.08, top - 0.14), (r + wall + 0.08, top - 0.14), (r + wall + 0.08, top - 0.03),
             (r + wall + 0.05, top), (r - 0.05, top), (r - 0.08, top - 0.03)], segments, "Coping_Stone", centre=c)
    b.lathe([(0, base), (r - 0.01, base), (r - 0.01, top - 0.25), (0, top - 0.20)], segments, "Soil", closed=False, centre=c)


def build_plaza():
    chain = [(x, y) for x, y, _ in PLANTER_CHAIN]
    plaza = chain + PLAZA_REST
    simple("Plaza_Upper", "Plaza", lambda b: b.prism(plaza, -0.95, 0.0, "Paver_Tan"))

    # Ground: a lower forecourt between the two side streets, street level everywhere else.
    west, east = site(-46.0, -93.0), site(-46.0, 92.0)
    sw, se = site(-GROUND, -93.0), site(-GROUND, 92.0)
    simple("Forecourt_Lower", "Plaza", lambda b: b.prism(
        [west, sw, se, east] + chain[::-1], -1.6, LOWER_PLAZA_Z, "Concrete"))
    far = [site(u, v) for u, v in ((-GROUND, -GROUND), (GROUND, -GROUND), (GROUND, GROUND), (-GROUND, GROUND))]
    simple("Ground", "Surroundings", lambda b: b.prism(
        [far[0], far[1], far[2], far[3], se, east] + chain[::-1] + [west, sw], -1.6, STREET_Z, "Grass"))

    def steps(b):
        count = round(-LOWER_PLAZA_Z / STEP_RISE)
        for (x0, y0), (x1, y1) in zip(chain, chain[1:]):
            d = Vector((x1 - x0, y1 - y0)).normalized()
            n = Vector((d.y, -d.x))
            if n.dot(Vector((x0 + x1, y0 + y1))) < 0:
                n = -n
            for s in range(count):
                a, e = Vector((x0, y0)) + n * (s * STEP_TREAD - (0.5 if s == 0 else 0)), n * (STEP_TREAD + (0.5 if s == 0 else 0))
                p = [a, a + d * (Vector((x1 - x0, y1 - y0)).length)]
                quad = [p[0], p[1], p[1] + e, p[0] + e]
                b.prism([tuple(q) for q in quad], -1.0, 0.012 - s * STEP_RISE, "Coping_Stone")
    simple("Plaza_Steps", "Plaza", steps)

    for i, (x, y, r) in enumerate(PLANTER_CHAIN):
        top = 0.62 if r < 1.8 else 0.72
        simple(f"Planter_{i}", "Plaza", lambda b: ring_planter(b, x, y, r, -0.95, top))

    def stripes(b):     # dark brick bands running out from the bay lines of the south-west front
        for i in range(12, 20):
            a = AXIS + 2 * HALF * i + HALF
            c, s = math.cos(a), math.sin(a)
            p = lambda r, t: (r * c - t * s, r * s + t * c)
            b.prism([p(57.5, -0.45), p(74.0, -0.45), p(74.0, 0.45), p(57.5, 0.45)], -0.05, 0.008, "Paver_Dark")
    simple("Plaza_Stripes", "Plaza", stripes)

    for i, (x, y, r) in enumerate(FLAT_ROUND):
        simple(f"Paving_Round_{i}", "Plaza", lambda b: b.lathe(
            [(0, -0.05), (r, -0.05), (r, 0.01), (0, 0.01)], 48, "Paver_Dark", closed=False, centre=(x, y)))

    tx, ty, tr = TURNAROUND
    simple("Turnaround_Drive", "Plaza", lambda b: b.lathe(
        [(tr - 0.2, -0.05), (tr + 7.0, -0.05), (tr + 7.0, 0.012), (tr - 0.2, 0.012)], 72, "Asphalt", centre=(tx, ty)))
    simple("Turnaround_Island", "Plaza", lambda b: (
        b.lathe([(0, -0.05), (tr, -0.05), (tr, 0.15), (0, 0.15)], 72, "Paver_Dark", closed=False, centre=(tx, ty)),
        b.lathe([(0, 0.0), (tr - 3, 0.0), (tr - 3, 0.30), (0, 0.45)], 48, "Soil", closed=False, centre=(tx, ty))))

    bollard = Builder()
    _, faces = bollard.lathe([(0, -0.05), (0.21, -0.05), (0.21, 0.80), (0, 0.80)], 24, "Coping_Stone", closed=False)
    bollard.bevel([f for f in faces if f.calc_center_median().z > 0.3], 0.03, 2, 60)
    bollard = bollard.mesh("Bollard")
    spots = []
    toward = math.atan2(-ty, -tx)
    for i in range(17):
        a = toward + math.radians((i - 8) * 9.0)
        spots.append((tx + (tr + 8.2) * math.cos(a), ty + (tr + 8.2) * math.sin(a)))
    for i in range(9):
        spots.append(site(-58.0 - 0.6 * i, -36.0 - 2.3 * i))
    for i, (x, y) in enumerate(spots):
        place(f"Bollard_{i:02d}", bollard, "Plaza/Furniture", (x, y, 0))

    lamp = Builder()
    lamp.lathe([(0, 0), (0.11, 0), (0.07, 9.0), (0, 9.0)], 16, "Metal_Dark", closed=False)
    lamp.box(-1.1, 1.1, -0.04, 0.04, 8.80, 8.90, "Metal_Dark")
    for x in (-1.3, 0.7):
        lamp.box(x, x + 0.6, -0.17, 0.17, 8.74, 8.92, "Metal_Dark")
    lamp = lamp.mesh("Lamp_Post")
    for i, (x, y, r) in enumerate(p for p in PLANTER_CHAIN if 1.8 < p[2] < 3):
        place(f"Lamp_Post_{i}", lamp, "Plaza/Furniture", (x, y, 0.4), rot=AXIS)

    for i, poly in enumerate(GREEN_POLYS):
        simple(f"Tree_Bed_{i}", "Plaza", lambda b: b.prism(poly, -0.05, 0.35, "Grass"))
    for i, (x, y, r) in enumerate(GREEN_ROUND):
        simple(f"Tree_Bed_Round_{i}", "Plaza", lambda b: ring_planter(b, x, y, r, -0.05, 0.5, segments=64))


def build_surroundings():
    def strip(points, width, name, top=STREET_Z + 0.02):
        def fn(b):
            left, right = [], []
            for i, p in enumerate(points):
                q0, q1 = points[max(i - 1, 0)], points[min(i + 1, len(points) - 1)]
                d = Vector((q1[0] - q0[0], q1[1] - q0[1])).normalized()
                left.append((p[0] - d.y * width / 2, p[1] + d.x * width / 2))
                right.append((p[0] + d.y * width / 2, p[1] - d.x * width / 2))
            b.prism(left + right[::-1], -0.6, top, "Asphalt")
        simple(name, "Surroundings", fn)
    strip([site(-400, 99.5), site(400, 99.5)], 13.0, "Street_7th")
    strip([site(-400, -101.5), site(400, -101.5)], 14.0, "Street_5th")
    leigh = [(-215, 268), (-109, 186), (-60, 150), (-10, 120), (30, 95), (70, 65), (112, 28), (150, -8), (206, -55), (330, -160)]
    strip(leigh, 24.0, "Street_Leigh", STREET_Z + 0.03)
    for name, u0, u1, v0, v1, h in NEIGHBOURS:
        def block(b):
            base = -1.2
            pts = [site(u0, v0), site(u1, v0), site(u1, v1), site(u0, v1)]
            mat = "Neighbour_Brick" if name in ("Armory", "Labs_NW", "Office_SE") else "Neighbour"
            b.prism(pts, base, h, mat)
            floors = max(2, round(h / 4.2))
            for f in range(floors):     # recessed-looking window bands, as thin proud slabs
                z = 1.6 + f * (h - 1.0) / floors
                grow = 0.06
                q = [site(u0 - grow, v0 - grow), site(u1 + grow, v0 - grow), site(u1 + grow, v1 + grow), site(u0 - grow, v1 + grow)]
                b.prism(q, z, z + 1.7, "Neighbour_Window")
        simple(name, "Surroundings/Neighbours", block)


def tree_mesh(index, rng):
    b = Builder()
    height = 10.5 + 1.2 * index
    b.lathe([(0, -0.2), (0.26, -0.2), (0.16, height * 0.55), (0, height * 0.55)], 10, "Bark", closed=False)
    for k in range(9):
        a, d = 2 * math.pi * k / 8 + rng.uniform(-0.3, 0.3), rng.uniform(1.6, 2.5) if k < 8 else 0.0
        z = height * (rng.uniform(0.45, 0.72) if k < 8 else 0.80)
        r = rng.uniform(1.7, 2.3)
        made = bmesh.ops.create_icosphere(b.bm, subdivisions=3, radius=r, matrix=Matrix.Translation((d * math.cos(a), d * math.sin(a), z)))
        slot = b.slot("Foliage")
        centre = Vector((d * math.cos(a), d * math.sin(a), z))
        for v in made["verts"]:
            n = v.co - centre
            v.co = centre + n * rng.uniform(0.84, 1.14)
            for f in v.link_faces:
                f.material_index = slot
    return b.mesh(f"Tree_{index}")


def inside(p, poly):
    hit = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > p[1]) != (y1 > p[1]) and p[0] < (x1 - x0) * (p[1] - y0) / (y1 - y0) + x0:
            hit = not hit
    return hit


def build_trees():
    rng = random.Random(SEED)
    kinds = [tree_mesh(i, rng) for i in range(3)]
    spots = []

    def scatter(test, box, base, tries=500):
        for _ in range(tries):
            p = (rng.uniform(box[0], box[1]), rng.uniform(box[2], box[3]))
            if test(p) and all(math.dist(p, q[:2]) > TREE_SPACING for q in spots) and math.hypot(*p) > 70:
                spots.append((*p, base))
    for poly in GREEN_POLYS:
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        scatter(lambda p: inside(p, poly), (min(xs), max(xs), min(ys), max(ys)), 0.3)
    for x, y, r in GREEN_ROUND:
        scatter(lambda p: math.dist(p, (x, y)) < r - 1, (x - r, x + r, y - r, y + r), 0.3)
    for x, y in ((-109, -40), (97, -79), (111, -60), (10, -112), (-4, -128), (22, -128), (-16, -146), (6, -146), (-30, -132)):
        spots.append((x, y, -0.4))
    for i, (x, y, z) in enumerate(spots):
        place(f"Tree_{i:02d}", kinds[i % 3], "Surroundings/Trees", (x, y, z), rng.uniform(0, 6.283), rng.uniform(0.85, 1.12))
    shrub = Builder()
    bmesh.ops.create_icosphere(shrub.bm, subdivisions=3, radius=1.0)
    for v in shrub.bm.verts:
        v.co *= 1.0 + rng.uniform(-0.10, 0.10)
        v.co.z *= 0.75
    shrub.slot("Foliage")
    shrub = shrub.mesh("Shrub")
    n = 0
    for x, y, r in [p for p in PLANTER_CHAIN if p[2] > 1.8] + [(TURNAROUND[0], TURNAROUND[1], 6.0)]:
        count = 5 if r < 3 else 14
        for k in range(count):
            a, d = 2 * math.pi * k / count + 0.4, r * (0.52 if r < 3 else 0.62 + 0.12 * (k % 2))
            place(f"Shrub_{n:02d}", shrub, "Plaza/Shrubs", (x + d * math.cos(a), y + d * math.sin(a), 0.62), a, rng.uniform(0.75, 1.0))
            n += 1


# ------------------------------------------------------------------ cameras, light, render

def build_rig():
    scene = bpy.context.scene
    for name, c in CAMERAS.items():
        cam = bpy.data.cameras.new(name)
        cam.clip_start, cam.clip_end = 0.1, 9000
        obj = bpy.data.objects.new(name, cam)
        loc = Vector(c["loc"]) if "loc" in c else Vector((*site(*c["site"][:2]), c["site"][2]))
        target = Vector(c["target"]) if "target" in c else Vector((*site(*c["site_target"][:2]), c["site_target"][2]))
        obj.location = loc
        obj.rotation_euler = (target - loc).to_track_quat("-Z", "Y").to_euler()
        if "ortho" in c:
            cam.type, cam.ortho_scale = "ORTHO", c["ortho"]
        else:
            cam.lens = c["lens"]
        collection("Rig").objects.link(obj)
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy, sun.angle, sun.color = 4.2, math.radians(0.53), (1.0, 0.95, 0.87)
    obj = bpy.data.objects.new("Sun", sun)
    az, el = math.radians(SUN_AZIMUTH_DEG), math.radians(SUN_ELEVATION_DEG)
    to_sun = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
    obj.rotation_euler = to_sun.to_track_quat("Z", "Y").to_euler()
    obj.location = to_sun * 200
    collection("Rig").objects.link(obj)

    world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    nt = world.node_tree
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = False
    sky.sun_elevation = el
    sky.sun_rotation = math.pi / 2 - az      # the node measures clockwise from +Y
    background = nt.nodes["Background"]
    background.inputs["Strength"].default_value = 0.15
    nt.links.new(sky.outputs["Color"], background.inputs["Color"])
    scene.world = world


def setup_render(args):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.render.resolution_percentage = args.scale
    scene.render.threads_mode, scene.render.threads = "FIXED", 2
    scene.render.image_settings.file_format = "PNG"
    scene.render.metadata_input = "SCENE"
    for prop in scene.render.bl_rna.properties:     # no file path, date or host name inside the PNGs
        if prop.identifier.startswith("use_stamp"):
            setattr(scene.render, prop.identifier, False)
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    cy = scene.cycles
    cy.samples, cy.seed, cy.use_animated_seed = args.samples, SEED, False
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.01
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.denoising_use_gpu = args.device == "auto"
    cy.max_bounces = 6
    used = "CPU"
    if args.device == "auto":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        try:
            prefs.compute_device_type = "OPTIX"
            prefs.get_devices()
            for d in prefs.devices:
                d.use = d.type == "OPTIX"
            names = [d.name for d in prefs.devices if d.use]
            if names:
                cy.device, used = "GPU", "OPTIX " + ", ".join(names)
        except TypeError as err:
            print("OptiX not available:", err)
    return used


def strip_text_chunks(path):
    """Cycles always writes its timings into the PNG; drop every text chunk."""
    with open(path, "rb") as fh:
        data = fh.read()
    out, i = [data[:8]], 8
    while i < len(data):
        size, kind = struct.unpack(">I4s", data[i:i + 8])
        if kind not in (b"tEXt", b"zTXt", b"iTXt"):
            out.append(data[i:i + 12 + size])
        i += 12 + size
    with open(path, "wb") as fh:
        fh.write(b"".join(out))


# ------------------------------------------------------------------ statistics

def mesh_stats(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    open_edges = sum(1 for e in bm.edges if not e.is_manifold)
    data = {
        "vertices": len(bm.verts), "edges": len(bm.edges), "faces": len(bm.faces),
        "triangles": sum(len(f.verts) - 2 for f in bm.faces),
        "non_manifold_edges": open_edges,
        "loose_vertices": sum(1 for v in bm.verts if not v.link_edges),
        "inconsistent_normal_edges": sum(1 for e in bm.edges if e.is_manifold and not e.is_contiguous),
        "surface_area": sum(f.calc_area() for f in bm.faces),
        "volume": bm.calc_volume(signed=True) if open_edges == 0 else None,
        "materials": [m.name for m in me.materials],
    }
    bm.free()
    digest = hashlib.sha256()
    for v in me.vertices:
        digest.update(("%.5f,%.5f,%.5f;" % tuple(c + 0.0 for c in v.co)).encode())
    for p in me.polygons:
        digest.update((",".join(map(str, p.vertices)) + "|%d;" % p.material_index).encode())
    data["sha256"] = digest.hexdigest()
    return data


def scene_stats():
    bpy.context.view_layer.update()
    meshes, objects = {}, {}
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for obj in sorted((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: o.name):
        me = obj.data
        if me.name not in meshes:
            meshes[me.name] = mesh_stats(me)
        m, s = meshes[me.name], obj.scale[0]
        pts = [obj.matrix_world @ v.co for v in me.vertices]
        a = Vector(min(p[i] for p in pts) for i in range(3))
        b = Vector(max(p[i] for p in pts) for i in range(3))
        objects[obj.name] = {
            "mesh": me.name, "collection": obj.users_collection[0].name,
            "vertices": m["vertices"], "edges": m["edges"], "faces": m["faces"], "triangles": m["triangles"],
            "bbox_min": [round(c, 4) for c in a], "bbox_max": [round(c, 4) for c in b],
            "surface_area": round(m["surface_area"] * s * s, 4),
            "volume": None if m["volume"] is None else round(m["volume"] * s ** 3, 4),
            "non_manifold_edges": m["non_manifold_edges"], "materials": m["materials"]}
        if obj.name.split("_")[0] in ARENA_PREFIXES:
            lo = Vector(map(min, lo, a))
            hi = Vector(map(max, hi, b))
    arena = [o for n, o in objects.items() if n.split("_")[0] in ARENA_PREFIXES]
    for m in meshes.values():
        m["surface_area"] = round(m["surface_area"], 4)
        m["volume"] = None if m["volume"] is None else round(m["volume"], 4)
    return {
        "blender": bpy.app.version_string, "units": "metres",
        "volume_note": "sum of the closed shells in the mesh; overlapping shells are counted twice",
        "totals": {"objects": len(objects), "meshes": len(meshes),
                   "triangles": sum(o["triangles"] for o in objects.values()),
                   "unique_mesh_triangles": sum(m["triangles"] for m in meshes.values()),
                   "vertices": sum(o["vertices"] for o in objects.values()),
                   "non_manifold_edges": sum(o["non_manifold_edges"] for o in objects.values()),
                   "arena_objects": len(arena), "arena_triangles": sum(o["triangles"] for o in arena)},
        "arena_bbox_min": [round(c, 4) for c in lo], "arena_bbox_max": [round(c, 4) for c in hi],
        "meshes": meshes, "objects": objects}


ARENA_PREFIXES = {"Core", "Monitor", "Roof", "Upper", "Fin", "Outrigger", "Skirt", "Facade", "Buttress", "Canopy"}


def write_stats(path, stats):
    """One line per mesh or object, so the file stays readable and diffs stay small."""
    lines = ["{"]
    keys = list(stats)
    for k in keys:
        comma = "," if k != keys[-1] else ""
        if k in ("meshes", "objects"):
            rows = [f"  {json.dumps(n)}: {json.dumps(v)}" for n, v in stats[k].items()]
            lines += [f"{json.dumps(k)}: {{", ",\n".join(rows), "}" + comma]
        else:
            lines.append(f"{json.dumps(k)}: {json.dumps(stats[k])}{comma}")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n}\n")


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument("--render", default="all")
    ap.add_argument("--samples", type=int, default=192)
    ap.add_argument("--scale", type=int, default=100)
    ap.add_argument("--out", default=os.path.join(here, "reference"))
    ap.add_argument("--device", default="auto", choices=("auto", "cpu"))
    ap.add_argument("--view", action="append", default=[])
    for flag in ("--stats", "--glb", "--blend"):
        ap.add_argument(flag, action="store_true")
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    for view in args.view:
        view_name, values = view.split("=")
        az, dist, z, pitch, lens = map(float, values.split(","))
        c, s = math.cos(math.radians(az)), math.sin(math.radians(az))
        CAMERAS[view_name] = dict(loc=(dist * c, dist * s, z), target=(0, 0, z - dist * math.tan(math.radians(pitch))), lens=lens)
    names = [] if args.render == "none" else list(CAMERAS) if args.render == "all" else args.render.split(",")
    unknown = [n for n in names if n not in CAMERAS]
    if unknown:
        ap.error(f"unknown camera {unknown}; choose from {list(CAMERAS)}")
    os.makedirs(args.out, exist_ok=True)

    start = time.time()
    for data in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights,
                 bpy.data.worlds, bpy.data.collections):
        for item in list(data):
            data.remove(item)
    bpy.context.scene.unit_settings.system = "METRIC"
    build_arena()
    build_plaza()
    build_surroundings()
    build_trees()
    build_rig()
    bpy.context.view_layer.update()
    print(f"BUILD {time.time() - start:.2f} s")
    device = setup_render(args)
    bpy.context.scene.camera = bpy.data.objects[names[0] if names else next(iter(CAMERAS))]

    if args.stats:
        stats = scene_stats()
        write_stats(os.path.join(args.out, "stats.json"), stats)
        print("TOTALS", json.dumps(stats["totals"]), stats["arena_bbox_min"], stats["arena_bbox_max"])
    if args.glb:
        bpy.ops.export_scene.gltf(filepath=os.path.join(args.out, "richmond-coliseum.glb"), export_format="GLB",
                                  export_apply=False, export_yup=True, export_cameras=True, export_lights=False)
    if args.blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(args.out, "richmond-coliseum.blend"), compress=True)
    for name in names:
        bpy.context.scene.camera = bpy.data.objects[name]
        bpy.context.scene.render.filepath = os.path.join(args.out, name + ".png")
        t = time.time()
        bpy.ops.render.render(write_still=True)
        strip_text_chunks(bpy.context.scene.render.filepath)
        print(f"RENDER {name} {time.time() - t:.2f} s on {device}, {args.samples} samples")


if __name__ == "__main__":
    main()
