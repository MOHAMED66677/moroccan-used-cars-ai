"""
grand_taxi.py — models a Moroccan "grand taxi" (inspired by the Mercedes W123 240D) in Blender, with code.

Run (no window opens):
    blender --background --python blender/grand_taxi.py -- <output_folder>

It builds the car from simple shapes (side profiles extruded in width, boxes with rounded edges,
cylinders), gives it realistic materials (cream lacquer with clear coat, chrome, rubber, tinted glass),
renders preview images, and exports  static/models/grand_taxi.glb  for the website (Three.js).

Real dimensions of the W123 sedan: length 4.72 m, width 1.79 m, height 1.44 m, wheelbase 2.80 m.
No brand logo is modelled (trademark): it is a generic "grand taxi" silhouette.

Axes in Blender: X = length (front of the car = +X), Y = width, Z = height.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.getcwd()
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GLB_PATH = os.path.join(ROOT, "static", "models", "grand_taxi.glb")

# ----------------------------------------------------------------------------------------------
# Dimensions (metres)
# ----------------------------------------------------------------------------------------------
HALF_W = 0.89          # half width of the body
FRONT_AXLE, REAR_AXLE = 1.43, -1.37
WHEEL_R, TYRE_W, TRACK_Y = 0.31, 0.195, 0.745
GH_HALF_W = 0.78       # half width of the cabin ("greenhouse") at the belt line
GH = [(0.82, 0.92), (0.02, 1.40), (-1.02, 1.41), (-1.58, 0.92)]   # cabin side profile (x, z), front -> rear


def taper(z):
    """The cabin gets narrower towards the roof ("tumblehome"): width factor at height z."""
    return 1 - 0.10 * min(1, max(0, (z - 0.92) / 0.49))


# ----------------------------------------------------------------------------------------------
# Scene + materials
# ----------------------------------------------------------------------------------------------
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    car = bpy.data.collections.new("Car")
    bpy.context.scene.collection.children.link(car)
    return car


def material(name, color, metallic=0.0, roughness=0.5, coat=0.0, emission=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Roughness"].default_value = roughness
    if coat:
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.04
    if emission:
        p.inputs["Emission Color"].default_value = (*emission, 1)
        p.inputs["Emission Strength"].default_value = strength
    return m


def glass_material():
    """Tinted glass you can see through (alpha), so the interior is visible."""
    m = material("Glass", (0.02, 0.03, 0.045), roughness=0.02, coat=1.0)
    m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.45
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED"
    else:
        m.blend_method = "BLEND"
    return m


def make_materials():
    # colours are LINEAR values (Blender works in linear light)
    return {
        "paint": material("Paint_Cream", (0.78, 0.68, 0.47), metallic=0.05, roughness=0.32, coat=1.0),
        "chrome": material("Chrome", (0.92, 0.92, 0.94), metallic=1.0, roughness=0.07),
        "trim": material("Black_Trim", (0.015, 0.015, 0.017), roughness=0.55),
        "rubber": material("Rubber", (0.012, 0.012, 0.012), roughness=0.9),
        "glass": glass_material(),
        "grille": material("Grille_Dark", (0.01, 0.01, 0.012), metallic=0.3, roughness=0.4),
        "head": material("Headlight", (0.9, 0.9, 0.85), roughness=0.05, emission=(1.0, 0.93, 0.78), strength=2.0),
        "tail": material("Taillight_Red", (0.45, 0.01, 0.01), roughness=0.15, emission=(1.0, 0.05, 0.03), strength=1.2),
        "amber": material("Indicator_Amber", (0.8, 0.3, 0.01), roughness=0.15, emission=(1.0, 0.45, 0.02), strength=0.6),
        "plate": material("Plate", (0.85, 0.85, 0.85), roughness=0.4),
        "seat": material("Seat_Leather", (0.06, 0.035, 0.022), roughness=0.55),
        "dash": material("Dashboard", (0.02, 0.02, 0.022), roughness=0.7),
        "tarp": material("Luggage_Tarp", (0.03, 0.12, 0.32), roughness=0.85),
        "case": material("Luggage_Case", (0.25, 0.12, 0.05), roughness=0.6),
        "rope": material("Rope", (0.55, 0.45, 0.3), roughness=0.9),
    }


# ----------------------------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------------------------
def link(obj, coll):
    for c in obj.users_collection:
        c.objects.unlink(obj)
    coll.objects.link(obj)
    return obj


def bevel(obj, width=0.02, segments=3, angle=40):
    m = obj.modifiers.new("Bevel", "BEVEL")
    m.width, m.segments = width, segments
    m.limit_method = "ANGLE"
    m.angle_limit = math.radians(angle)
    obj.modifiers.new("Smooth", "WEIGHTED_NORMAL")
    return obj


def box(coll, name, mat, x0, x1, y0, y1, z0, z1, bev=0.01):
    """Axis-aligned box between two corners, with rounded edges."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    o = bpy.context.active_object
    o.name = name
    o.scale = (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))
    bpy.ops.object.transform_apply(scale=True)
    o.data.materials.append(mat)
    if bev:
        bevel(o, bev, 2)
    return link(o, coll)


