"""Models and renders the bridges and the buildings without a picture in design/buildings, in the same style.

    python scripts/draw_buildings.py [building ... or bridge] [--large FOLDER]

Needs the packages bpy (Blender as a library) and Pillow, which the game itself does not use. Same view as in
the client: the plot is 10 by 10 units, x runs to the lower right, y to the upper right, z up. "L" is the wall
that faces the lower left, "R" the one that faces the lower right.
"""

import argparse
import math
import random
import tempfile
from pathlib import Path

import bpy  # isort: skip  (this one makes bmesh available)
import bmesh
from mathutils import Vector
from PIL import Image, ImageEnhance, ImageFilter

TO = Path(__file__).parents[1] / "client-godot/art/buildings"
FLAT = 0.56  # as in the client
WIDE = 256
FINE = 1024

# name: colour, roughness, metal, how weathered, light it gives off
LOOKS = {
    "concrete": ("#b9b8b2", 0.9, 0, 0.5, 0),
    "paving": ("#aeada7", 0.95, 0, 0.5, 0),
    "curb": ("#c3c2bc", 0.9, 0, 0.3, 0),
    "asphalt": ("#65666a", 0.95, 0, 0.45, 0),
    "line": ("#d9d8cf", 0.9, 0, 0.3, 0),
    "white": ("#dcdedd", 0.5, 0, 0.25, 0),
    "panel": ("#a5a9a9", 0.6, 0.1, 0.5, 0),
    "dark": ("#4c5054", 0.6, 0.3, 0.4, 0),
    "roof": ("#96968f", 0.9, 0, 0.5, 0),
    "steel": ("#aab0b3", 0.35, 0.6, 0.35, 0),
    "frame": ("#5f666b", 0.5, 0.4, 0.4, 0),
    "teal": ("#3f8583", 0.5, 0, 0.3, 0),
    "orange": ("#d5912f", 0.55, 0, 0.45, 0),
    "red": ("#a8482f", 0.6, 0, 0.45, 0),
    "brick": ("#a9694b", 0.9, 0, 0.5, 0),
    "rust": ("#7d4a33", 0.9, 0, 0.7, 0),
    "ore": ("#8f4a30", 1.0, 0, 0.9, 0),
    "coal": ("#3a3836", 1.0, 0, 0.8, 0),
    "gravel": ("#a49f94", 1.0, 0, 0.9, 0),
    "wood": ("#c39a62", 0.9, 0, 0.5, 0),
    "glass": ("#35525f", 0.12, 0.2, 0.1, 0),
    "sky": ("#6fa9b8", 0.12, 0.2, 0.1, 0),
    "solar": ("#27364f", 0.25, 0.2, 0.1, 0),
    "grass": ("#7b9148", 1.0, 0, 0.6, 0),
    "leaf": ("#5f7f3c", 1.0, 0, 0.7, 0),
    "bark": ("#6b5138", 1.0, 0, 0.4, 0),
    "hot": ("#f0661c", 0.5, 0, 0.2, 1.1),
    "glow": ("#4fc4d6", 0.5, 0, 0, 0.8),
    "blue": ("#3f6f9e", 0.5, 0, 0.3, 0),
    "deep": ("#1c2a33", 1.0, 0, 0.2, 0),
    "lamp": ("#ffe2a0", 0.5, 0, 0, 1.0),
    "green": ("#4f9a5b", 0.6, 0, 0.3, 0),
}


