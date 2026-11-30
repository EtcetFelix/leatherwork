"""Blender (headless): animate a leatherwork scene from its Pattern on a hide to the finished Item.

Usage: blender -b --factory-startup --python animate.py -- <scene.json> <out_dir> <WxH> <step>

Reads only the scene JSON (`leatherwork scene --schema`); every position comes from it. After
cutting, each of the scene's steps (a Build Sheet step that adds, moves or punches leather) is
one phase, in the Build Sheet's order, captioned with its number and title. Writes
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
MARK_COLOUR = (1.0, 0.62, 0.1)
"""What a step works where it lies is lit in this colour while the step is on screen."""
MARK_GLOW = 0.6
CONTENT_NOUNS = {"id-1-card": ("card", "cards")}
FORMS = ("flat", "wrap")
"""Assembled forms animate renders. A form not listed here is an error, never skipped."""
WATCH_TURN = math.radians(50)
"""How far round from where a wrapped Piece's ends meet the camera stands to watch the build."""
TRACKS = {"lays": "piece", "bends": "name", "threads": "run"}
"""A step's kinds of track, and the field naming what each track moves."""


def check_forms(scene):
    for piece in scene["pieces"]:
        form = piece["assembled"].get("form")
        if form not in FORMS:
            raise ValueError(
                f"Piece {piece['name']!r}: assembled form {form!r} is not one animate renders "
                f"(it renders: {', '.join(FORMS)}); teach {__file__} to draw it"
            )
    for content in scene["contents"]:
        if content["type"] not in CONTENT_NOUNS:
            raise ValueError(f"Contents type {content['type']!r} is not one animate renders")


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