def cylinder_y(coll, name, mat, x, y, z, r, depth, verts=48, bev=0.0):
    """Cylinder whose axis is along Y (like a wheel)."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=(x, y, z),
                                        rotation=(math.pi / 2, 0, 0))
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(mat)
    if bev:
        bevel(o, bev, 3, 30)
    bpy.ops.object.shade_smooth()
    return link(o, coll)


def profile_extrude(coll, name, mat, points_xz, half_w, taper_fn=None, bev=0.03):
    """Side profile (x, z polygon) extruded across the width -> a solid like a cookie-cutter."""
    bm = bmesh.new()
    left = [bm.verts.new((x, -half_w, z)) for x, z in points_xz]
    right = [bm.verts.new((x, half_w, z)) for x, z in points_xz]
    n = len(points_xz)
    bm.faces.new(left[::-1])
    bm.faces.new(right)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([left[i], left[j], right[j], right[i]])
    if taper_fn:
        for v in bm.verts:
            v.co.y *= taper_fn(v.co.z)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    o.data.materials.append(mat)
    bevel(o, bev, 4, 35)
    return o


def quad(coll, name, mat, pts):
    """A flat 4-point panel (used for glass and chrome window frames)."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in pts], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    o.data.materials.append(mat)
    sol = o.modifiers.new("Thick", "SOLIDIFY")
    sol.thickness = 0.006
    return o


