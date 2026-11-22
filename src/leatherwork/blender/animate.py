"""Blender (headless): animate a leatherwork scene from its Pattern on a hide to the finished Item.

Usage: blender -b --factory-startup --python animate.py -- <scene.json> <out_dir> <WxH> <step>

Reads only the scene JSON (`leatherwork scene --schema`); every position comes from it. Writes
out_dir/frame_NNNN.png (every <step>th frame), out_dir/key_NN.png (the last frame of each
phase) and out_dir/keys.json (per key frame: caption, camera position in mm). Runs inside
Blender's Python, so it is outside pyright's include; keep logic here to placing what the scene
says, and compute geometry in the engine.
"""

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

S = 0.1
"""Blender units per mm: 1 unit = 10 mm keeps camera distances in a comfortable range."""
HOLE_RADIUS_MM = 0.55
CARD_COLOURS = [
    (0.85, 0.85, 0.9),
    (0.15, 0.15, 0.17),
    (0.1, 0.45, 0.25),
    (0.75, 0.55, 0.1),
    (0.6, 0.08, 0.1),
    (0.05, 0.2, 0.55),
]
CONTENT_NOUNS = {"id-1-card": ("card", "cards")}


def flat_pose(piece):
    """Location and rotation (Blender units) of a Piece whose mesh is built in the Design frame."""
    return Vector((0.0, 0.0, piece["assembled"]["z"] * S)), (0.0, 0.0, 0.0)


def wrap_pose(piece):
    """A wrapped Piece's mesh is bent into its world place by its "bent" shape key (`strip`),
    so the object itself comes to rest at the Item's centre, unturned."""
    return Vector((0.0, 0.0, 0.0)), (0.0, 0.0, 0.0)


POSES = {"flat": flat_pose, "wrap": wrap_pose}
"""Assembled form -> pose. A form not listed here is an error, never skipped."""


def check_forms(scene):
    for piece in scene["pieces"]:
        form = piece["assembled"].get("form")
        if form not in POSES:
            raise ValueError(
                f"Piece {piece['name']!r}: assembled form {form!r} is not one animate renders "
                f"(it renders: {', '.join(sorted(POSES))}); add a pose for it in {__file__}"
            )
    for content in scene["contents"]:
        if content["type"] not in CONTENT_NOUNS:
            raise ValueError(f"Contents type {content['type']!r} is not one animate renders")


def plural(n, one, many):
    return f"{n} {one if n == 1 else many}"


def material(name, colour, rough=0.6, bump=True, emit=None, metallic=0.0):
    m = bpy.data.materials.new(name)
    if hasattr(m, "use_nodes"):
        m.use_nodes = True
    nodes = m.node_tree.nodes
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*colour, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*emit, 1)
        bsdf.inputs["Emission Strength"].default_value = 2.0
    if bump:
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 220
        noise.inputs["Detail"].default_value = 8
        bumped = nodes.new("ShaderNodeBump")
        bumped.inputs["Strength"].default_value = 0.25
        m.node_tree.links.new(noise.outputs["Fac"], bumped.inputs["Height"])
        m.node_tree.links.new(bumped.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def key(obj, path, frame, value):
    setattr(obj, path, value)
    obj.keyframe_insert(data_path=path, frame=frame)


def shown_between(obj, first, last):
    """Render `obj` only from frame `first` to `last` inclusive."""
    for frame, hidden in ((0, True), (first, False), (last + 1, True)):
        key(obj, "hide_render", frame, hidden)


def slab(name, polygons, thickness_mm, mat):
    """Extrude polygons (Blender units, z=0: an outline, then any cutouts) up by
    `thickness_mm`."""
    bm = bmesh.new()
    if len(polygons) == 1:
        faces = [bm.faces.new([bm.verts.new((x, y, 0.0)) for x, y in polygons[0]])]
    else:
        edges = []
        for polygon in polygons:
            verts = [bm.verts.new((x, y, 0.0)) for x, y in polygon]
            edges += [bm.edges.new((v, verts[i - 1])) for i, v in enumerate(verts)]
        faces = bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=edges)
        faces = [f for f in faces["geom"] if isinstance(f, bmesh.types.BMFace)]
    for face in faces:
        if face.normal.z < 0:
            face.normal_flip()
    top = bmesh.ops.extrude_face_region(bm, geom=faces)
    lifted = [v for v in top["geom"] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=lifted, vec=(0, 0, thickness_mm * S))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = link(bpy.data.objects.new(name, mesh))
    obj.data.materials.append(mat)
    return obj