def swelling(name, ring, inside, cutouts, thickness_mm, mat):
    """A flat Piece whose middle full Pockets lift: its bottom face is a strip from its outline
    (`ring`) to where its middle begins (`inside`, point for point, the same point where the
    edge is free to rise), then the middle, with any cutouts (Blender units, z = 0). Returns the
    object and, per vertex of its mesh, 1 where it rises with the middle and 0 where it stays."""
    bm = bmesh.new()
    rises = bm.verts.layers.float.new("rises")

    def vert(xy, up):
        made = bm.verts.new((*xy, 0.0))
        made[rises] = up
        return made

    outer = [vert(at, float(at == to)) for at, to in zip(ring, inside, strict=True)]
    inner = [vert(to, 1.0) for to in inside]
    for i in range(len(ring)):
        bm.faces.new((outer[i - 1], outer[i], inner[i], inner[i - 1]))
    if cutouts:
        edges = [bm.edges.get((v, inner[i - 1])) for i, v in enumerate(inner)]
        for cutout in cutouts:
            holes = [vert(at, 1.0) for at in cutout]
            edges += [bm.edges.new((v, holes[i - 1])) for i, v in enumerate(holes)]
        bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=edges)
    else:
        bm.faces.new(inner)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if sum(face.normal.z * face.calc_area() for face in bm.faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    rising = [v[rises] for v in bm.verts]
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = link(bpy.data.objects.new(name, mesh))
    obj.data.materials.append(mat)
    solid = obj.modifiers.new("thickness", "SOLIDIFY")
    solid.thickness = thickness_mm * S
    solid.offset = 1.0
    return obj, rising


def band(name, rulings, thickness_mm, mat):
    """A band of leather: quads between the points of neighbouring rulings (Blender units, on
    its mid-surface), given its thickness."""
    rows = len(rulings[0])
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(
        [co for ruling in rulings for co in ruling],
        [],
        [
            (i * rows + j, (i + 1) * rows + j, (i + 1) * rows + j + 1, i * rows + j + 1)
            for i in range(len(rulings) - 1)
            for j in range(rows - 1)
        ],
    )
    obj = link(bpy.data.objects.new(name, mesh))
    obj.data.materials.append(mat)
    solid = obj.modifiers.new("thickness", "SOLIDIFY")
    solid.thickness = thickness_mm * S
    solid.offset = 0.0
    return obj


def morph(obj, points, first, last):
    """Move the points of `obj` (a mesh's vertices, a curve's points) to `points` between two
    frames. Each call adds a shape the object passes through in turn."""
    if obj.data.shape_keys is None:
        obj.shape_key_add(name="0")
        obj.data.shape_keys.use_relative = False
    shapes = obj.data.shape_keys
    key(shapes, "eval_time", first, shapes.key_blocks[-1].frame)
    shape = obj.shape_key_add(name=str(len(shapes.key_blocks)), from_mix=False)
    for point, co in zip(shape.data, points, strict=True):
        point.co = co
    key(shapes, "eval_time", last, shape.frame)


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


def glow(mat, first, last):
    """Light `mat` up in the mark colour from frame `first` to `last`."""
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Emission Color"].default_value = (*MARK_COLOUR, 1)
    strength = bsdf.inputs["Emission Strength"]
    for frame, value in ((first, 0.0), (first + 6, MARK_GLOW), (last, MARK_GLOW), (last + 1, 0.0)):
        strength.default_value = value
        strength.keyframe_insert("default_value", frame=frame)


class Timeline:
    """Phases in order, each a caption over a frame range."""

    def __init__(self):
        self.phases = []
        self.end = 0

    def add(self, caption, frames):
        start = self.end + 1
        self.end += frames
        self.phases.append((start, self.end, caption))
        return start


def plan(step, seen, wrapped):
    """How a step's frames are spent, given what earlier steps brought into the build (`seen`,
    per kind of track): `fresh` tracks bring something new, the rest move what is there."""
    fresh = {
        kind: [track for track in step[kind] if track[field] not in seen[kind]]
        for kind, field in TRACKS.items()
    }
    for kind, field in TRACKS.items():
        seen[kind].update(track[field] for track in step[kind])
    is_fresh = {id(track) for tracks in fresh.values() for track in tracks}
    moments = [
        len(track.get("moments", track.get("z")))
        for kind in TRACKS
        for track in step[kind]
        if id(track) not in is_fresh
    ]
    # A wrapped Piece is carried in as cut (its first moment), then bent through the rest.
    carried = [bend for bend in fresh["bends"] if bend["name"] in wrapped]
    moments += [len(bend["moments"]) - 1 for bend in carried]
    moments += [len(fold["moments"]) for fold in step["folds"]]
    most = max(moments, default=0)
    motion = max(40, 10 * most) if most > 1 else 30 * most
    if fresh["lays"]:
        longest = max(len(lay["z"]) for lay in fresh["lays"])
        motion = max(motion, 15 * (len(fresh["lays"]) + longest) + 15)
    # Frames before anything moves: a wrapped Piece carried in, or the camera going under.
    flight = 25 if carried or step["seen_from"] == "below" else 0
    # A supply appears once the rest has moved, then goes through its own moments.
    added = [len(bend["moments"]) for bend in fresh["bends"] if bend not in carried]
    added = 10 + 20 * (max(added) - 1) if added else 0
    sewing = 40 if fresh["threads"] else 0
    return {
        "fresh": is_fresh,
        "flight": flight,
        "motion": motion,
        "added": added,
        "sewing": sewing,
        "frames": max(45, flight + motion + added + sewing + 15),
    }


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :]
    scene_data = json.loads(Path(argv[0]).read_text())
    out_dir = Path(argv[1])
    width, height = (int(v) for v in argv[2].split("x"))
    step = int(argv[3])
    check_forms(scene_data)

    pieces = scene_data["pieces"]
    steps = scene_data["steps"]
    supplies = {supply["name"]: supply for supply in scene_data["supplies"]}
    contents = scene_data["contents"]
    wrapped = {p["name"] for p in pieces if p["assembled"]["form"] == "wrap"}

    # Frames: the assembled Item's centre is the world origin; the hide is centred under it.
    assembled = [
        xy
        for p in pieces
        for xy in (
            [(x, -y) for ruling in p["assembled"]["bent"] for x, y, _ in ruling]
            if p["name"] in wrapped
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

    def local(rulings):
        """A shape in its Piece's own frame, as the Piece's mesh is built."""
        return [[tuple(design(x, -y, h)) for x, y, h in ruling] for ruling in rulings]

    def on_hide(piece):
        dx, dy = piece["hide_offset"]
        return Vector(((dx - page_cx + cx) * S, -(dy - page_cy + cy) * S, 0.0))

    # Timeline: each of the scene's steps is a phase, then the contents and the finished Item.
    t = Timeline()
    cut_each = 20
    # The printed Pattern is laid on the leather and traced, then lifted off before cutting.
    trace = 30
    t_layout = t_cut = t_punch = None
    seen = {kind: set() for kind in TRACKS}
    plans = []
    # A Pocket is loaded in a step of its own, so which cards sit where can be seen: the
    # Pieces over it rise to make room, then its contents slide in.
    rise = 15
    loads = {}
    for shown in steps:
        planned = plan(shown, seen, wrapped)
        if shown["lays_out"]:
            planned["frames"] = 45
        if shown["cuts"]:
            planned["frames"] = trace + cut_each * len(pieces) + 30
        if shown["punches"]:
            planned["frames"] = max(planned["frames"], 50)
        if shown["fills"]:
            cards = [c for c in contents if c["pocket"] == shown["fills"]]
            planned["frames"] = rise + 8 * len(cards) + 30
        note = f"\n{shown['note']}" if shown["note"] else ""
        planned["start"] = t.add(
            f"Build Sheet step {shown['number']}: {shown['title']}{note}", planned["frames"]
        )
        if shown["lays_out"]:
            t_layout = planned["start"]
        if shown["cuts"]:
            t_cut = planned["start"]
        if shown["punches"]:
            t_punch = planned["start"]
        if shown["fills"]:
            loads[shown["fills"]] = planned["start"]
        plans.append(planned)
    t_contents = min(loads.values(), default=None)
    t_finish = t.add(f"Finished: {scene_data['name']}", 60)
    # Straight down, the Item's outline reads as the Pattern draws it.
    t_above = t.add(f"Seen from above: {scene_data['name']}", 50)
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
    mark_mat = material("mark", MARK_COLOUR, bump=False, emit=MARK_COLOUR)
    steel = material("steel", (0.8, 0.8, 0.82), rough=0.2, bump=False, metallic=1.0)

    # The hide: the Pattern's page with a ragged margin, under the Pieces.
    margin = 12.0
    page = [(0, 0), (hide_w, 0), (hide_w, hide_h), (0, hide_h)]
    corners = [(-margin, -margin), (hide_w + margin * 0.6, -margin * 0.8)]
    corners += [(hide_w + margin * 1.1, hide_h + margin * 0.7), (-margin * 1.2, hide_h + margin)]
    hide = slab(
        "hide",
        [[tuple(design(u - page_cx + cx, v - page_cy + cy).xy) for u, v in corners]],
        1.6,
        material("hide", (0.30, 0.15, 0.06)),
    )
    hide.location.z = -1.6 * S
    t_traced = t_cut + trace
    t_drop = t_traced + cut_each * len(pieces)
    hide.keyframe_insert("location", frame=t_drop)
    hide.location.z -= 3.0
    hide.keyframe_insert("location", frame=t_drop + 30)
    # The leather comes out once the Pattern is printed, to be laid on.
    shown_between(hide, t_cut, t_drop + 30)

    # The printed Pattern: the page, its outlines printed on in turn, then laid on the leather
    # and lifted off again once traced.
    paper = slab(
        "paper",
        [[tuple(design(u - page_cx + cx, v - page_cy + cy).xy) for u, v in page]],
        0.1,
        material("paper", (0.9, 0.9, 0.86), bump=False),
    )
    on_leather = Vector((0, 0, (max(p["thickness"] for p in pieces) + 0.2) * S))
    key(paper, "location", t_layout, on_leather + Vector((0, 0, 40 * S)))
    key(paper, "location", t_cut, on_leather + Vector((0, 0, 40 * S)))
    key(paper, "location", t_cut + 10, on_leather)
    key(paper, "location", t_cut + 15, on_leather)
    key(paper, "location", t_traced, on_leather + Vector((-hide_w * S, 0, 60 * S)))
    shown_between(paper, t_layout, t_traced)

    # Knife traces each outline in turn.
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=2.5 * S, radius2=0.0, depth=16 * S)
    knife = bpy.context.active_object
    knife.name = "knife"
    knife.data.materials.append(steel)
    knife.rotation_euler = (math.pi, 0, 0)
    shown_between(knife, t_traced, t_drop)
    ink = material("ink", (0.03, 0.03, 0.04), bump=False)
    # Printed lines widen with the page, so they still read when the camera frames a big one.
    ink_mm = 0.35 * max(1.0, hide_w / 400)

    # A wrapped Piece's mesh is the first shape the steps give it: as cut, lifted off the hide.
    as_cut = {}
    for shown in steps:
        for bend in shown["bends"]:
            as_cut.setdefault(bend["name"], bend)
    moving = {}
    """Per Piece or supply in the build: its object. Per wrapped Piece's holes: theirs."""
    leathers = {}
    bases = {}
    """Per Piece: its material, and how high its bottom face is in its own mesh, in mm."""
    rising = {}
    """Per flat Piece that full Pockets lift: which vertices of its mesh rise with its middle."""
    for i, piece in enumerate(pieces):
        thick = piece["thickness"]
        loops = [piece["outline"], *piece["cutouts"]]
        leather = material(piece["name"], tuple(piece["colour"]))
        cut = as_cut[piece["name"]] if piece["name"] in wrapped else None
        if cut:
            # Its mesh stands where the build first holds it, so on the hide it hangs below.
            base = cut["moments"][0][0][0][2] - thick / 2
            obj = band(
                piece["name"],
                [[tuple(world(p)) for p in ruling] for ruling in cut["moments"][0]],
                thick,
                leather,
            )
        elif piece["assembled"]["swell"]:
            base = 0.0
            flat = piece["assembled"]
            ring, inside, *cutouts = (
                [tuple(design(x, y).xy) for x, y in loop]
                for loop in (flat["rim"], flat["inside"], *piece["body"][1:])
            )
            obj, rising[piece["name"]] = swelling(
                piece["name"], ring, inside, cutouts, thick, leather
            )
        else:
            base = 0.0
            obj = slab(
                piece["name"],
                [[tuple(design(x, y).xy) for x, y in loop] for loop in piece["body"]],
                thick,
                leather,
            )
        moving[piece["name"]] = obj
        leathers[piece["name"]], bases[piece["name"]] = leather, base
        # A turned Allowance is part of its Piece: it moves with it, in its own frame.
        for allowance in piece["allowances"]:
            strip = band(allowance["name"], local(allowance["rulings"]), thick, leather)
            strip.parent = obj
            moving[allowance["name"]] = strip
        layout = on_hide(piece) - Vector((0, 0, base * S))

        # Pattern lines drawn on the leather, gone once the Piece is cut.
        for loop in loops:
            line = polyline(
                f"{piece['name']} line",
                [tuple(design(x, y, base + thick + 0.08)) for x, y in loop],
                0.35,
                chalk,
                cyclic=True,
            )
            line.parent = obj
            draw_on(line, t_cut + 15, t_traced)
            shown_between(line, t_cut + 15, t_traced + cut_each * (i + 1))
            printed = polyline(
                f"{piece['name']} print",
                [tuple(design(x, y, 0.15) + on_hide(piece)) for x, y in loop],
                ink_mm,
                ink,
                cyclic=True,
            )
            printed.parent = paper
            draw_on(printed, t_layout + 4 * i, t_layout + 25 + 4 * i)
            shown_between(printed, t_layout, t_traced)

        # The knife goes round the outline, then round each cutout.
        f0 = t_traced + cut_each * i
        path = [p for loop in loops for p in [*loop, loop[0]]]
        for k, (x, y) in enumerate(path):
            knife.location = design(x, y, thick + 8) + on_hide(piece)
            knife.keyframe_insert("location", frame=f0 + (cut_each - 1) * k / (len(path) - 1))

        holes = []
        for j, (x, y) in enumerate(piece["holes"]):
            bpy.ops.mesh.primitive_cylinder_add(
                vertices=8,
                radius=HOLE_RADIUS_MM * S,
                depth=(thick + 0.12) * S,
                location=world(cut["holes"][0][j]) if cut else design(x, y, thick / 2),
            )
            hole = bpy.context.active_object
            hole.name = f"{piece['name']} hole {j}"
            hole.data.materials.append(hole_mat)
            hole.parent = obj
            f = t_punch + int(30 * j / len(piece["holes"])) + 4 * i
            key(hole, "scale", f - 1, (0, 0, 0))
            key(hole, "scale", f + 2, (1, 1, 1))
            holes.append(hole)
        moving[piece["name"], "holes"] = holes

        # On the hide, lifted once cut; the steps take it from there.
        shown_between(obj, t_cut, t.end)
        for allowance in piece["allowances"]:
            shown_between(moving[allowance["name"]], t_cut, t.end)
        key(obj, "location", 1, layout)
        key(obj, "location", f0 + cut_each, layout)
        key(obj, "location", f0 + cut_each + 8, layout + Vector((0, 0, 6 * S)))

    def shape(moment):
        return [tuple(world(p)) for ruling in moment for p in ruling]

    def through(n, first, last):
        """Frame spans for `n` moments reached one after another between two frames."""
        return [
            (first + (last - first) * k / n, first + (last - first) * (k + 1) / n) for k in range(n)
        ]

    tops = {}
    """How high (Blender units) each thing in the build stands so far."""
    peaks = []
    """Per step, how high the build stands when it is done."""
    for shown, planned in zip(steps, plans, strict=True):
        f0 = planned["start"] + planned["flight"]
        f1 = f0 + planned["motion"]
        f2 = f1 + planned["added"]
        fresh = planned["fresh"]
        last = planned["start"] + planned["frames"] - 1

        # What the step works where it lies: its edges drawn on the Piece, or the Piece lit.
        for work in shown["works"]:
            high = bases[work["piece"]] + next(
                p["thickness"] for p in pieces if p["name"] == work["piece"]
            )
            for edge in work["edges"]:
                line = polyline(
                    f"{work['piece']} mark",
                    [tuple(design(x, y, high + 0.15)) for x, y in edge],
                    0.7,
                    mark_mat,
                )
                line.parent = moving[work["piece"]]
                shown_between(line, planned["start"], last)
            if not work["edges"]:
                glow(leathers[work["piece"]], planned["start"], last)

        for bend in shown["bends"]:
            name, moments, holes = bend["name"], bend["moments"], bend["holes"]
            if id(bend) in fresh and name in wrapped:
                obj = moving[name]
                obj.keyframe_insert("location", frame=planned["start"])
                key(obj, "location", f0, Vector((0, 0, 0)))
                moments, holes = moments[1:], holes[1:]
            elif id(bend) in fresh:
                supply = supplies[name]
                obj = moving[name] = band(
                    name,
                    [[tuple(world(p)) for p in ruling] for ruling in moments[0]],
                    supply["thickness"],
                    material(name, tuple(supply["colour"])),
                )
                shown_between(obj, f1, t.end)
                for moment, (first, last) in zip(
                    moments[1:], through(len(moments) - 1, f1, f2), strict=True
                ):
                    morph(obj, shape(moment), first, last)
                continue
            spans = through(len(moments), f0, f1)
            for moment, (first, last) in zip(moments, spans, strict=True):
                morph(moving[name], shape(moment), first, last)
            for j, hole in enumerate(moving.get((name, "holes"), [])):
                hole.keyframe_insert("location", frame=f0)
                for at, (_, last) in zip(holes, spans, strict=True):
                    key(hole, "location", last, world(at[j]))

        for fold in shown["folds"]:
            spans = through(len(fold["moments"]), f0, f1)
            for moment, (first, last) in zip(fold["moments"], spans, strict=True):
                points = [co for ruling in local(moment) for co in ruling]
                morph(moving[fold["name"]], points, first, last)

        carried = 0
        for lay in shown["lays"]:
            obj, heights = moving[lay["piece"]], [z * S for z in lay["z"]]
            if id(lay) in fresh:
                # Lifted or lowered to its first height, carried level, then set down.
                a = f0 + 15 * carried
                carried += 1
                obj.keyframe_insert("location", frame=a)
                key(obj, "location", a + 12, Vector((*obj.location.xy, heights[0])))
                key(obj, "location", a + 30, Vector((0, 0, heights[0])))
                spans = through(len(heights) - 1, a + 30, a + 15 + 15 * len(heights))
                heights = heights[1:]
            else:
                obj.keyframe_insert("location", frame=f0)
                spans = through(len(heights), f0, f1)
            for z, (_, last) in zip(heights, spans, strict=True):
                key(obj, "location", last, Vector((0, 0, z)))

        sewn = [thread for thread in shown["threads"] if id(thread) in fresh]
        for thread in shown["threads"]:
            name = "thread", thread["run"]
            points = [[tuple(world(p)) for p in moment] for moment in thread["moments"]]
            if id(thread) in fresh:
                moving[name] = polyline(f"thread {thread['run']}", points[0], 0.35, thread_mat)
                r, span = sewn.index(thread), planned["sewing"] / len(sewn)
                draw_on(moving[name], f2 + span * r, f2 + span * (r + 1))
                continue
            for moment, (first, last) in zip(points, through(len(points), f0, f1), strict=True):
                morph(moving[name], moment, first, last)

        for bend in shown["bends"]:
            tops[bend["name"]] = max(world(p).z for ruling in bend["moments"][-1] for p in ruling)
        for lay in shown["lays"]:
            tops[lay["piece"]] = lay["z"][-1] * S
        peaks.append(max(tops.values(), default=0.0))

    loaded = dict.fromkeys(loads, 0)
    for c, content in enumerate(contents):
        bpy.ops.mesh.primitive_cube_add(size=1)
        card = bpy.context.active_object
        card.name = f"{content['pocket']} {c}"
        card.data.materials.append(
            material(card.name, tuple(content["colour"]), rough=0.3, bump=False)
        )
        across, inward = Vector(content["across"]), Vector(content["inward"])
        normal = across.cross(inward)
        basis = Matrix((across, inward, normal)).transposed().to_4x4()
        sx, sy, sz = content["size"]
        card.rotation_euler = basis.to_euler()
        card.scale = (sx * S, sy * S, sz * 0.92 * S)
        final = world(content["centre"])
        f = loads[content["pocket"]] + rise + 8 * loaded[content["pocket"]]
        loaded[content["pocket"]] += 1
        key(card, "location", f, final - inward * (sy + 20) * S)
        key(card, "location", f + 14, final)
        shown_between(card, f, t.end)

    # A Pocket filling lifts the middles of the Pieces over it, with their holes and thread.
    for load in scene_data["loads"]:
        first = loads[load["pocket"]]
        for lift in load["lifts"]:
            obj, up = moving[lift["piece"]], lift["swell"] * S
            lifted = [
                (v.co.x, v.co.y, up * r)
                for v, r in zip(obj.data.vertices, rising[obj.name], strict=True)
            ]
            morph(obj, lifted, first, first + rise)
            half = next(p["thickness"] for p in pieces if p["name"] == lift["piece"]) / 2 * S
            for hole in moving[lift["piece"], "holes"]:
                hole.keyframe_insert("location", frame=first)
                key(hole, "location", first + rise, Vector((*hole.location.xy, half + up)))
        for thread in load["threads"]:
            [points] = thread["moments"]
            thread = moving["thread", thread["run"]]
            morph(thread, [tuple(world(p)) for p in points], first, first + rise)

    # Camera: over the hide until the build starts, then three-quarter views of the Item.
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
    top = (
        max(
            max(z for ruling in p["assembled"]["bent"] for _, _, z in ruling)
            if p["name"] in wrapped
            else p["assembled"]["z"] + p["thickness"]
            for p in pieces
        )
        * S
    )
    # The build starts with the first step that brings a Piece off the hide.
    building = [
        p["start"] for shown, p in zip(steps, plans, strict=True) if shown["lays"] or shown["bends"]
    ]
    t_build = building[0] if building else t_contents or t_finish
    settled = t_contents or t_finish
    views = {"above": (14, 9), "overhead": (3, 19), "below": (8, -14)}
    """Where a step is seen from: how far out from the Item and how high, in sevenths of
    its size."""
    ends = [p["assembled"]["bent"][0] for p in pieces if p["name"] in wrapped]
    if ends:
        # A wrapped Piece's ends meet on one side of the Item (a hat's back Seam): the build
        # is watched from between that side and the front, so the Seam shows and the Pieces
        # still waiting where they were cut stand clear to either side, aimed at the middle of
        # what each step leaves standing.
        foot, head = (world(point) for point in ends[0])
        seam = ((foot + head) / 2).to_2d().normalized()
        side = min(
            (Matrix.Rotation(turn, 2) @ seam for turn in (-WATCH_TURN, WATCH_TURN)),
            key=lambda v: v.y,
        )
        build = []
        for shown, planned, peak in zip(steps, plans, peaks, strict=True):
            if planned["start"] < t_build:
                continue
            out, up = views[shown["seen_from"]]
            view = ((out * k * side.x, out * k * side.y, up * k), (0, 0, 0.75 * peak))
            first = max(planned["start"] + max(planned["flight"], 15), t_build + 40)
            build += [(first, view), (max(first, planned["start"] + planned["frames"] - 1), view)]
        settled = t_finish + 25
    else:
        stitched = [p["start"] for p in plans if p["sewing"]]
        build = [
            (t_build + 40, ((10 * k, -17 * k, 15 * k), (0, 0, top / 2))),
            (
                stitched[0] if stitched else t_build + 60,
                ((7 * k, -11 * k, 9 * k), (0, 0.3 * k, top / 2)),
            ),
        ]
    if not building:
        build = []
    finished = ((-4 * k, -12 * k, 9 * k), (0, 0.5 * k, top / 2))
    # A Pocket is loaded in view of the face its opening is on, so its cards show going in.
    facing = {"above": finished, "below": ((-4 * k, -12 * k, -9 * k), (0, 0.5 * k, top / 2))}
    for shown, planned in zip(steps, plans, strict=True):
        if shown["fills"]:
            view = facing[shown["seen_from"]]
            if build and build[-1][0] < planned["start"]:
                # The camera holds its view through the steps before, then turns to the face.
                build.append((planned["start"], build[-1][1]))
            build += [
                (planned["start"] + rise, view),
                (planned["start"] + planned["frames"] - 1, view),
            ]
            settled = t_finish + 25
    shots = [
        (1, over),
        (t_build, over),
        *build,
        (settled, finished),
        (t_back - 1, finished),
        (t_back + 25, ((-14 * k, -10 * k, top / 2), (0, 0.5 * k, top / 2))),
        (t.end - 15, ((-9 * k, -7 * k, -9 * k), (0, 0.5 * k, top / 2))),
        (t.end, ((-9 * k, -7 * k, -9 * k), (0, 0.5 * k, top / 2))),
    ]
    for frame, (location, aim) in sorted(shots, key=lambda s: s[0]):
        key(cam, "location", frame, location)
        key(target, "location", frame, aim)

    # Seen from above: a true plan, so the brim's outline reads as drawn, with
    # its opening and its width at BACK, FRONT and the SIDEs marked over everything.
    plan_cam = link(bpy.data.objects.new("plan", bpy.data.cameras.new("plan")))
    plan_cam.data.type = "ORTHO"
    # The whole Item in frame, its longest side across the frame's shorter one.
    plan_cam.data.ortho_scale = 1.1 * size * max(width, height) / min(width, height)
    plan_cam.data.clip_end = 1000
    plan_cam.location = (0, 0, top + 2.4 * size)
    scene.timeline_markers.new("plan", frame=t_above).camera = plan_cam
    scene.timeline_markers.new("back", frame=t_back).camera = cam
    scene.timeline_markers.new("build", frame=1).camera = cam
    over_all = top / S + 1.0
    labels = []
    for brim in scene_data["brims"]:
        opening = [tuple(design(x, y, over_all)) for x, y in brim["opening"]]
        labels.append(polyline("opening", opening, 0.8, mark_mat, cyclic=True))
        for span in brim["widths"]:
            (x0, y0), (x1, y1) = span["inner"], span["outer"]
            ends = [tuple(design(x, y, over_all)) for x, y in ((x0, y0), (x1, y1))]
            labels.append(polyline(f"{span['label']} width", ends, 0.8, mark_mat))
            words = bpy.data.curves.new("width", "FONT")
            words.body = f"{span['label']} {span['mm']:.0f} mm"
            words.size = 0.055 * size
            words.align_x, words.align_y = "CENTER", "BOTTOM"
            # Over the middle of its line, inside the frame whichever way the line runs.
            label = link(bpy.data.objects.new(f"{span['label']} label", words))
            label.location = design((x0 + x1) / 2, (y0 + y1) / 2, over_all)
            label.location.y += 0.01 * size
            label.data.materials.append(mark_mat)
            labels.append(label)
    for label in labels:
        shown_between(label, t_above, t_back - 1)

    text_mat = material("caption", (1, 1, 1), bump=False, emit=(1, 1, 1))
    for first, last, caption in t.phases:
        body = bpy.data.curves.new("caption", "FONT")
        body.body = caption
        body.size = 0.055
        text = link(bpy.data.objects.new(f"caption {first}", body))
        text.data.materials.append(text_mat)
        text.parent = cam
        text.location = (-0.8, 0.40, -2.0)
        if first == t_above:
            # Where the perspective camera shows a caption, as part of the plan camera's view.
            half = plan_cam.data.ortho_scale / 2 / 0.9
            text.data.size = 0.055 * half
            text.parent = plan_cam
            text.location = (-0.8 * half, 0.40 * half, -2.0)
        shown_between(text, first, last)

    sun = link(bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")))
    sun.data.energy = 3.5
    sun.data.angle = math.radians(12)
    sun.rotation_euler = (0.35, 0.15, 0.5)
    # The area lights stand off in proportion to the Item, so a hat is lit as a card holder is
    # and the shadow its crown casts on its brim is filled in, not black.
    far = size / 10
    fill = link(bpy.data.objects.new("fill", bpy.data.lights.new("fill", "AREA")))
    fill.data.energy = 4000 * far**2
    fill.data.size = 30 * far
    fill.location = Vector((-15, -10, 25)) * far
    fill.constraints.new("TRACK_TO").target = target
    under = link(bpy.data.objects.new("under", bpy.data.lights.new("under", "AREA")))
    under.data.energy = 4000 * far**2
    under.data.size = 30 * far
    under.location = Vector((10, -10, -25)) * far
    under.constraints.new("TRACK_TO").target = target
    key(fill, "location", t_back, Vector((-15, -10, 25)) * far)
    key(fill, "location", t.end - 15, Vector((-15, -10, -25)) * far)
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
                "camera": list(scene.camera.matrix_world.translation / S),
            }
        )
    (out_dir / "keys.json").write_text(json.dumps(keys, indent=2))


main()