# ----------------------------------------------------------------------------------------------
# The car
# ----------------------------------------------------------------------------------------------
def build_car(coll, M):
    # 1) Lower body: side profile of the W123 (flat hood, straight belt line, square trunk)
    body_profile = [(-2.30, 0.45), (-2.21, 0.30), (2.21, 0.30), (2.30, 0.45), (2.31, 0.80), (2.27, 0.85),
                    (0.85, 0.925), (-1.45, 0.93), (-2.24, 0.89), (-2.31, 0.84)]
    body = profile_extrude(coll, "Body", M["paint"], body_profile, HALF_W, bev=0.04)

    # wheel arches: cut circles out of the body (boolean difference)
    for x in (FRONT_AXLE, REAR_AXLE):
        cutter = cylinder_y(coll, "ArchCutter", M["trim"], x, 0, WHEEL_R, 0.385, 2.2, verts=64)
        mod = body.modifiers.new("Arch", "BOOLEAN")
        mod.operation, mod.object = "DIFFERENCE", cutter
        cutter.hide_render = True
        cutter.hide_set(True)
        cutter["cutter"] = True
    body.modifiers.move(len(body.modifiers) - 1, 0)            # booleans before the bevel
    body.modifiers.move(len(body.modifiers) - 1, 0)
    # dark wheel-well liners behind the wheels
    for x in (FRONT_AXLE, REAR_AXLE):
        cylinder_y(coll, "WheelWell", M["trim"], x, 0, WHEEL_R, 0.37, 1.30)

    # 2) Cabin (painted roof and pillars), narrower towards the roof
    profile_extrude(coll, "Cabin", M["paint"], GH, GH_HALF_W, taper_fn=taper, bev=0.035)

    # 3) Glass: side windows (front + rear door), windshield, rear window — each on a chrome frame
    def side_window(points, side):
        frame, glass = [], []
        cx = sum(p[0] for p in points) / 4
        cz = sum(p[1] for p in points) / 4
        for x, z in points:
            y = side * (GH_HALF_W * taper(z))
            fx, fz = x + (x - cx) * 0.06, z + (z - cz) * 0.10          # frame a bit bigger than the glass
            frame.append((fx, side * (GH_HALF_W * taper(fz) + 0.010), fz))
            glass.append((x, y + side * 0.016, z))
        quad(coll, "WinFrame", M["chrome"], frame)
        quad(coll, "Window", M["glass"], glass)

    for side in (-1, 1):
        side_window([(0.70, 0.975), (0.10, 1.335), (-0.40, 1.345), (-0.40, 0.975)], side)        # front door
        side_window([(-0.52, 0.975), (-0.52, 1.345), (-0.96, 1.35), (-1.42, 0.985)], side)       # rear door

    def slope_glass(a, b, t0, t1, inset):
        """Glass panel on the sloped face between profile points a and b (windshield / rear window)."""
        a, b = Vector((a[0], a[1])), Vector((b[0], b[1]))
        d = b - a
        n = Vector((d.y, -d.x)).normalized()                     # outward normal of that face
        pts_frame, pts_glass = [], []
        for t, s in ((t0, -1), (t1, -1), (t1, 1), (t0, 1)):
            p = a + d * t
            half = GH_HALF_W * taper(p.y) - inset
            pts_frame.append((p.x + n.x * 0.010, s * (half + 0.025), p.y + n.y * 0.010))
            pts_glass.append((p.x + n.x * 0.018, s * half, p.y + n.y * 0.018))
        quad(coll, "SlopeFrame", M["chrome"], pts_frame)
        quad(coll, "SlopeGlass", M["glass"], pts_glass)

    slope_glass(GH[0], GH[1], 0.05, 0.93, 0.09)                    # windshield
    slope_glass(GH[2], GH[3], 0.08, 0.92, 0.12)                    # rear window

    # 4) Front: tall upright grille (classic shape, no logo), headlights, indicators, bumper
    box(coll, "GrilleFrame", M["chrome"], 2.29, 2.37, -0.25, 0.25, 0.47, 0.86, bev=0.025)
    box(coll, "GrilleBack", M["grille"], 2.355, 2.38, -0.215, 0.215, 0.50, 0.82, bev=0)
    for i in range(11):                                            # vertical chrome slats
        y = -0.19 + i * 0.038
        box(coll, "Slat", M["chrome"], 2.37, 2.385, y - 0.006, y + 0.006, 0.51, 0.81, bev=0.002)
    for side in (-1, 1):
        y0, y1 = sorted((side * 0.31, side * 0.80))
        box(coll, "HeadFrame", M["chrome"], 2.28, 2.33, y0 - 0.015, y1 + 0.015, 0.56, 0.79, bev=0.012)
        hy0, hy1 = sorted((side * 0.31, side * 0.665))                # headlight, then indicator outside it
        box(coll, "Headlight", M["head"], 2.315, 2.34, hy0, hy1, 0.58, 0.77, bev=0.006)
        ya, yb = sorted((side * 0.68, side * 0.80))
        box(coll, "Indicator", M["amber"], 2.316, 2.342, ya, yb, 0.58, 0.77, bev=0.006)
    # front bumper: chrome bar + black rubber insert, wrapping around the corners
    box(coll, "BumperF", M["chrome"], 2.31, 2.43, -0.92, 0.92, 0.36, 0.50, bev=0.04)
    box(coll, "BumperFRubber", M["rubber"], 2.42, 2.445, -0.85, 0.85, 0.40, 0.46, bev=0.01)
    for side in (-1, 1):
        y0, y1 = sorted((side * 0.86, side * 0.935))
        box(coll, "BumperFCorner", M["chrome"], 1.95, 2.40, y0, y1, 0.36, 0.50, bev=0.03)
    box(coll, "PlateF", M["plate"], 2.44, 2.452, -0.26, 0.26, 0.24, 0.355, bev=0.004)

    # 5) Rear: ribbed tail lights (red / amber / clear bands), bumper, plate recess
    for side in (-1, 1):
        y0, y1 = sorted((side * 0.42, side * 0.86))
        box(coll, "TailFrame", M["chrome"], -2.335, -2.29, y0 - 0.012, y1 + 0.012, 0.52, 0.81, bev=0.01)
        bands = [("tail", 0.54, 0.62), ("amber", 0.62, 0.68), ("plate", 0.68, 0.72), ("tail", 0.72, 0.79)]
        for mat, z0, z1 in bands:
            box(coll, "TailBand", M[mat], -2.35, -2.32, y0, y1, z0, z1, bev=0.004)
            box(coll, "TailRib", M["trim"], -2.356, -2.348, y0, y1, z1 - 0.006, z1, bev=0)
    box(coll, "BumperR", M["chrome"], -2.43, -2.31, -0.92, 0.92, 0.36, 0.50, bev=0.04)
    box(coll, "BumperRRubber", M["rubber"], -2.445, -2.42, -0.85, 0.85, 0.40, 0.46, bev=0.01)
    for side in (-1, 1):
        y0, y1 = sorted((side * 0.86, side * 0.935))
        box(coll, "BumperRCorner", M["chrome"], -2.40, -1.95, y0, y1, 0.36, 0.50, bev=0.03)
    box(coll, "PlateR", M["plate"], -2.336, -2.322, -0.26, 0.26, 0.52, 0.64, bev=0.004)

    # 6) Sides: rubbing strip, door seams, handles, mirrors
    for side in (-1, 1):
        y0, y1 = sorted((side * (HALF_W + 0.030), side * (HALF_W + 0.050)))
        for x0, x1 in ((1.85, 2.28), (-0.93, 0.98), (-2.28, -1.80)):   # between the wheel arches
            box(coll, "SideStrip", M["rubber"], x0, x1, y0, y1, 0.50, 0.555, bev=0.008)
            box(coll, "SideStripChrome", M["chrome"], x0, x1, y0, y1 + side * 0.003, 0.555, 0.565, bev=0.003)
        ys0, ys1 = sorted((side * (HALF_W + 0.036), side * (HALF_W + 0.044)))
        for x, z0 in ((0.92, 0.34), (-0.46, 0.34), (-0.96, 0.40)):     # door gaps; the rear one stops above the arch
            box(coll, "DoorGap", M["trim"], x - 0.004, x + 0.004, ys0, ys1, z0, 0.91, bev=0)
        yc0, yc1 = sorted((side * (HALF_W + 0.030), side * (HALF_W + 0.046)))
        box(coll, "Crease", M["paint"], -2.27, 2.27, yc0, yc1, 0.755, 0.78, bev=0.008)   # W123 side crease line
        yb0, yb1 = sorted((side * (GH_HALF_W + 0.000), side * (GH_HALF_W + 0.018)))
        box(coll, "BeltChrome", M["chrome"], -1.60, 0.84, yb0, yb1, 0.915, 0.935, bev=0.004)  # chrome under the windows
        for x in (0.20, -1.02):                                         # chrome door handles
            box(coll, "Handle", M["chrome"], x - 0.09, x + 0.09, ys0, ys1 + side * 0.012, 0.80, 0.83, bev=0.008)
        my0, my1 = sorted((side * 0.80, side * 1.00))
        box(coll, "Mirror", M["chrome"], 0.62, 0.76, my0, my1, 0.98, 1.08, bev=0.03)

    # 7) Roof rack (very common on Moroccan grand taxis)
    for side in (-1, 1):
        y = side * 0.58
        box(coll, "RackRail", M["chrome"], -0.95, 0.00, y - 0.015, y + 0.015, 1.47, 1.50, bev=0.01)
        for x in (-0.90, -0.05):
            box(coll, "RackFoot", M["trim"], x - 0.03, x + 0.03, y - 0.02, y + 0.02, 1.40, 1.48, bev=0.005)
    for x in (-0.75, -0.48, -0.21):
        box(coll, "RackBar", M["chrome"], x - 0.012, x + 0.012, -0.58, 0.58, 1.475, 1.495, bev=0.006)

    # 7b) Luggage tied on the roof rack (typical Moroccan grand taxi): tarp bundle, suitcase, ropes
    box(coll, "Bundle", M["tarp"], -0.92, -0.32, -0.50, 0.22, 1.50, 1.76, bev=0.06)
    box(coll, "Suitcase", M["case"], -0.28, 0.02, -0.05, 0.46, 1.50, 1.69, bev=0.025)
    for x in (-0.80, -0.55, -0.15):
        box(coll, "Rope", M["rope"], x - 0.012, x + 0.012, -0.59, 0.59, 1.48, 1.775, bev=0.005)

    # 7c) Interior seen through the windows: dashboard, steering wheel, seats
    box(coll, "Dashboard", M["dash"], 0.48, 0.86, -0.72, 0.72, 0.82, 0.99, bev=0.03)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.19, minor_radius=0.018, location=(0.42, -0.38, 1.02),
                                     rotation=(0, math.radians(68), 0))
    wheel = bpy.context.active_object; wheel.name = "SteeringWheel"; wheel.data.materials.append(M["dash"]); link(wheel, coll)
    for y0, y1 in ((-0.68, -0.12), (0.12, 0.68)):                    # front seats (base + back)
        box(coll, "SeatBase", M["seat"], -0.30, 0.15, y0, y1, 0.48, 0.66, bev=0.05)
        box(coll, "SeatBack", M["seat"], -0.38, -0.22, y0 + 0.03, y1 - 0.03, 0.62, 1.22, bev=0.05)
    box(coll, "RearBench", M["seat"], -1.20, -0.80, -0.68, 0.68, 0.48, 0.66, bev=0.05)
    box(coll, "RearBack", M["seat"], -1.36, -1.18, -0.66, 0.66, 0.62, 1.15, bev=0.05)

    # 7d) Small parts: wipers, antenna, exhaust
    for y in (-0.42, 0.18):
        box(coll, "Wiper", M["trim"], 0.83, 0.86, y - 0.30, y + 0.30, 0.935, 0.955, bev=0.004)
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.006, depth=0.75, location=(1.75, 0.80, 1.22))
    ant = bpy.context.active_object; ant.name = "Antenna"; ant.data.materials.append(M["chrome"]); link(ant, coll)
    ex = cylinder_y(coll, "Exhaust", M["chrome"], -2.25, 0.55, 0.30, 0.035, 0.25, verts=16)
    ex.rotation_euler = (0, math.pi / 2, 0)

    # 8) Wheels: tyre, steel rim painted like the body, chrome hubcap
    for x in (FRONT_AXLE, REAR_AXLE):
        for side in (-1, 1):
            y = side * TRACK_Y
            cylinder_y(coll, "Tyre", M["rubber"], x, y, WHEEL_R, WHEEL_R, TYRE_W, verts=64, bev=0.05)
            cylinder_y(coll, "Rim", M["paint"], x, y + side * 0.07, WHEEL_R, 0.205, 0.07, verts=48, bev=0.01)
            cylinder_y(coll, "Hubcap", M["chrome"], x, y + side * 0.105, WHEEL_R, 0.165, 0.03, verts=48, bev=0.012)
            cylinder_y(coll, "HubCenter", M["chrome"], x, y + side * 0.122, WHEEL_R, 0.05, 0.02, verts=32, bev=0.008)