def strip(name, flat, bent, thickness_mm, mat):
    """A wrapped Piece: quads between its rulings, built flat (Blender units, mid-surface at
    half its thickness) with a "bent" shape key holding the same rulings in their world place."""
    mesh = bpy.data.meshes.new(name)
    verts = [co for ruling in flat for co in ruling]
    faces = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(len(flat) - 1)]
    mesh.from_pydata(verts, [], faces)
    obj = link(bpy.data.objects.new(name, mesh))
    obj.data.materials.append(mat)
    solid = obj.modifiers.new("thickness", "SOLIDIFY")
    solid.thickness = thickness_mm * S
    solid.offset = 0.0
    obj.shape_key_add(name="flat")
    shape = obj.shape_key_add(name="bent", from_mix=False)
    for point, co in zip(shape.data, [co for ruling in bent for co in ruling], strict=True):
        point.co = co
    return obj, shape


def polyline(name, points, bevel_mm, mat, cyclic=False):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.bevel_depth = bevel_mm * S
    data.bevel_resolution = 2
    spline = data.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for point, co in zip(spline.points, points, strict=True):
        point.co = (*co, 1)
    spline.use_cyclic_u = cyclic
    obj = link(bpy.data.objects.new(name, data))
    obj.data.materials.append(mat)
    return obj


def draw_on(curve, first, last):
    key(curve.data, "bevel_factor_end", first, 0.0)
    key(curve.data, "bevel_factor_end", last, 1.0)