def linear(code: str) -> tuple:
    parts = [int(code[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return (*((c / 12.92 if c < 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for c in parts), 1)


def look(name: str):
    """A material with stains, darker creases and lighter worn edges, as in the painted pictures."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    colour, rough, metal, worn, light = LOOKS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    shader = nodes["Principled BSDF"]
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Metallic"].default_value = metal
    place = nodes.new("ShaderNodeNewGeometry")

    def times(value, below: float, above: float, low: float, high: float):
        n = nodes.new("ShaderNodeMapRange")
        for key, v in zip(
            ("From Min", "From Max", "To Min", "To Max"), (below, above, low, high), strict=True
        ):
            n.inputs[key].default_value = v
        links.new(value, n.inputs["Value"])
        return n.outputs["Result"]

    factors = []
    for size, stretch, strength in ((0.7, 1.0, 0.28), (3.5, 0.25, 0.32), (14, 1.0, 0.22)):
        scale = nodes.new("ShaderNodeVectorMath")
        scale.operation = "MULTIPLY"
        scale.inputs[1].default_value = (1, 1, stretch)  # rain leaves upright streaks
        links.new(place.outputs["Position"], scale.inputs[0])
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = size
        noise.inputs["Detail"].default_value = 5
        links.new(scale.outputs[0], noise.inputs["Vector"])
        factors.append(times(noise.outputs[0], 0.3, 0.7, 1 - strength * worn, 1 + strength * worn * 0.6))
    crease = nodes.new("ShaderNodeAmbientOcclusion")
    crease.inputs["Distance"].default_value = 0.45
    factors.append(times(crease.outputs["AO"], 0.25, 0.95, 0.5, 1.0))
    bevel = nodes.new("ShaderNodeBevel")
    bevel.inputs["Radius"].default_value = 0.035
    turn = nodes.new("ShaderNodeVectorMath")
    turn.operation = "DOT_PRODUCT"
    links.new(bevel.outputs[0], turn.inputs[0])
    links.new(place.outputs["Normal"], turn.inputs[1])
    factors.append(times(turn.outputs["Value"], 0.8, 0.98, 1.3, 1.0))
    product = factors[0]
    for f in factors[1:]:
        n = nodes.new("ShaderNodeMath")
        n.operation = "MULTIPLY"
        links.new(product, n.inputs[0])
        links.new(f, n.inputs[1])
        product = n.outputs[0]
    paint = nodes.new("ShaderNodeVectorMath")
    paint.operation = "SCALE"
    paint.inputs[0].default_value = linear(colour)[:3]
    links.new(product, paint.inputs["Scale"])
    links.new(paint.outputs[0], shader.inputs["Base Color"])
    if light:
        shader.inputs["Emission Color"].default_value = linear(colour)
        shader.inputs["Emission Strength"].default_value = light
    return m


# --- parts


def mesh(points, faces, material: str, edge=0.02, smooth=False):
    data = bpy.data.meshes.new("part")
    data.from_pydata([tuple(p) for p in points], [], faces)
    data.materials.append(look(material))
    thing = bpy.data.objects.new("part", data)
    bpy.context.collection.objects.link(thing)
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(data)
    bm.free()
    if smooth:
        for p in data.polygons:
            p.use_smooth = len(p.vertices) == 4
    if edge:
        b = thing.modifiers.new("edge", "BEVEL")
        b.width, b.segments, b.limit_method = edge, 1, "ANGLE"
    return thing


def solid(outline, low: float, high: float, material: str, edge=0.02):
    """An upright block with the given outline on the ground."""
    n = len(outline)
    points = [(x, y, z) for z in (low, high) for x, y in outline]
    sides = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return mesh(points, [tuple(range(n)), tuple(range(n, 2 * n)), *sides], material, edge)


def box(x0, y0, x1, y1, low, high, material, edge=0.02):
    return solid([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], low, high, material, edge)


def rounded(x0, y0, x1, y1, r, low, high, material, edge=0.02):
    turns = [(x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)]
    return solid(
        [
            (x + r * math.cos(math.radians(a + k * 11.25)), y + r * math.sin(math.radians(a + k * 11.25)))
            for x, y, a in turns
            for k in range(9)
        ],
        low,
        high,
        material,
        edge,
    )


def profile(shape, y0: float, y1: float, material: str, along="y", edge=0.02):
    """A shape seen from its end, (across, height), pulled along x or y."""
    n = len(shape)
    points = [(a, y, z) if along == "y" else (y, a, z) for y in (y0, y1) for a, z in shape]
    sides = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return mesh(points, [tuple(range(n)), tuple(range(n, 2 * n)), *sides], material, edge)


def lathe(x, y, rings, material, sides=40, edge=0.0):
    """Round about an upright axis. rings: (radius, height) from below."""
    points = [
        (x + r * math.cos(a), y + r * math.sin(a), z)
        for r, z in rings
        for a in (math.tau * k / sides for k in range(sides))
    ]
    faces = [
        (n * sides + k, n * sides + (k + 1) % sides, (n + 1) * sides + (k + 1) % sides, (n + 1) * sides + k)
        for n in range(len(rings) - 1)
        for k in range(sides)
    ]
    last = (len(rings) - 1) * sides
    faces += [tuple(range(sides)), tuple(range(last, last + sides))]
    return mesh(points, faces, material, edge, smooth=True)


def drum(x, y, r, low, high, material, sides=40):
    return lathe(x, y, [(r, low), (r, high)], material, sides)


def ball(x, y, z, r, material, squash=1.0):
    turns = [math.pi * (k / 16 - 0.5) for k in range(1, 16)]
    return lathe(x, y, [(r * math.cos(a), z + squash * r * math.sin(a)) for a in turns], material, 32)


def pipe(points, r, material, bend=0.0):
    curve = bpy.data.curves.new("pipe", "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution, curve.use_fill_caps = "3D", r, 4, True
    path = [Vector(p) for p in points]
    if bend:
        soft = [path[0]]
        for before, at, after in zip(path, path[1:], path[2:], strict=False):
            a, b = at + (before - at).normalized() * bend, at + (after - at).normalized() * bend
            soft += [a.lerp(at, t).lerp(at.lerp(b, t), t) for t in (0, 0.25, 0.5, 0.75, 1)]
        path = [*soft, path[-1]]
    line = curve.splines.new("POLY")
    line.points.add(len(path) - 1)
    for p, at in zip(line.points, path, strict=True):
        p.co = (*at, 1)
    curve.materials.append(look(material))
    thing = bpy.data.objects.new("pipe", curve)
    bpy.context.collection.objects.link(thing)
    return thing


def on(side, wall, at, z, wide, high, material, deep=0.05, edge=0.0):
    """Something flat on a wall. `wall` is where the wall stands, `at` the middle along it."""
    a, b = at - wide / 2, at + wide / 2
    if side == "L":
        return box(a, wall - deep, b, wall + 0.02, z, z + high, material, edge)
    return box(wall - 0.02, a, wall + deep, b, z, z + high, material, edge)


def windows(side, wall, a, b, z, high, count, glass="glass", trim="frame"):
    on(side, wall, (a + b) / 2, z, b - a, high, glass, 0.03)
    for z_ in (z - 0.05, z + high):
        on(side, wall, (a + b) / 2, z_, b - a + 0.1, 0.05, trim, 0.07)
    for k in range(count + 1):
        on(side, wall, a + (b - a) * k / count, z, 0.05, high, trim, 0.07)


def gate(side, wall, at, wide, high, material="dark", trim="frame", stripes=True):
    on(side, wall, at, 0, wide + 0.24, high + 0.14, trim, 0.1, 0.02)
    on(side, wall, at, 0, wide, high, material, 0.13)
    for k in range(1, int(high / 0.22)):
        on(side, wall, at, k * 0.22, wide, 0.03, trim, 0.15)
    if stripes:
        for k in range(6):
            on(side, wall, at - wide / 2 + wide * (k + 0.25) / 6, 0.12, wide / 12, 0.12, "orange", 0.155)


def seams(side, wall, a, b, low, high, count):
    for k in range(1, count):
        on(side, wall, a + (b - a) * k / count, low, 0.025, high - low, "frame", 0.008)


def house(x0, y0, x1, y1, high, wall="concrete", trim="teal", roof="roof", panels=5):
    """A flat-roofed building with a coloured rim round the roof."""
    box(x0, y0, x1, y1, 0, high, wall)
    box(x0 - 0.04, y0 - 0.04, x1 + 0.04, y1 + 0.04, 0, 0.16, "frame")
    r = 0.13
    for a in (
        (x0 - 0.05, y0 - 0.05, x1 + 0.05, y0 + r),
        (x0 - 0.05, y1 - r, x1 + 0.05, y1 + 0.05),
        (x0 - 0.05, y0, x0 + r, y1),
        (x1 - r, y0, x1 + 0.05, y1),
    ):
        box(*a, high - 0.06, high + 0.16, trim)
    box(x0 + r, y0 + r, x1 - r, y1 - r, high, high + 0.03, roof, 0)
    seams("L", y0, x0, x1, 0.16, high - 0.06, panels)
    seams("R", x1, y0, y1, 0.16, high - 0.06, panels)


def fan(x, y, z, size=0.5):
    box(x - size / 2, y - size / 2, x + size / 2, y + size / 2, z, z + size * 0.5, "white")
    drum(x, y, size * 0.38, z + size * 0.5, z + size * 0.56, "frame", 24)
    drum(x, y, size * 0.3, z + size * 0.56, z + size * 0.58, "dark", 24)


def vent(x, y, z, high=0.5, r=0.09):
    lathe(
        x,
        y,
        [(r, z), (r, z + high), (r * 1.7, z + high), (r * 1.7, z + high + 0.08), (r * 0.4, z + high + 0.16)],
        "steel",
        16,
    )


def solar(x, y, z, across=1.1, deep=0.7):
    a, b = (x - across / 2, x + across / 2), (y - deep / 2, y + deep / 2)
    corners = [(a[0], b[0], z + 0.08), (a[1], b[0], z + 0.08), (a[1], b[1], z + 0.42), (a[0], b[1], z + 0.42)]
    low = [(p[0], p[1], p[2] - 0.05) for p in corners]
    mesh(
        [*low, *corners],
        [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
        "solar",
        0,
    )
    p = [Vector(c) + Vector((0, 0, 0.012)) for c in corners]
    for k in range(5):
        pipe([p[0].lerp(p[1], k / 4), p[3].lerp(p[2], k / 4)], 0.011, "steel")
    for k in range(3):
        pipe([p[0].lerp(p[3], k / 2), p[1].lerp(p[2], k / 2)], 0.011, "steel")


def chimney(x, y, r, high, material="concrete", bands="red"):
    lathe(x, y, [(r * 1.35, 0), (r * 1.3, 0.5), (r * 1.1, 0.6), (r * 0.8, high)], material, 28)
    for k in (0.97, 0.84, 0.71):
        q = r * (1.1 - 0.3 * k) + 0.025
        lathe(x, y, [(q + 0.01, high * k - high * 0.06), (q, high * k)], bands, 28)
    drum(x, y, r * 0.62, high, high + 0.02, "coal", 28)


def ladder(x, y, low, high, side="R"):
    d = (0, 0.1) if side == "R" else (0.1, 0)
    for s in (-1, 1):
        pipe([(x + s * d[0], y + s * d[1], low), (x + s * d[0], y + s * d[1], high)], 0.018, "orange")
    for k in range(int((high - low) / 0.16)):
        z = low + 0.1 + k * 0.16
        pipe([(x - d[0], y - d[1], z), (x + d[0], y + d[1], z)], 0.013, "orange")


def rail(points, z, high=0.26, material="orange"):
    """A handrail along the given ground points."""
    ring = [Vector((x, y, z)) for x, y in points]
    for h in (high, high * 0.55):
        pipe([p + Vector((0, 0, h)) for p in ring], 0.015, material)
    for a, b in zip(ring, ring[1:], strict=False):
        n = max(1, round((b - a).length / 0.45))
        for k in range(n + 1):
            p = a.lerp(b, k / n)
            pipe([p, p + Vector((0, 0, high))], 0.015, material)


def ring_rail(x, y, r, z, material="orange", sides=20):
    rail(
        [
            (x + r * math.cos(math.tau * k / sides), y + r * math.sin(math.tau * k / sides))
            for k in range(sides + 1)
        ],
        z,
        material=material,
    )


def tower(x0, y0, x1, y1, high, floors, material="frame"):
    """An open steel frame with braces."""
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for x, y in corners:
        box(x - 0.05, y - 0.05, x + 0.05, y + 0.05, 0, high, material, 0)
    for k in range(1, floors + 1):
        z = high * k / floors
        box(x0 - 0.1, y0 - 0.1, x1 + 0.1, y1 + 0.1, z - 0.06, z, "steel", 0)
        for (ax, ay), (bx, by) in ((corners[0], corners[1]), (corners[1], corners[2])):
            pipe([(ax, ay, z - high / floors), (bx, by, z)], 0.025, material)
        rail([(x0 - 0.1, y0 - 0.1), (x1 + 0.1, y0 - 0.1), (x1 + 0.1, y1 + 0.1)], z, 0.24)


def belt(start, end, wide=0.32, legs=3, cover="panel"):
    """A covered sloping conveyor on legs."""
    a, b = Vector(start), Vector(end)
    side = Vector((b.y - a.y, a.x - b.x, 0)).normalized() * wide / 2
    up = Vector((0, 0, 1))
    ring = [(-side, 0), (side, 0), (side, 0.24), (side * 0.6, 0.36), (-side * 0.6, 0.36), (-side, 0.24)]
    points = [p + s + up * h for p in (a, b) for s, h in ring]
    faces = [
        tuple(range(6)),
        tuple(range(6, 12)),
        *((i, (i + 1) % 6, 6 + (i + 1) % 6, 6 + i) for i in range(6)),
    ]
    mesh(points, faces, cover, 0.01)
    for s in (-side * 1.05, side * 1.05):
        pipe([a + s, b + s], 0.03, "orange")
    for k in range(1, legs + 1):
        p = a.lerp(b, k / (legs + 0.6))
        for s in (-side, side):
            pipe([p + s * 1.0, Vector((p.x + s.x * 1.8, p.y + s.y * 1.8, 0))], 0.03, "frame")
        pipe([p - side * 1.4 - up * p.z * 0.5, p + side * 1.4 - up * p.z * 0.5], 0.022, "frame")


def heap(x, y, r, high, material, seed=1):
    rnd = random.Random(seed)
    points, faces, sides, rings = [(x, y, high)], [], 18, 5
    for n in range(1, rings + 1):
        for k in range(sides):
            q = r * n / rings * (0.9 + 0.2 * rnd.random())
            a = math.tau * k / sides
            z = high * (1 - n / rings) ** 1.1 * (0.85 + 0.3 * rnd.random())
            points.append((x + q * math.cos(a), y + q * math.sin(a), z))
    faces += [(0, 1 + k, 1 + (k + 1) % sides) for k in range(sides)]
    for n in range(rings - 1):
        i = 1 + n * sides
        faces += [
            (i + k, i + (k + 1) % sides, i + sides + (k + 1) % sides, i + sides + k) for k in range(sides)
        ]
    mesh(points, faces, material, 0)
    for _ in range(26):  # single stones round it
        a, q = rnd.random() * math.tau, r * (0.5 + 0.55 * rnd.random())
        s = 0.05 + 0.06 * rnd.random()
        z = max(0, high * (1 - q / r))
        px, py = x + q * math.cos(a), y + q * math.sin(a)
        box(px - s, py - s, px + s, py + s, z, z + s * 1.3, material, 0.02)


def bush(x, y, r=0.24, seed=0):
    rnd = random.Random(seed + x * 7 + y * 13)
    for _ in range(40):
        a, q = rnd.random() * math.tau, r * math.sqrt(rnd.random())
        ball(
            x + q * math.cos(a),
            y + q * math.sin(a),
            r * (0.2 + 0.7 * rnd.random()),
            r * (0.18 + 0.14 * rnd.random()),
            "leaf",
            0.8,
        )


def tree(x, y, high=1.3, seed=0):
    rnd = random.Random(seed + x * 7 + y * 13)
    pipe([(x, y, 0), (x, y, high * 0.6)], 0.045, "bark")
    for _ in range(90):
        a, q = rnd.random() * math.tau, 0.36 * high * math.sqrt(rnd.random())
        z = high * (0.55 + 0.42 * rnd.random())
        shrink = 1 - abs(z / high - 0.72) * 1.4
        ball(
            x + q * shrink * math.cos(a),
            y + q * shrink * math.sin(a),
            z,
            high * (0.045 + 0.035 * rnd.random()),
            "leaf",
            0.8,
        )


def lamp(x, y, toward=(0.35, 0)):
    pipe([(x, y, 0), (x, y, 1.1), (x + toward[0], y + toward[1], 1.16)], 0.026, "frame", 0.1)
    box(
        x + toward[0] - 0.08,
        y + toward[1] - 0.05,
        x + toward[0] + 0.08,
        y + toward[1] + 0.05,
        1.12,
        1.17,
        "white",
        0,
    )


def crates(x, y, columns, rows, high, material="white", size=0.3):
    box(x - 0.06, y - 0.06, x + columns * size + 0.06, y + rows * size + 0.06, 0, 0.09, "bark", 0)
    for i in range(columns):
        for j in range(rows):
            for k in range(high - (1 if (i + 2 * j) % 5 == 4 else 0)):
                a, b, z = x + i * size, y + j * size, 0.09 + k * size * 0.9
                box(
                    a + 0.015,
                    b + 0.015,
                    a + size - 0.015,
                    b + size - 0.015,
                    z,
                    z + size * 0.86,
                    material,
                    0.02,
                )
                box(
                    a + size * 0.42,
                    b + 0.005,
                    a + size * 0.58,
                    b + size - 0.005,
                    z,
                    z + size * 0.875,
                    "frame",
                    0,
                )


def truck(x, y, cargo="orange", along="y"):
    """Points to the lower left if along y, to the lower right if along x."""

    def part(a0, b0, a1, b1, low, high, m, e=0.02):
        if along == "y":
            box(x + b0, y + a0, x + b1, y + a1, low, high, m, e)
        else:
            box(x - a1, y + b0, x - a0, y + b1, low, high, m, e)

    part(0, -0.24, 1.55, 0.24, 0.14, 0.22, "dark")
    part(0, -0.23, 0.42, 0.23, 0.2, 0.66, "white", 0.05)
    part(-0.012, -0.19, 0.2, 0.19, 0.42, 0.6, "glass", 0.02)
    part(0.1, -0.24, 0.3, 0.24, 0.42, 0.58, "glass", 0.01)
    part(0.5, -0.25, 1.55, 0.25, 0.22, 0.8, cargo, 0.02)
    for a in (0.22, 1.05, 1.32):
        for side in (-0.25, 0.25):
            p, q = (
                ((x + side - 0.04, y + a, 0.13), (x + side + 0.04, y + a, 0.13))
                if along == "y"
                else ((x - a, y + side - 0.04, 0.13), (x - a, y + side + 0.04, 0.13))
            )
            pipe([p, q], 0.125, "coal")


def plot(ground="paving"):
    """The whole plot: a pale edge, paving with joints, and green corners."""
    box(-5, -5, 5, 5, -0.12, -0.02, "curb", 0)
    box(-4.8, -4.8, 4.8, 4.8, -0.02, 0, ground, 0)
    for k in range(-4, 5):
        for a in ((k - 0.012, -4.8, k + 0.012, 4.8), (-4.8, k - 0.012, 4.8, k + 0.012)):
            box(*a, 0, 0.004, "frame" if ground == "asphalt" else "roof", 0)


def lawn(x0, y0, x1, y1, bushes=()):
    box(x0 - 0.08, y0 - 0.08, x1 + 0.08, y1 + 0.08, 0, 0.05, "curb", 0)
    box(x0, y0, x1, y1, 0.05, 0.075, "grass", 0)
    for x, y in bushes:
        bush(x, y)


def road(x0, y0, x1, y1):
    box(x0, y0, x1, y1, 0.004, 0.012, "asphalt", 0)


# --- the buildings


def fuel_works():
    plot()
    road(-0.75, -4.8, 0.75, 4.8)
    road(0.75, -1.1, 4.8, 0.3)
    for k in range(8):
        box(-0.03, -4.5 + k * 1.2, 0.03, -3.9 + k * 1.2, 0.012, 0.016, "line", 0)
    # two round gas tanks in front on the right
    for x, y in ((2.75, -3.1),):
        for a in range(8):
            t = math.tau * a / 8
            px, py = x + 1.12 * math.cos(t), y + 1.12 * math.sin(t)
            pipe([(px, py, 0), (px, py, 1.5)], 0.06, "frame")
            q = math.tau * (a + 1) / 8
            pipe([(px, py, 0.1), (x + 1.12 * math.cos(q), y + 1.12 * math.sin(q), 1.3)], 0.022, "frame")
        ball(x, y, 1.62, 1.22, "white")
        lathe(x, y, [(1.235, 1.52), (1.24, 1.62), (1.235, 1.72)], "orange", 40)
        lathe(x, y, [(0.42, 2.76), (0.42, 2.84)], "steel", 24)
        ring_rail(x, y, 0.4, 2.84, sides=10)
        ladder(x + 1.2, y + 0.35, 0, 1.6)
    # storage tanks behind on the right
    for x, y, r, h in (
        (2.0, 1.9, 1.05, 1.9),
        (3.75, 3.55, 1.0, 1.6),
        (1.75, 3.9, 0.75, 2.3),
        (4.0, 1.4, 0.6, 1.5),
    ):
        lathe(x, y, [(r, 0), (r, h), (r * 0.9, h + 0.09), (0.05, h + 0.3)], "white")
        for z in (h * 0.33, h * 0.66):
            drum(x, y, r + 0.012, z, z + 0.035, "frame")
        drum(x, y, r + 0.02, h * 0.78, h * 0.9, "orange")
        drum(x, y, r + 0.08, 0, 0.1, "concrete")
        ring_rail(x, y, r * 0.96, h + 0.03, sides=16)
        ladder(x + r + 0.04, y - 0.1, 0, h + 0.2)
        vent(x + 0.2, y, h + 0.2, 0.15, 0.06)
    # distillation columns
    for x, y, r, h in ((-3.7, 2.2, 0.42, 5.2), (-2.5, 2.6, 0.32, 4.2), (-3.4, 0.9, 0.3, 3.5)):
        lathe(
            x,
            y,
            [(r * 1.25, 0), (r * 1.25, 0.4), (r, 0.5), (r, h), (r * 0.7, h + 0.2), (0.06, h + 0.28)],
            "steel",
            28,
        )
        for k in range(1, 5):
            z = h * k / 4.6
            drum(x, y, r + 0.2, z - 0.05, z, "frame", 28)
            ring_rail(x, y, r + 0.19, z, sides=10)
            drum(x, y, r + 0.015, z + 0.42, z + 0.52, "orange", 28)
        ladder(x + r + 0.2, y - 0.05, 0, h * 0.9)
        pipe(
            [(x, y, h + 0.2), (x, y, h + 0.55), (x + 0.75, y - 0.2, h + 0.55), (x + 0.75, y - 0.2, 0.4)],
            0.07,
            "steel",
            0.2,
        )
    # pipe bridge over the road
    for x in (-3.4, -1.1, 1.05):
        for y in (-0.35, 0.35):
            pipe([(x, y, 0), (x, y, 1.65)], 0.05, "frame")
        box(x - 0.06, -0.45, x + 0.06, 0.45, 1.4, 1.5, "frame", 0)
    for y, m, r in (
        (-0.3, "steel", 0.08),
        (-0.08, "orange", 0.07),
        (0.12, "steel", 0.08),
        (0.32, "teal", 0.07),
    ):
        pipe([(-4.0, y, 0.2), (-4.0, y, 1.58), (1.3, y, 1.58), (1.3, y, 0.25), (2.0, y, 0.25)], r, m, 0.18)
    # control building
    house(-4.3, -4.0, -1.5, -1.7, 1.5, "panel", "orange", panels=6)
    windows("L", -4.0, -3.9, -2.6, 0.75, 0.42, 4)
    gate("L", -4.0, -2.05, 0.7, 0.95)
    windows("R", -1.5, -3.6, -2.2, 0.75, 0.42, 4)
    on("R", -1.5, -1.95, 0, 0.32, 0.72, "orange", 0.06)
    on("L", -4.0, -3.25, 1.24, 1.2, 0.05, "glow", 0.06)
    solar(-3.6, -2.5, 1.55)
    solar(-3.6, -3.4, 1.55)
    fan(-2.2, -2.3, 1.55, 0.55)
    fan(-2.2, -3.2, 1.55, 0.45)
    # flare
    pipe([(-4.45, 4.3, 0), (-4.45, 4.3, 5.4)], 0.09, "red")
    for k in range(3):
        a = math.tau * k / 3
        pipe([(-4.45 + 0.4 * math.cos(a), 4.3 + 0.4 * math.sin(a), 0), (-4.45, 4.3, 3.4)], 0.025, "frame")
    lathe(-4.45, 4.3, [(0.07, 5.42), (0.17, 5.6), (0.13, 5.85), (0.02, 6.2)], "hot", 16)
    truck(0.35, -4.2, "steel")
    lawn(1.2, -4.75, 4.7, -4.5, [(1.6, -4.62), (4.4, -4.62)])
    lawn(-2.6, 3.9, -1.2, 4.7, [(-2.3, 4.3), (-1.6, 4.4)])
    lamp(0.95, -1.4)
    lamp(-0.95, 1.2, (-0.35, 0))
    box(1.2, -0.95, 1.9, -0.45, 0, 0.5, "panel")
    crates(3.9, -0.9, 2, 2, 2, "orange", 0.25)


def steel_mill():
    plot("asphalt")
    # the long hall with a raised strip of windows on its roof
    x0, x1, y0, y1, h = -4.3, -0.7, -2.6, 4.4, 2.3
    box(x0, y0, x1, y1, 0, h, "panel")
    box(x0 - 0.05, y0 - 0.05, x1 + 0.05, y1 + 0.05, 0, 0.35, "concrete")
    m = (x0 + x1) / 2
    profile(
        [(x0 - 0.12, h), (x1 + 0.12, h), (x1 + 0.12, h + 0.08), (m, h + 1.0), (x0 - 0.12, h + 0.08)],
        y0 - 0.12,
        y1 + 0.1,
        "dark",
    )
    for k in range(15):  # ribs on the roof
        y = y0 + (y1 - y0) * k / 14
        pipe([(x1 + 0.12, y, h + 0.1), (m, y, h + 1.02)], 0.022, "frame")
        pipe([(x0 - 0.12, y, h + 0.1), (m, y, h + 1.02)], 0.022, "frame")
    box(m - 0.45, y0 + 0.5, m + 0.45, y1 - 0.4, h + 0.7, h + 1.35, "panel")
    windows("R", m + 0.45, y0 + 0.7, y1 - 0.6, h + 0.95, 0.26, 12, "sky")
    box(m - 0.58, y0 + 0.4, m + 0.58, y1 - 0.3, h + 1.35, h + 1.43, "dark")
    for k in range(4):
        vent(m, y0 + 1.2 + k * 1.6, h + 1.43, 0.25, 0.14)
    for k in range(8):
        box(x1 - 0.02, y0 + 1.0 * k - 0.09, x1 + 0.14, y0 + 1.0 * k + 0.09, 0, h, "frame", 0)
    windows("R", x1, y0 + 0.2, y1 - 0.2, 1.5, 0.4, 14, "sky")
    on("R", x1, 0.9, 2.05, 6.8, 0.12, "orange", 0.05)
    on("L", y0, m, 2.05, 3.6, 0.12, "orange", 0.05)
    seams("L", y0, x0, x1, 0.35, 2.05, 8)
    # open gate with glowing steel
    on("L", y0, m, 0, 1.9, 1.62, "frame", 0.12)
    on("L", y0, m, 0, 1.6, 1.42, "coal", 0.13)
    on("L", y0, m, 0.12, 1.3, 0.55, "hot", 0.14)
    for k in range(5):  # glowing bars roll out
        box(
            m - 0.62,
            y0 - 0.55 - k * 0.32,
            m + 0.62,
            y0 - 0.41 - k * 0.32,
            0.2,
            0.32,
            "hot" if k < 3 else "red",
            0.02,
        )
    box(m - 0.75, y0 - 2.1, m - 0.66, y0 - 0.1, 0, 0.26, "orange", 0)
    box(m + 0.66, y0 - 2.1, m + 0.75, y0 - 0.1, 0, 0.26, "orange", 0)
    # blast furnace
    x, y = 1.55, 2.5
    drum(x, y, 1.15, 0, 0.45, "concrete")
    lathe(
        x,
        y,
        [(0.85, 0.45), (0.95, 1.1), (0.98, 1.6), (0.62, 3.1), (0.45, 3.5), (0.45, 3.9), (0.15, 4.15)],
        "rust",
        36,
    )
    for z, r in ((1.1, 0.98), (1.65, 0.99), (2.3, 0.84), (3.1, 0.66)):
        drum(x, y, r + 0.03, z - 0.05, z + 0.05, "frame", 36)
    drum(x, y, 1.32, 1.72, 1.78, "steel", 36)
    ring_rail(x, y, 1.3, 1.78)
    drum(x, y, 0.95, 3.12, 3.17, "steel", 36)
    ring_rail(x, y, 0.93, 3.17, sides=14)
    for k in range(10):
        a = math.tau * k / 10
        pipe(
            [
                (x + 1.25 * math.cos(a), y + 1.25 * math.sin(a), 0.4),
                (x + 1.25 * math.cos(a), y + 1.25 * math.sin(a), 1.72),
            ],
            0.04,
            "frame",
        )
    box(x + 0.7, y - 0.35, x + 1.0, y + 0.0, 0.5, 0.95, "hot", 0)
    box(x - 0.3, y - 1.02, x + 0.15, y - 0.8, 0.5, 0.95, "hot", 0)
    pipe([(x, y, 4.1), (x, y, 4.6), (x + 1.4, y + 0.9, 4.6), (x + 1.95, y + 1.25, 2.3)], 0.15, "steel", 0.35)
    # dust catcher and hot stoves
    lathe(3.5, 3.75, [(0.2, 0.5), (0.55, 1.1), (0.55, 2.1), (0.2, 2.5)], "steel", 28)
    for k in range(4):
        a = math.tau * (k + 0.5) / 4
        pipe(
            [
                (3.5 + 0.5 * math.cos(a), 3.75 + 0.5 * math.sin(a), 0),
                (3.5 + 0.5 * math.cos(a), 3.75 + 0.5 * math.sin(a), 1.3),
            ],
            0.045,
            "frame",
        )
    for k in range(3):
        sx, sy = 3.75, 2.45 - k * 0.92
        lathe(sx, sy, [(0.38, 0), (0.38, 2.2), (0.27, 2.45), (0.06, 2.56)], "panel", 28)
        drum(sx, sy, 0.39, 1.75, 1.9, "orange", 28)
        pipe([(sx - 0.3, sy, 0.8), (sx - 1.0, sy, 0.8)], 0.08, "steel")
    pipe([(2.75, 2.5, 0.8), (2.75, 0.55, 0.8)], 0.12, "steel")
    chimney(0.1, 4.25, 0.3, 6.1)
    chimney(1.0, 4.4, 0.27, 5.2)
    # ore and coal with the belt up to the furnace
    for yy, mat, s in ((-1.35, "ore", 3), (-3.0, "coal", 5)):
        for a in ((2.35, yy - 0.85, 4.6, yy - 0.75), (4.5, yy - 0.8, 4.6, yy + 0.8)):
            box(*a, 0, 0.4, "concrete")
        heap(3.4, yy, 0.85, 0.85, mat, s)
    belt((2.3, -1.5, 0.35), (1.6, 1.75, 3.15), 0.34, 3)
    # coils of steel
    for k in range(3):
        for j in range(2):
            cx, cy = 0.35 + j * 0.75, -4.0 + k * 0.62
            pipe([(cx - 0.24, cy, 0.27), (cx + 0.24, cy, 0.27)], 0.27, "steel")
            pipe([(cx + 0.235, cy, 0.27), (cx + 0.25, cy, 0.27)], 0.11, "coal")
    truck(0.45, -1.4, "red")
    lamp(1.9, -4.4, (-0.35, 0))
    lamp(-0.3, -3.3)
    lawn(-4.75, -4.7, -4.1, -3.2, [(-4.4, -4.3), (-4.4, -3.6)])


def cement_mill():
    plot()
    road(-4.8, -3.6, 4.8, -2.4)
    for k in range(8):
        box(-4.5 + k * 1.2, -3.03, -3.9 + k * 1.2, -2.97, 0.012, 0.016, "line", 0)
    # four silos with a gallery on top
    for x, y in ((-3.6, 0.3), (-2.0, 0.3), (-3.6, 1.95), (-2.0, 1.95)):
        lathe(x, y, [(0.76, 0), (0.76, 3.5), (0.7, 3.6)], "concrete")
        for z in (0.9, 1.8, 2.7):
            drum(x, y, 0.772, z, z + 0.04, "roof")
        drum(x, y, 0.785, 3.1, 3.32, "teal")
        ring_rail(x, y, 0.72, 3.6, "frame", 14)
    box(-4.0, 0.75, -1.6, 1.5, 3.6, 4.35, "white")
    windows("L", 0.75, -3.8, -1.8, 3.85, 0.25, 7)
    windows("R", -1.6, 0.85, 1.4, 3.85, 0.25, 2)
    box(-4.08, 0.67, -1.52, 1.58, 4.35, 4.43, "teal")
    ladder(-1.2, 0.35, 0, 3.7)
    for x in (-3.6, -2.0):  # loading spouts below the silos
        box(x - 0.3, -0.75, x + 0.3, -0.35, 0.9, 1.35, "teal")
        lathe(x, -0.62, [(0.07, 0.55), (0.16, 0.9)], "steel", 16)
    # preheater tower
    tower(0.3, 2.7, 1.9, 4.2, 5.4, 5)
    for k in range(4):
        z = 1.35 + k * 1.08
        x, y = (0.8, 3.1) if k % 2 else (1.4, 3.75)
        lathe(x, y, [(0.08, z - 0.55), (0.36, z), (0.36, z + 0.38), (0.2, z + 0.46)], "steel", 24)
        lathe(
            x + (0.6 if k % 2 else -0.6),
            y,
            [(0.06, z - 0.35), (0.24, z), (0.24, z + 0.3), (0.12, z + 0.36)],
            "white",
            20,
        )
    pipe([(1.1, 3.4, 5.4), (1.1, 3.4, 5.9), (-0.6, 3.9, 5.9), (-0.6, 3.9, 0.5)], 0.17, "steel", 0.4)
    # the kiln, a long sloping turning pipe
    a, b = Vector((1.4, 2.7, 1.45)), Vector((1.4, -1.2, 0.95))
    pipe([a, b], 0.36, "rust")
    for t in (0.12, 0.45, 0.8):
        p = a.lerp(b, t)
        pipe([p - Vector((0, 0.07, 0)), p + Vector((0, 0.07, 0))], 0.45, "steel")
        box(0.95, p.y - 0.2, 1.85, p.y + 0.2, 0, p.z - 0.4, "concrete")
    box(0.9, -1.9, 1.9, -1.1, 0, 1.5, "panel")
    box(0.84, -1.96, 1.96, -1.04, 1.5, 1.6, "teal")
    on("L", -1.9, 1.4, 0.35, 0.5, 0.5, "hot", 0.03)
    on("R", 1.9, -1.5, 0, 0.36, 0.8, "teal", 0.05)
    # mill hall on the right
    house(2.7, -1.7, 4.5, 2.2, 1.9, "concrete", "teal", panels=6)
    windows("R", 4.5, -1.3, 1.8, 1.25, 0.34, 9)
    windows("L", -1.7, 2.95, 4.25, 1.25, 0.34, 4)
    gate("L", -1.7, 3.6, 0.95, 1.0)
    gate("R", 4.5, 1.2, 0.8, 0.95)
    fan(3.3, 1.4, 1.95)
    fan(3.9, 1.4, 1.95)
    for k in range(3):
        vent(3.2 + k * 0.4, -0.9, 1.95, 0.35)
    box(3.1, -0.4, 4.1, 0.5, 1.93, 2.35, "white")
    # stone store with its belt
    heap(3.55, 3.75, 0.95, 1.15, "gravel", 2)
    belt((2.9, 3.75, 0.5), (1.95, 3.5, 2.2), 0.3, 1)
    belt((0.9, -0.9, 1.3), (-1.5, 1.05, 3.65), 0.34, 2)
    chimney(-4.2, 4.0, 0.27, 4.9, "concrete", "teal")
    # bag filter
    box(-2.6, 3.2, -1.1, 4.3, 0.7, 1.9, "panel")
    for x in (-2.25, -1.85, -1.45):
        lathe(x, 3.2, [(0.05, 0.3), (0.18, 0.75)], "steel", 16)
        box(x - 0.15, 3.3, x + 0.15, 4.2, 1.9, 2.05, "white")
    for x, y in ((-2.55, 3.25), (-1.15, 3.25), (-1.15, 4.25)):
        pipe([(x, y, 0), (x, y, 0.8)], 0.05, "frame")
    pipe([(-2.6, 3.8, 1.5), (-3.6, 3.9, 1.5), (-4.1, 4.0, 1.5)], 0.14, "steel", 0.2)
    truck(-2.3, -3.25, "teal", "x")
    truck(2.6, -2.75, "white", "x")
    for k in range(3):
        crates(-0.2 + k * 1.05, -4.55, 3, 2, 2, "concrete", 0.26)
    lawn(-4.7, -4.7, -1.0, -4.0, [(-4.4, -4.4), (-3.7, -4.3), (-1.4, -4.4)])
    tree(-2.6, -4.35, 1.2)
    lawn(3.6, -4.7, 4.7, -4.0, [(4.3, -4.3)])
    lamp(3.4, -4.0, (0, 0.35))
    lamp(-0.6, -2.1, (0, -0.35))


def medicine_lab():
    plot()
    lawn(-4.65, -4.65, 4.65, -3.1, [(-4.2, -4.2), (-3.5, -4.3), (3.6, -4.2), (4.2, -4.3), (0.9, -4.3)])
    lawn(3.2, -2.9, 4.65, 4.65, [(4.2, 0.2), (4.2, 3.2), (3.7, 4.1), (4.2, -2.2)])
    box(-1.4, -4.8, 0.1, -2.6, 0.075, 0.085, "paving", 0)
    # main wing, rounded, with bands of glass
    rounded(-4.3, -2.3, 2.3, 0.9, 0.9, 0, 0.2, "frame")
    for k in range(3):
        z = 0.2 + k * 0.82
        rounded(-4.24, -2.24, 2.24, 0.84, 0.85, z, z + 0.46, "glass" if k else "sky", 0)
        rounded(-4.3, -2.3, 2.3, 0.9, 0.9, z + 0.44, z + 0.82, "white", 0.03)
        rounded(-4.32, -2.32, 2.32, 0.92, 0.9, z + 0.5, z + 0.54, "teal", 0)
        for j in range(16):
            on("L", -2.24, -3.4 + j * 0.32, z, 0.035, 0.45, "white", 0.03)
        for j in range(5):
            on("R", 2.24, -1.4 + j * 0.32, z, 0.035, 0.45, "white", 0.03)
    rounded(-4.1, -2.1, 2.1, 0.7, 0.75, 2.66, 2.69, "roof", 0)
    # entrance with a canopy and the green cross
    rounded(-1.75, -3.0, 0.45, -2.0, 0.3, 0.85, 0.98, "white")
    box(-1.3, -2.38, 0.0, -2.2, 0.05, 0.85, "sky")
    for x in (-1.55, 0.25):
        pipe([(x, -2.8, 0), (x, -2.8, 0.86)], 0.04, "steel")
    on("L", -2.3, -0.65, 2.02, 0.2, 0.6, "green", 0.09)
    on("L", -2.3, -0.65, 2.22, 0.6, 0.2, "green", 0.092)
    # production wing behind, with a barrel roof of glass
    x0, x1, y0, y1 = -3.9, -0.5, 1.2, 4.5
    box(x0, y0, x1, y1, 0, 2.9, "white")
    arc = [
        (x0 + (x1 - x0) * (0.5 - 0.5 * math.cos(math.pi * k / 16)), 2.9 + 1.0 * math.sin(math.pi * k / 16))
        for k in range(17)
    ]
    profile(arc, y0 + 0.02, y1, "sky", edge=0)
    big = [(m + (x - m) * 1.03, z * 1.0 + 0.05) for x, z in arc for m in ((x0 + x1) / 2,)]
    for k in range(5):
        y = y0 + (y1 - y0) * k / 4
        profile([(big[0][0], 2.86), *big, (big[-1][0], 2.86)], y - 0.09, y + 0.09, "white", edge=0.01)
    windows("R", x1, y0 + 0.3, y1 - 0.3, 1.9, 0.6, 8)
    # laboratories on the right with clean-air plant
    house(0.1, 1.5, 2.6, 4.4, 1.9, "white", "teal", panels=5)
    windows("R", 2.6, 1.8, 4.1, 1.0, 0.45, 7)
    on("R", 2.6, 2.95, 0.55, 2.3, 0.05, "glow", 0.04)
    for k in range(3):
        fan(0.8, 2.1 + k * 0.85, 1.95, 0.6)
    for k in range(4):
        vent(1.9, 2.0 + k * 0.6, 1.95, 0.55, 0.1)
    pipe([(1.1, 2.1, 2.15), (1.5, 2.1, 2.15), (1.5, 3.9, 2.15), (1.1, 3.9, 2.15)], 0.08, "steel", 0.12)
    # roof of the main wing
    for k in range(3):
        solar(-3.3 + k * 1.25, -0.2, 2.68, 1.1, 0.75)
        solar(-3.3 + k * 1.25, -1.25, 2.68, 1.1, 0.75)
    lathe(1.1, -0.7, [(0.75, 2.66), (0.75, 2.86)], "white")
    ball(1.1, -0.7, 2.86, 0.66, "sky", 0.75)
    # tanks for solvents
    for k in range(3):
        lathe(3.0, -1.9 + k * 0.75, [(0.27, 0), (0.27, 1.15), (0.16, 1.3), (0.04, 1.34)], "steel", 24)
        drum(3.0, -1.9 + k * 0.75, 0.28, 0.75, 0.85, "teal", 24)
    pipe([(3.0, -1.9, 1.3), (3.0, -1.9, 1.5), (3.0, -0.4, 1.5), (2.2, -0.4, 1.5)], 0.05, "steel", 0.1)
    for x, y in ((-3.0, -3.8), (2.2, -3.8), (4.0, 1.6), (3.9, -1.0), (-4.5, 4.4)):
        tree(x, y, 1.35)
    lamp(-1.7, -3.4, (0.3, 0))
    lamp(0.45, -4.3, (-0.3, 0))


def consumer_workshop():
    plot()
    road(-4.8, -4.8, 4.8, -3.3)
    for k in range(8):
        box(-4.5 + k * 1.2, -4.08, -3.9 + k * 1.2, -4.02, 0.012, 0.016, "line", 0)
    # workshop hall with a saw-tooth roof
    x0, x1, y0, y1, h = -4.2, 1.2, -1.6, 4.3, 1.9
    box(x0, y0, x1, y1, 0, h, "brick")
    box(x0 - 0.05, y0 - 0.05, x1 + 0.05, y1 + 0.05, 0, 0.2, "concrete")
    teeth = 4
    for k in range(teeth):
        a, b = x0 + (x1 - x0) * k / teeth, x0 + (x1 - x0) * (k + 1) / teeth
        profile([(a, h), (b, h), (b, h + 1.0), (b - 0.08, h + 1.05), (a, h + 0.06)], y0, y1, "panel")
        windows("R", b, y0 + 0.25, y1 - 0.25, h + 0.22, 0.6, 12, "sky")
        pipe([(a, y0 - 0.03, h + 0.06), (b, y0 - 0.03, h + 1.03), (b, y0 - 0.03, h)], 0.05, "white")
        for j in range(1, 12):
            y = y0 + (y1 - y0) * j / 12
            pipe([(a + 0.1, y, h + 0.14), (b - 0.1, y, h + 1.03)], 0.014, "frame")
    for z in (0.5, h - 0.1):
        on("L", y0, (x0 + x1) / 2, z, x1 - x0, 0.06, "white", 0.03)
    for k in range(5):
        on("L", y0, x0 + (x1 - x0) * k / 4, 0.2, 0.16, h - 0.2, "concrete", 0.07)
    windows("L", y0, x0 + 0.25, x0 + 1.15, 0.75, 0.75, 3, "sky", "white")
    windows("L", y0, x0 + 4.3, x0 + 5.2, 0.75, 0.75, 3, "sky", "white")
    for k, m in ((1, "teal"), (2, "orange")):
        at = x0 + (x1 - x0) * (k + 0.5) / 4
        gate("L", y0, at, 0.85, 1.1, m, "white", False)
        profile([(y0 - 0.55, 1.3), (y0, 1.55), (y0, 1.62), (y0 - 0.55, 1.37)], at - 0.6, at + 0.6, m, "x", 0)
        box(at - 0.55, y0 - 0.6, at + 0.55, y0, 0, 0.14, "concrete")
    windows("R", x1, 2.4, 4.0, 0.75, 0.75, 5, "sky", "white")
    # shop and offices on the right
    house(1.6, -2.0, 4.3, 1.4, 1.75, "white", "orange", panels=4)
    windows("L", -2.0, 1.85, 4.05, 0.25, 0.75, 6, "sky", "white")
    windows("R", 4.3, -1.7, 1.1, 0.25, 0.75, 7, "sky", "white")
    windows("R", 4.3, -1.7, 1.1, 1.25, 0.28, 7, "glass", "white")
    for k in range(9):  # striped awning
        a = 1.7 + k * 0.28
        profile(
            [(-2.6, 1.05), (-2.0, 1.32), (-2.0, 1.38), (-2.6, 1.11)],
            a,
            a + 0.28,
            "orange" if k % 2 else "white",
            "x",
            0,
        )
    # the sign on the roof: a shopping bag
    box(3.75, -1.85, 3.95, -0.95, 1.9, 2.75, "teal", 0.03)
    pipe(
        [(3.97, -1.62, 2.55), (3.97, -1.62, 2.98), (3.97, -1.18, 2.98), (3.97, -1.18, 2.55)],
        0.035,
        "white",
        0.16,
    )
    solar(2.4, 0.8, 1.8, 1.1, 0.75)
    solar(2.4, -0.2, 1.8, 1.1, 0.75)
    fan(3.6, 0.7, 1.8, 0.55)
    # yard with goods
    crates(1.9, 2.2, 3, 2, 3, "wood", 0.32)
    crates(3.3, 2.2, 3, 2, 2, "teal", 0.32)
    crates(1.9, 3.4, 2, 3, 2, "orange", 0.32)
    crates(3.2, 3.4, 3, 3, 3, "wood", 0.32)
    crates(-3.9, -2.9, 2, 2, 2, "wood", 0.3)
    truck(-0.6, -3.72, "orange", "x")
    truck(3.4, -4.45, "teal", "x")
    lathe(-4.55, 2.0, [(0.2, 0), (0.17, 3.9)], "brick", 20)
    drum(-4.55, 2.0, 0.22, 3.75, 3.95, "concrete", 20)
    lawn(1.5, -3.15, 4.65, -2.85, [(1.8, -3.0), (4.3, -3.0)])
    tree(3.0, -3.0, 1.0)
    lawn(4.55, -2.6, 4.72, 1.4)
    lamp(1.3, -3.1, (0, -0.35))
    lamp(-4.4, -3.1, (0, -0.35))


BUILDINGS = {f.__name__: f for f in (fuel_works, steel_mill, cement_mill, medicine_lab, consumer_workshop)}


# --- bridges

BAY, HALF = (
    3.0,
    1.4,
)  # one arch along the road, and half the road; 1 unit is 5.7 units of the client's plan
ARCHES = (2, 3, 4, 5, 6, 8)
SHARP = 30  # pixels of a unit


def bridge(arches: int, way: str) -> None:
    """A stone bridge round the origin. Its road is left open, so that the road below shows through.

    `way` is the direction of the road, x or y. Points are (along the road, toward the viewer, height).
    """
    long, deep = arches * BAY, -1.15

    def at(a, c, z):
        return (a - long / 2, -c, z) if way == "x" else (c, a - long / 2, z)

    def part(a0, c0, a1, c1, low, high, material, edge=0.02):
        (x0, y0, _), (x1, y1, _) = at(a0, c0, 0), at(a1, c1, 0)
        return box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1), low, high, material, edge)

    def slab(shape, c0, c1, material):
        shape = [(a - long / 2, z) for a, z in shape]
        ends = sorted((-c0, -c1)) if way == "x" else (c0, c1)
        return profile(shape, *ends, material, "y" if way == "x" else "x", 0)

    # the side with its arches, and walls that run out into the banks
    under, arch = [(0, -0.1), (0.75, deep)], []
    for k in range(arches):
        a = k * BAY + (0.95 if k == 0 else 0.34)
        b = (k + 1) * BAY - (0.95 if k == arches - 1 else 0.34)
        curve = [
            ((a + b) / 2 - (b - a) / 2 * math.cos(t), deep + 0.82 * math.sin(t))
            for t in (math.pi * j / 20 for j in range(21))
        ]
        arch.append(curve)
        under += [(a, deep), *curve[1:-1], (b, deep)]
    under += [(long - 0.75, deep), (long, -0.1)]
    slab([(0, 0.02), *under, (long, 0.02)], HALF + 0.02, HALF + 0.34, "concrete")
    slab([(0.6, 0), (1.0, deep), (long - 1.0, deep), (long - 0.6, 0)], HALF - 0.3, HALF - 0.1, "deep")
    for curve in arch:  # a rim of cut stones round every arch
        for one, two in zip(curve, curve[1:], strict=False):
            pipe([at(one[0], HALF + 0.35, one[1]), at(two[0], HALF + 0.35, two[1])], 0.055, "curb")
    slab([(0, -0.02), (0, -0.13), (long, -0.13), (long, -0.02)], HALF + 0.3, HALF + 0.42, "curb")
    for c in (HALF, -HALF - 0.3):  # railings on both sides
        part(0, c, long, c + 0.3, 0, 0.3, "concrete")
        part(-0.02, c - 0.03, long + 0.02, c + 0.33, 0.3, 0.37, "curb")
        for h in (0.5, 0.62):
            pipe([at(0.1, c + 0.15, h), at(long - 0.1, c + 0.15, h)], 0.026, "orange")
        for k in range(arches * 4 + 1):
            a = 0.1 + (long - 0.2) * k / (arches * 4)
            pipe([at(a, c + 0.15, 0.3), at(a, c + 0.15, 0.63)], 0.024, "frame")
        for a in (0.0, long):  # heavy ends
            part(a - 0.2, c - 0.08, a + 0.2, c + 0.38, -0.1, 0.72, "concrete", 0.04)
            part(a - 0.25, c - 0.13, a + 0.25, c + 0.43, 0.72, 0.8, "curb", 0.02)
            part(a - 0.205, c - 0.085, a + 0.205, c + 0.385, 0.5, 0.58, "orange", 0)
    for k in range(arches):
        a = (k + 0.5) * BAY
        part(a - 0.4, HALF + 0.3, a + 0.4, HALF + 0.325, 0.12, 0.18, "glow", 0)
    for k in range(1, arches):  # piers with a pointed foot that parts the water
        a, c = k * BAY, HALF + 0.3
        for wide, reach, low, high, material in (
            (0.36, 0.5, deep - 0.12, deep + 0.12, "concrete"),
            (0.26, 0.36, deep + 0.12, -0.42, "concrete"),
            (0.32, 0.42, -0.42, -0.3, "curb"),
        ):
            foot = [(a - wide, c), (a - wide, c + reach * 0.4), (a, c + reach)]
            foot += [(a + wide, c + reach * 0.4), (a + wide, c)]
            solid([at(*q, 0)[:2] for q in foot], low, high, material)
        for side in (HALF - 0.02, -HALF - 0.32):
            part(a - 0.17, side, a + 0.17, side + 0.36, 0, 0.5, "concrete", 0.03)
            part(a - 0.21, side - 0.03, a + 0.21, side + 0.39, 0.5, 0.57, "curb")
        if arches < 4 or k % 2 == 1:
            side = -HALF - 0.15
            top = [at(a, side, 0.5), at(a, side, 1.95), at(a, side + 0.55, 2.02)]
            pipe(top, 0.035, "frame", 0.12)
            part(a - 0.07, side + 0.4, a + 0.07, side + 0.66, 1.97, 2.03, "lamp", 0)
    # the road itself: a hole in the picture
    part(-1, -HALF, long + 1, HALF, -0.02, 0, "asphalt", 0).is_holdout = True


def size_of(arches: int) -> tuple[int, int]:
    """Pixels of one picture, as in the client's roads.gd. The middle of the bridge is in its middle."""
    return 64 * arches + 102, 36 * arches + 150


def draw_bridges() -> Image.Image:
    """One picture: a row for each length, with the roads to the lower right and to the upper right."""
    sizes = [size_of(n) for n in ARCHES]
    sheet = Image.new("RGBA", (2 * max(w for w, _ in sizes), sum(h for _, h in sizes)))
    top = 0
    for arches, (wide, high) in zip(ARCHES, sizes, strict=True):
        for n, way in enumerate("xy"):
            scene = studio()
            scene.render.resolution_x, scene.render.resolution_y = 3 * wide, 3 * high
            scene.camera.data.ortho_scale, scene.camera.data.shift_y = wide / SHARP, 0
            bridge(arches, way)
            sheet.paste(shoot(scene).resize((wide, high), Image.LANCZOS), (n * wide, top))
        top += high
    return sheet


# --- taking the picture


def studio():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.use_denoising = 96, True
    kinds = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            kinds.compute_device_type = kind
        except TypeError:
            continue
        kinds.get_devices()
        for d in kinds.devices:
            d.use = d.type == kind
        scene.cycles.device = "GPU"
        break
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = FINE
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = "PNG", "RGBA"
    scene.view_settings.view_transform = "Standard"
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.type, camera.data.ortho_scale = "ORTHO", 10 * math.sqrt(2)
    camera.data.shift_y = 1 / 6  # the middle of the plot lies at two thirds of the height
    rise = math.asin(FLAT)
    toward = Vector((math.cos(rise) / math.sqrt(2), -math.cos(rise) / math.sqrt(2), math.sin(rise)))
    camera.location = toward * 60
    camera.data.clip_end = 200
    camera.rotation_euler = toward.to_track_quat("Z", "Y").to_euler()
    for name, way, power, soft, colour in (
        ("sun", (-0.35, -1.0, 1.15), 3.1, 0.06, (1.0, 0.95, 0.87)),
        ("fill", (1.0, -0.3, 0.6), 0.85, 0.8, (0.85, 0.92, 1.0)),
    ):
        light = bpy.data.lights.new(name, "SUN")
        light.energy, light.angle, light.color = power, soft, colour
        thing = bpy.data.objects.new(name, light)
        thing.rotation_euler = Vector(way).to_track_quat("Z", "Y").to_euler()
        scene.collection.objects.link(thing)
    world = scene.world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.78, 0.88, 1, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    # thin dark outlines
    scene.render.use_freestyle = True
    lines = bpy.context.view_layer.freestyle_settings
    lines.crease_angle = math.radians(130)
    drawn = lines.linesets[0] if lines.linesets else lines.linesets.new("lines")
    drawn.select_silhouette = drawn.select_border = drawn.select_crease = True
    drawn.linestyle = bpy.data.linestyles.new("lines")
    drawn.linestyle.color, drawn.linestyle.alpha = (0.03, 0.035, 0.045), 0.6
    drawn.linestyle.thickness = 1.3
    return scene


def shoot(scene) -> Image.Image:
    with tempfile.TemporaryDirectory() as folder:
        scene.render.filepath = str(Path(folder, "picture.png"))
        bpy.ops.render.render(write_still=True)
        picture = Image.open(scene.render.filepath).convert("RGBA")
    return ImageEnhance.Color(picture).enhance(0.84)  # as muted as the painted pictures


def draw(name: str) -> Image.Image:
    scene = studio()
    BUILDINGS[name]()
    return shoot(scene)


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("names", nargs="*", default=[*BUILDINGS, "bridge"])
    args.add_argument("--large", type=Path, help="keep the large pictures here and do not touch the game")
    opt = args.parse_args()
    for name in opt.names:
        picture = draw_bridges() if name == "bridge" else draw(name)
        if not opt.large and name != "bridge":
            picture = picture.resize((WIDE, WIDE), Image.LANCZOS)
        if not opt.large:
            picture = picture.filter(ImageFilter.UnsharpMask(0.8, 40, 0))
        picture.save((opt.large or TO) / f"{name}.png", optimize=True)
        print("drawn", name, flush=True)