# ----------------------------------------------------------------------------------------------
# Preview render (studio light + golden-hour light) and export
# ----------------------------------------------------------------------------------------------
def preview(name, cam_loc, target=(0, 0, 0.7), lens=50):
    scene = bpy.context.scene
    cam = bpy.data.objects.get("PreviewCam")
    if not cam:
        cam = bpy.data.objects.new("PreviewCam", bpy.data.cameras.new("PreviewCam"))
        scene.collection.objects.link(cam)
    cam.data.lens = lens
    cam.location = cam_loc
    direction = Vector(target) - Vector(cam_loc)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    scene.render.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)


def setup_render_scene():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.view_settings.view_transform = "AgX"
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.55, 0.42, 0.30, 1)       # warm sunset sky light
    bg.inputs["Strength"].default_value = 0.9
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 3.5
    sun.data.color = (1.0, 0.80, 0.55)
    sun.data.angle = math.radians(4)
    sun.rotation_euler = (math.radians(60), 0, math.radians(-140))
    scene.collection.objects.link(sun)
    ground = bpy.data.objects.new("Ground", bpy.data.meshes.new("Ground"))
    ground.data.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
    gm = material("GroundMat", (0.05, 0.045, 0.04), roughness=0.6)
    ground.data.materials.append(gm)
    scene.collection.objects.link(ground)