class Timeline:
    """Phases in order, each a caption over a frame range."""

    def __init__(self):
        self.phases = []
        self.end = 0

    def add(self, caption, frames):
        start = self.end + 1
        self.end += frames
        self.phases.append((start, self.end, f"{len(self.phases) + 1}  {caption}"))
        return start


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :]
    scene_data = json.loads(Path(argv[0]).read_text())
    out_dir = Path(argv[1])
    width, height = (int(v) for v in argv[2].split("x"))
    step = int(argv[3])
    check_forms(scene_data)

    pieces = scene_data["pieces"]
    runs = scene_data["stitch_runs"]
    contents = scene_data["contents"]
    n_holes = sum(len(p["holes"]) for p in pieces)

    # Frames: the assembled Item's centre is the world origin; the hide is centred under it.
    assembled = [
        xy
        for p in pieces
        for xy in (
            [(x, -y) for ruling in p["assembled"]["bent"] for x, y, _ in ruling]
            if p["assembled"]["form"] == "wrap"
            else p["outline"]
        )
    ]
    xs = [x for x, _ in assembled]
    ys = [y for _, y in assembled]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    size = max(max(xs) - min(xs), max(ys) - min(ys)) * S
    hide_w, hide_h = scene_data["hide"]["width"], scene_data["hide"]["height"]
    page_cx, page_cy = hide_w / 2, hide_h / 2

    def design(x, y, z_mm=0.0):
        return Vector(((x - cx) * S, -(y - cy) * S, z_mm * S))

    def world(point):
        x, y, z = point
        return Vector(((x - cx) * S, (y + cy) * S, z * S))

    def on_hide(piece):
        dx, dy = piece["hide_offset"]
        return Vector(((dx - page_cx + cx) * S, -(dy - page_cy + cy) * S, 0.0))

    # Timeline, sized by what the scene holds; phases the Item doesn't need are left out.
    t = Timeline()
    names = ", ".join(p["name"] for p in pieces)
    t_layout = t.add(f"Pattern laid out on the hide: {plural(len(pieces), 'Piece', 'Pieces')}", 45)
    cut_each = 20
    t_cut = t.add(f"Cut out {names}", cut_each * len(pieces) + 30)
    t_punch = None
    if n_holes:
        t_punch = t.add(
            f"Punch {plural(n_holes, 'stitch hole', 'stitch holes')}"
            f" ({scene_data['pitch']:g} mm Pitch)",
            50,
        )

    def pose(piece):
        return POSES[piece["assembled"]["form"]](piece)

    order = sorted(pieces, key=lambda p: pose(p)[0].z)
    wrapped = [p["name"] for p in pieces if p["assembled"]["form"] == "wrap"]
    assembly = (
        f"Bend {', '.join(wrapped)} round until its ends meet; join"
        if wrapped
        else "Assemble in Layer Order:"
    )
    t_assemble = t.add(f"{assembly} {', '.join(p['name'] for p in order)}", 15 * len(pieces) + 40)
    t_stitch = None
    if runs:
        run_holes = ", ".join(
            str(len(r["front"]) // (2 if r["stitch"] == "baseball" else 1)) for r in runs
        )
        label = "one" if len(runs) == 1 else str(len(runs))
        stitches = sorted({r["stitch"] for r in runs})
        # A baseball stitch joins a hole on each side of the join, so its runs count pairs.
        counted = "hole pairs" if stitches == ["baseball"] else "holes"
        t_stitch = t.add(
            f"{' and '.join(stitches).capitalize()} stitch {label} "
            f"{'run' if len(runs) == 1 else 'runs'} ({run_holes} {counted})",
            50,
        )
    t_contents = None
    if contents:
        counts = {}
        for c in contents:
            counts[c["pocket"]] = counts.get(c["pocket"], 0) + 1
        noun = CONTENT_NOUNS[contents[0]["type"]][1]
        loaded = ", ".join(f"{pocket} {n}" for pocket, n in counts.items())
        t_contents = t.add(f"Load the {noun}: {loaded}", 8 * len(contents) + 25)
    t_finish = t.add(f"Finished: {scene_data['name']}", 60)
    # A feature can sit on any face (a thumb window in the rear layer), so the camera ends under it.
    t_back = t.add(f"Turned over: the back of the {scene_data['name']}", 60)

    scene = bpy.context.scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    scene.frame_start, scene.frame_end, scene.frame_step = 1, t.end, step
    scene.render.fps = 30

    chalk = material("chalk", (0.95, 0.95, 0.9), bump=False, emit=(0.9, 0.9, 0.85))
    hole_mat = material("hole", (0.02, 0.015, 0.01), bump=False)
    thread_mat = material("thread", (0.92, 0.88, 0.75), rough=0.4, bump=False)
    steel = material("steel", (0.8, 0.8, 0.82), rough=0.2, bump=False, metallic=1.0)

    # The hide: the Pattern's page with a ragged margin, under the Pieces.
    margin = 12.0
    corners = [(-margin, -margin), (hide_w + margin * 0.6, -margin * 0.8)]
    corners += [(hide_w + margin * 1.1, hide_h + margin * 0.7), (-margin * 1.2, hide_h + margin)]
    hide = slab(
        "hide",
        [[tuple(design(u - page_cx + cx, v - page_cy + cy).xy) for u, v in corners]],
        1.6,
        material("hide", (0.30, 0.15, 0.06)),
    )
    hide.location.z = -1.6 * S
    t_drop = t_cut + cut_each * len(pieces)
    hide.keyframe_insert("location", frame=t_drop)
    hide.location.z -= 3.0
    hide.keyframe_insert("location", frame=t_drop + 30)
    shown_between(hide, 0, t_drop + 30)

    # Knife traces each outline in turn.
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=2.5 * S, radius2=0.0, depth=16 * S)
    knife = bpy.context.active_object
    knife.name = "knife"
    knife.data.materials.append(steel)
    knife.rotation_euler = (math.pi, 0, 0)
    shown_between(knife, t_cut, t_drop)

    for i, piece in enumerate(pieces):
        thick = piece["thickness"]
        loops = [piece["outline"], *piece["cutouts"]]
        leather = material(piece["name"], tuple(piece["colour"]))
        wrap = piece["assembled"] if piece["assembled"]["form"] == "wrap" else None
        shape = None
        if wrap:
            obj, shape = strip(
                piece["name"],
                [[tuple(design(x, y, thick / 2)) for x, y in ruling] for ruling in wrap["flat"]],
                [[tuple(world(p)) for p in ruling] for ruling in wrap["bent"]],
                thick,
                leather,
            )
        else:
            obj = slab(
                piece["name"],
                [[tuple(design(x, y).xy) for x, y in loop] for loop in loops],
                thick,
                leather,
            )
        layout = on_hide(piece)

        # Pattern lines drawn on the leather, gone once the Piece is cut.
        for loop in loops:
            line = polyline(
                f"{piece['name']} line",
                [tuple(design(x, y, thick + 0.08)) for x, y in loop],
                0.35,
                chalk,
                cyclic=True,
            )
            line.parent = obj
            draw_on(line, t_layout + 4 * i, t_layout + 25 + 4 * i)
            shown_between(line, 0, t_cut + cut_each * (i + 1))

        # The knife goes round the outline, then round each cutout.
        f0 = t_cut + cut_each * i
        path = [p for loop in loops for p in [*loop, loop[0]]]
        for k, (x, y) in enumerate(path):
            knife.location = design(x, y, thick + 8) + layout
            knife.keyframe_insert("location", frame=f0 + (cut_each - 1) * k / (len(path) - 1))

        for j, (x, y) in enumerate(piece["holes"]):
            bpy.ops.mesh.primitive_cylinder_add(
                vertices=8,
                radius=HOLE_RADIUS_MM * S,
                depth=(thick + 0.12) * S,
                location=design(x, y, thick / 2),
            )
            hole = bpy.context.active_object
            hole.name = f"{piece['name']} hole {j}"
            hole.data.materials.append(hole_mat)
            hole.parent = obj
            f = t_punch + int(30 * j / len(piece["holes"])) + 4 * i
            key(hole, "scale", f - 1, (0, 0, 0))
            key(hole, "scale", f + 2, (1, 1, 1))
            if wrap:
                bend_start = t_assemble + 15 * order.index(piece)
                hole.keyframe_insert("location", frame=bend_start)
                key(hole, "location", bend_start + 38, world(wrap["holes"][j]))

        # On the hide, lifted when cut, then into its assembled pose.
        location, rotation = pose(piece)
        rank = order.index(piece)
        a0 = t_assemble + 15 * rank
        key(obj, "location", 1, layout)
        key(obj, "location", f0 + cut_each, layout)
        key(obj, "location", f0 + cut_each + 8, layout + Vector((0, 0, 6 * S)))
        obj.keyframe_insert("location", frame=a0)
        key(obj, "location", a0 + 25, location + Vector((0, 0, max(25.0, size * 2) * S)))
        key(obj, "location", a0 + 40, location)
        key(obj, "rotation_euler", a0, (0, 0, 0))
        key(obj, "rotation_euler", a0 + 20, (0.25, -0.15, 0.2 * (rank - 1)))
        key(obj, "rotation_euler", a0 + 38, rotation)
        if shape:
            key(shape, "value", a0, 0.0)
            key(shape, "value", a0 + 38, 1.0)

    for r, run in enumerate(runs):
        thread = polyline(
            f"thread {run['name']}",
            [tuple(world(p) + Vector((0, 0, 0.15 * S))) for p in run["front"]],
            0.35,
            thread_mat,
        )
        span = 40 // len(runs)
        draw_on(thread, t_stitch + span * r, t_stitch + span * (r + 1))

    for c, content in enumerate(contents):
        bpy.ops.mesh.primitive_cube_add(size=1)
        card = bpy.context.active_object
        card.name = f"{content['pocket']} {c}"
        card.data.materials.append(
            material(card.name, CARD_COLOURS[c % len(CARD_COLOURS)], rough=0.3, bump=False)
        )
        across, inward = Vector(content["across"]), Vector(content["inward"])
        normal = across.cross(inward)
        basis = Matrix((across, inward, normal)).transposed().to_4x4()
        sx, sy, sz = content["size"]
        card.rotation_euler = basis.to_euler()
        card.scale = (sx * S, sy * S, sz * 0.92 * S)
        final = world(content["centre"])
        f = t_contents + 8 * c
        key(card, "location", f, final - inward * (sy + 20) * S)
        key(card, "location", f + 14, final)
        shown_between(card, f, t.end)

    # Camera: over the hide until assembly, then three-quarter views of the Item.
    target = link(bpy.data.objects.new("target", None))
    cam = link(bpy.data.objects.new("camera", bpy.data.cameras.new("camera")))
    cam.data.lens = 40
    cam.data.clip_start = 0.1
    cam.data.clip_end = 1000
    scene.camera = cam
    cam.constraints.new("TRACK_TO").target = target
    span = max(hide_w, hide_h * 16 / 9) * S
    over = ((0, -0.41 * span, 1.35 * span), (0, 0.03 * span, 0))
    k = size / 7
    top = max(pose(p)[0].z + p["thickness"] * S for p in pieces)
    stitching = ((7 * k, -11 * k, 9 * k), (0, 0.3 * k, top / 2))
    settled = t_contents or t_finish
    held = []
    ends = [p["assembled"]["bent"][0] for p in pieces if p["assembled"]["form"] == "wrap"]
    if ends and t_stitch:
        # A wrapped Piece's ends meet on one side of the Item (a hat's back Seam): the
        # stitching is watched from that side, through to the phase's key frame.
        foot, head = (world(point) for point in ends[0])
        side = ((foot + head) / 2).to_2d().normalized()
        stitching = ((13 * k * side.x, 13 * k * side.y, 7 * k), (0, 0, top / 2))
        held = [(t_finish - 1, stitching)]
        settled = t_finish + 25
    shots = [
        (1, over),
        (t_assemble, over),
        (t_assemble + 40, ((10 * k, -17 * k, 15 * k), (0, 0, top / 2))),
        (t_stitch or t_assemble + 60, stitching),
        *held,
        (settled, ((-4 * k, -12 * k, 9 * k), (0, 0.5 * k, top / 2))),
        (t_back - 1, ((-10 * k, -7 * k, 8 * k), (0, 0.5 * k, top / 2))),
        (t_back + 25, ((-14 * k, -10 * k, top / 2), (0, 0.5 * k, top / 2))),
        (t.end - 15, ((-9 * k, -7 * k, -9 * k), (0, 0.5 * k, top / 2))),
        (t.end, ((-9 * k, -7 * k, -9 * k), (0, 0.5 * k, top / 2))),
    ]
    for frame, (location, aim) in sorted(shots, key=lambda s: s[0]):
        key(cam, "location", frame, location)
        key(target, "location", frame, aim)

    text_mat = material("caption", (1, 1, 1), bump=False, emit=(1, 1, 1))
    for first, last, caption in t.phases:
        body = bpy.data.curves.new("caption", "FONT")
        body.body = caption
        body.size = 0.055
        text = link(bpy.data.objects.new(f"caption {first}", body))
        text.data.materials.append(text_mat)
        text.parent = cam
        text.location = (-0.8, 0.40, -2.0)
        shown_between(text, first, last)

    sun = link(bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")))
    sun.data.energy = 3.5
    sun.rotation_euler = (0.6, 0.2, 0.5)
    fill = link(bpy.data.objects.new("fill", bpy.data.lights.new("fill", "AREA")))
    fill.data.energy = 4000
    fill.data.size = 30
    fill.location = (-15, -10, 25)
    fill.constraints.new("TRACK_TO").target = target
    key(fill, "location", t_back, Vector((-15, -10, 25)))
    key(fill, "location", t.end - 15, Vector((-15, -10, -25)))
    scene.world = scene.world or bpy.data.worlds.new("world")
    if hasattr(scene.world, "use_nodes"):
        scene.world.use_nodes = True
    background = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND")
    background.inputs["Color"].default_value = (0.06, 0.065, 0.075, 1)

    for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    scene.eevee.taa_render_samples = 16
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(out_dir / "frame_")
    bpy.ops.render.render(animation=True)
    keys = []
    for n, (_, last, caption) in enumerate(t.phases, start=1):
        scene.frame_set(last)
        scene.render.filepath = str(out_dir / f"key_{n:02d}.png")
        bpy.ops.render.render(write_still=True)
        keys.append(
            {
                "caption": caption,
                "camera": list(cam.matrix_world.translation / S),
            }
        )
    (out_dir / "keys.json").write_text(json.dumps(keys, indent=2))


main()