def export_glb(coll):
    """Apply all modifiers, join everything into one object, export GLB for Three.js."""
    bpy.ops.object.select_all(action="DESELECT")
    keep = []
    for o in list(coll.objects):
        if o.get("cutter"):
            continue
        o.hide_set(False)
        keep.append(o)
    for o in keep:
        o.select_set(True)
    bpy.context.view_layer.objects.active = keep[0]
    bpy.ops.object.convert(target="MESH")                        # applies bevels, booleans, solidify
    bpy.ops.object.join()
    car = bpy.context.active_object
    car.name = "GrandTaxi"
    for o in list(coll.objects):
        if o.get("cutter"):
            bpy.data.objects.remove(o)
    os.makedirs(os.path.dirname(GLB_PATH), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    car.select_set(True)
    bpy.ops.export_scene.gltf(filepath=GLB_PATH, export_format="GLB", use_selection=True, export_apply=True,
                              export_yup=True)
    tris = sum(len(p.vertices) - 2 for p in car.data.polygons)
    print(f"EXPORTED {GLB_PATH}  ({os.path.getsize(GLB_PATH) / 1e6:.2f} MB, ~{tris} triangles)")


if __name__ == "__main__":
    coll = reset_scene()
    mats = make_materials()
    build_car(coll, mats)
    setup_render_scene()
    preview("taxi_front34.png", (7.2, -5.2, 2.0))       # 3/4 front (like a brand photo)
    preview("taxi_side.png", (0.0, -9.5, 1.2), lens=45)
    preview("taxi_rear34.png", (-6.8, 5.0, 2.2))
    export_glb(coll)
