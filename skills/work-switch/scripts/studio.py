# Blender kit for work-switch videos: helpers, the neon set, logo signs, Clawd, the phone, render and audio output.
# build_scene.py puts this folder on sys.path and imports it.
import math
from math import pi, radians

import bmesh
import bpy
from mathutils import Matrix, Vector

CYAN, MAGENTA = "#2BD9FF", "#FF3DCB"


def sc():
    return bpy.context.scene


def lin(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def nlerp(a, b, w):
    return Vector(a).normalized().lerp(Vector(b).normalized(), w).normalized()


# ---------------------------------------------------------------- scene basics
def clear():
    s = sc()
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.curves, bpy.data.cameras, bpy.data.lights,
                 bpy.data.actions, bpy.data.worlds, bpy.data.node_groups):
        for d in list(coll):
            coll.remove(d)
    for im in list(bpy.data.images):
        if im.type in ("IMAGE", "MOVIE") and im.source in ("FILE", "MOVIE"):
            bpy.data.images.remove(im)
    if s.sequence_editor:
        se = s.sequence_editor
        strips = se.strips if hasattr(se, "strips") else se.sequences
        for st in list(strips):
            strips.remove(st)


def nodes_of(idb):
    try:
        idb.use_nodes = True
    except Exception:
        pass
    return idb.node_tree


def material(name, color, rough=0.5, metal=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    b = next(n for n in nodes_of(m).nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = lin(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    m.diffuse_color = lin(color)
    return m


def glow(name, color, strength):
    m = bpy.data.materials.new(name)
    nt = nodes_of(m)
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    em, out = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
    em.inputs["Color"].default_value, em.inputs["Strength"].default_value = lin(color), strength
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    m.diffuse_color = lin(color)
    return m


def link(o):
    sc().collection.objects.link(o)
    return o


def box(name, size, mat_, parent=None, loc=(0, 0, 0), bevel=0.025):
    """A voxel block with softly bevelled edges."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat_)
    o = link(bpy.data.objects.new(name, me))
    m = o.modifiers.new("Bevel", "BEVEL")
    m.width, m.segments, m.limit_method = bevel, 3, "NONE"
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    o.modifiers.new("Smooth", "WEIGHTED_NORMAL").keep_sharp = True
    o.parent = parent
    o.location = loc
    return o


def empty(name, parent=None, loc=(0, 0, 0), size=0.1):
    e = link(bpy.data.objects.new(name, None))
    e.empty_display_size = size
    e.parent = parent
    e.location = loc
    return e


def frame(y, z_hint):
    """Rotation whose Y axis is y and whose Z axis is as close as possible to z_hint."""
    y = Vector(y).normalized()
    z = (Vector(z_hint) - Vector(z_hint).dot(y) * y).normalized()
    return Matrix((y.cross(z), y, z)).transposed()


def key(o, path, f, value=None):
    if value is not None:
        setattr(o, path, value)
    o.keyframe_insert(path, frame=f)


def key_matrix(o, f, m):
    o.matrix_world = m
    o.keyframe_insert("location", frame=f)
    o.keyframe_insert("rotation_euler", frame=f)


def area(name, loc, target, power, size, color):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy, ld.size, ld.color = power, size, color
    o = link(bpy.data.objects.new(name, ld))
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


# ---------------------------------------------------------------- render, world, bloom
def setup_render(w, h, fps, f_end, samples=64, sky="#120C3A"):
    s, r = sc(), sc().render
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            r.engine = e
            break
        except TypeError:
            pass
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    r.fps, r.fps_base = fps, 1.0
    s.frame_start, s.frame_end = 1, f_end
    try:
        s.view_settings.view_transform, s.view_settings.look = "AgX", "AgX - Punchy"
    except TypeError:
        pass
    for attr, v in (("taa_render_samples", samples), ("use_raytracing", True)):
        try:
            setattr(s.eevee, attr, v)
        except AttributeError:
            pass
    world = bpy.data.worlds.new("Studio")
    s.world = world
    bg = next(n for n in nodes_of(world).nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = lin(sky)
    bg.inputs["Strength"].default_value = 0.3
    # Bloom in the compositor makes the emissive tubes and signs glow like neon
    comp = bpy.data.node_groups.new("NeonGlow", "CompositorNodeTree")
    comp.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl, gl, go = (comp.nodes.new(t) for t in ("CompositorNodeRLayers", "CompositorNodeGlare", "NodeGroupOutput"))
    gl.inputs["Type"].default_value = "Bloom"
    gl.inputs["Quality"].default_value = "High"
    gl.inputs["Threshold"].default_value = 0.9
    gl.inputs["Size"].default_value = 0.75
    gl.inputs["Strength"].default_value = 0.55
    comp.links.new(rl.outputs["Image"], gl.inputs["Image"])
    comp.links.new(gl.outputs["Image"], go.inputs[0])
    s.compositing_node_group = comp


def output(path, audio=()):
    """MP4 output; audio is a list of (name, wav, channel, frame_start, volume or [(frame, volume)])."""
    s, r = sc(), sc().render
    s.sequence_editor_create()
    se = s.sequence_editor
    strips = se.strips if hasattr(se, "strips") else se.sequences
    out = []
    for name, wav, ch, f0, vol in audio:
        st = strips.new_sound(name, wav, channel=ch, frame_start=f0)
        if isinstance(vol, (int, float)):
            st.volume = vol
        else:
            for f, v in vol:
                st.volume = v
                st.keyframe_insert("volume", frame=f)
        out.append(st)
    ims = r.image_settings
    try:
        ims.media_type = "VIDEO"
    except (AttributeError, TypeError):
        pass
    ims.file_format = "FFMPEG"
    ff = r.ffmpeg
    ff.format, ff.codec = "MPEG4", "H264"
    ff.constant_rate_factor, ff.ffmpeg_preset = "HIGH", "GOOD"
    ff.audio_codec, ff.audio_bitrate, ff.audio_mixrate, ff.audio_channels = "AAC", 192, 48000, "STEREO"
    r.filepath = path
    return out


# ---------------------------------------------------------------- neon set
def backdrop(wall_y, cove, x0=-16.0, x1=16.0, wall=("#1A1450", "#24125E", "#06041A")):
    """A dark glossy cyclorama: floor, a curved cove and a wall at wall_y, glossy enough to mirror the neon."""
    prof = [(-12.0, 0.0), (wall_y - cove, 0.0)]
    for i in range(1, 13):
        a = i / 12 * pi / 2
        prof.append((wall_y - cove + cove * math.sin(a), cove - cove * math.cos(a)))
    prof.append((wall_y, 16.0))
    bm = bmesh.new()
    rows = [[bm.verts.new((x, y, z)) for (y, z) in prof] for x in (x0, x1)]
    for i in range(len(prof) - 1):
        bm.faces.new((rows[0][i], rows[1][i], rows[1][i + 1], rows[0][i + 1]))
    me = bpy.data.meshes.new("Backdrop")
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    m = bpy.data.materials.new("Backdrop")
    nt = nodes_of(m)
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.32
    tc, sep, mr, ramp = (nt.nodes.new(t) for t in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ",
                                                   "ShaderNodeMapRange", "ShaderNodeValToRGB"))
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.0, 4.0
    cr = ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0.0, lin(wall[0])
    cr.elements[1].position, cr.elements[1].color = 1.0, lin(wall[2])
    cr.elements.new(0.35).color = lin(wall[1])
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    me.materials.append(m)
    return link(bpy.data.objects.new("Backdrop", me))


def tube(name, pts, mat_, radius=0.025, closed=False):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", radius, 4
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, co in zip(sp.points, pts):
        p.co = (*co, 1.0)
    sp.use_cyclic_u = closed
    cu.materials.append(mat_)
    return link(bpy.data.objects.new(name, cu))


def rounded_rect(cx, cz, w, h, r, y, n=8):
    pts = []
    for (sx, sz), a0 in (((1, 1), 0), ((-1, 1), 90), ((-1, -1), 180), ((1, -1), 270)):
        ox, oz = cx + sx * (w / 2 - r), cz + sz * (h / 2 - r)
        pts += [(ox + r * math.cos(radians(a0 + 90 * i / n)), y, oz + r * math.sin(radians(a0 + 90 * i / n)))
                for i in range(n + 1)]
    return pts


def luminance(rgb):
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def is_ink(rgb):
    return luminance(rgb) < 0.06 or max(rgb) - min(rgb) < 0.08


def neon_of(rgb, override=None, ink_too=False):
    """The neon a logo colour becomes: colours glow in their own hue (or the override); dark or grey ink turns warm
    white, unless the logo is all ink (ink_too), when the override colours it."""
    if is_ink(rgb) and not (ink_too and override):
        return "#FFF1DD", 3.0
    if override:
        return override, 6.0
    r, g, b = (min(1.0, c ** (1 / 2.2)) for c in rgb)
    return "#{:02X}{:02X}{:02X}".format(*(round(255 * c) for c in (r, g, b))), 6.0


def _fit(o, width, height):
    # Signs are flat in local XY (stood up on the wall by rotation): scale the face, keep the extrusion depth.
    s = min(width / max(o.dimensions.x, 1e-6), height / max(o.dimensions.y, 1e-6))
    o.scale = (o.scale.x * s, o.scale.y * s, o.scale.z)


def face_size(o):
    """A wall sign's width and height in world units, whichever way it was built."""
    bpy.context.view_layer.update()
    xs, _, zs = zip(*(o.matrix_world @ Vector(c) for c in o.bound_box))
    return max(xs) - min(xs), max(zs) - min(zs)


def svg_sign(name, path, width, height, center, override=None, depth=0.03):
    """A logo SVG as neon letters on the wall (facing -Y), fitted inside width x height.
    Returns the joined object and its emission nodes (for flicker keys)."""
    before = set(bpy.data.objects)
    bpy.ops.import_curve.svg(filepath=path)
    objs = [o for o in bpy.data.objects if o not in before and o.type == "CURVE"]
    if not objs:
        raise RuntimeError(f"{path}: no shapes imported")
    for c in list(bpy.data.collections):
        if any(o.name in c.objects for o in objs):
            for o in objs:
                if o.name in c.objects:
                    c.objects.unlink(o)
            if not c.objects:
                bpy.data.collections.remove(c)
    mats, ems = {}, []
    cols = [o.data.materials[0].diffuse_color[:3] if o.data.materials else (0, 0, 0) for o in objs]
    all_ink = all(is_ink(c) for c in cols)
    for o, col in zip(objs, cols):
        sc().collection.objects.link(o)
        o.data.extrude = depth / 2
        hexcol, strength = neon_of(col, override, ink_too=all_ink)
        if hexcol not in mats:
            mats[hexcol] = glow(f"{name}.{hexcol}", hexcol, strength)
            ems.append(next(n for n in mats[hexcol].node_tree.nodes if n.type == "EMISSION"))
        if o.data.materials:
            o.data.materials[0] = mats[hexcol]
        else:
            o.data.materials.append(mats[hexcol])
    for o in bpy.data.objects:
        o.select_set(o in objs)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    o.rotation_euler = (pi / 2, 0, 0)
    bpy.context.view_layer.update()
    _fit(o, width, height)
    o.location = center
    for m in [m for m in bpy.data.materials if m.users == 0 and m.name.startswith("SVGMat")]:
        bpy.data.materials.remove(m)
    return o, ems


def image_sign(name, path, width, height, center, strength=1.4):
    """A raster logo (PNG with alpha, or any image) as an emissive cut-out on the wall, cropped to its visible
    part and fitted inside width x height. Keep strength near 1.4: AgX washes out brighter images."""
    img = bpy.data.images.load(path)
    w, h = img.size
    import numpy as np
    px = np.array(img.pixels[:]).reshape(h, w, 4)
    alpha = px[..., 3] if img.alpha_mode != "NONE" and px[..., 3].min() < 0.99 else px[..., :3].max(2)
    ys, xs = np.where(alpha > 0.15)
    u0, u1, v0, v1 = xs.min() / w, (xs.max() + 1) / w, ys.min() / h, (ys.max() + 1) / h
    aspect = (u1 - u0) * w / ((v1 - v0) * h)
    sw = min(width, height * aspect)
    sh = sw / aspect
    x, y, z = center
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    vs = [bm.verts.new((x + a * sw / 2, y, z + b * sh / 2)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    fc = bm.faces.new(vs)
    for lp, (u, v) in zip(fc.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
        lp[uvl].uv = (u, v)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    m = bpy.data.materials.new(name)
    nt = nodes_of(m)
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    st, em, tr, mx, out = (nt.nodes.new(t) for t in ("ShaderNodeTexImage", "ShaderNodeEmission",
                                                     "ShaderNodeBsdfTransparent", "ShaderNodeMixShader",
                                                     "ShaderNodeOutputMaterial"))
    st.image = img
    st.extension = "CLIP"
    em.inputs["Strength"].default_value = strength
    nt.links.new(st.outputs["Color"], em.inputs["Color"])
    if img.alpha_mode != "NONE" and px[..., 3].min() < 0.99:
        nt.links.new(st.outputs["Alpha"], mx.inputs["Fac"])
    else:
        mx.inputs["Fac"].default_value = 1.0
    nt.links.new(tr.outputs["BSDF"], mx.inputs[1])
    nt.links.new(em.outputs["Emission"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"])
    me.materials.append(m)
    return link(bpy.data.objects.new(name, me)), [em]


def text_sign(name, text, width, height, center, color, font):
    """Fallback when no logo was found: the name in neon letters."""
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.align_x, cu.align_y, cu.extrude = text, "CENTER", "CENTER", 0.015
    cu.font = bpy.data.fonts.load(font)
    o = link(bpy.data.objects.new(name, cu))
    m = glow(name, color, 6.0)
    cu.materials.append(m)
    o.rotation_euler = (pi / 2, 0, 0)
    bpy.context.view_layer.update()
    _fit(o, width, height)
    o.location = center
    return o, [next(n for n in m.node_tree.nodes if n.type == "EMISSION")]


def logo_sign(name, logo, width, height, center, neon=None, font=None):
    """Any of the three, by what the project has: an .svg, an image, or just the company name. Top-aligned in
    its box, so a thin wordmark sits high and stays clear of the person's head in the close-ups."""
    if logo.get("file", "").lower().endswith(".svg"):
        o, ems = svg_sign(name, logo["file"], width, height, center, neon)
    elif logo.get("file"):
        o, ems = image_sign(name, logo["file"], width, height, center)
    else:
        o, ems = text_sign(name, logo["text"], width, height, center, neon or "#FFF1DD", font)
    o.location.z += (height - face_size(o)[1]) / 2
    return o, ems


# ---------------------------------------------------------------- Clawd: the Claude Code terminal mascot, as voxels
#   ▐▛███▜▌      Each quadrant pixel of the terminal sprite is one voxel, 1 wide by 2 tall (terminal cells are 1:2):
#  ▝▜█████▛▘     a 12x4 body with two eye slits, two 2x1 stub arms, four 1x1 legs, plus a voxel mouth.
#    ▘▘ ▝▝
U, DEPTH = 0.15, 0.75
ARM_BASE = {"R": Vector((-1, 0, 0)), "L": Vector((1, 0, 0))}


def arm_q(side, d):
    return ARM_BASE[side].rotation_difference(Vector(d).normalized())


def build_clawd():
    """Clawd at the origin, feet on z=0, facing -Y. Returns its parts by name."""
    orange = material("ClawdOrange", "#D97757", rough=0.62)  # no coat: it mirrors the neon wall on the top face
    eye_m = material("ClawdEye", "#141414", rough=0.25, coat=0.6)
    root = empty("Clawd", size=0.6)
    body = empty("ClawdBody", root, (0, 0, 2 * U), 0.3)          # squash pivot at the base of the body
    box("Body", (12 * U, DEPTH, 8 * U), orange, body, (0, 0, 4 * U))
    eyes = [box(f"Eye.{n}", (U, 0.04, 2 * U), eye_m, body, (x, -DEPTH / 2 - 0.012, 5 * U), bevel=0.012)
            for n, x in (("R", -3.5 * U), ("L", 3.5 * U))]
    mouth = box("Mouth", (3 * U, 0.04, U), eye_m, body, (0, -DEPTH / 2 - 0.012, 2.6 * U), bevel=0.012)
    arms = {}
    for side, s in (("R", -1), ("L", 1)):
        pv = empty(f"Arm.{side}", body, (s * 6 * U, 0, 3 * U), 0.2)  # shoulder at the body's side, arm row centre
        pv.rotation_mode = "QUATERNION"
        box(f"ArmBlock.{side}", (2 * U, 2 * U, 2 * U), orange, pv, (s * U, 0, 0))
        arms[side] = pv
    for i, c in enumerate((4, 6, 11, 13)):
        box(f"Leg.{i}", (U, 2 * U, 2 * U), orange, root, ((c - 8.5) * U, 0, U))
    return dict(root=root, body=body, eyes=eyes, eye_rest=[e.location.copy() for e in eyes], mouth=mouth,
                arms=arms, orange=orange)


# ---------------------------------------------------------------- the side quest's phone
PH = Vector((0.40, 0.86, 0.045))    # phone size; screen 0.37 x 0.80 (a 780x1688 portrait clip fills it)


def build_phone(screen, f_end, scale=1.0, label=None, font=None, label_color=MAGENTA):
    """A phone lying in its own XY plane, screen up (+Z), top toward +Y. The screen's Image Texture node is
    named PHONE_SCREEN; screen is a movie or a still image. Returns (control empty, screen emission node)."""
    ctl = empty("PhoneCtl", size=0.15)
    ctl.scale = (scale,) * 3
    box("Phone", tuple(PH), material("PhoneBody", "#1D1F2A", rough=0.25, metal=0.6), ctl, bevel=0.018)
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5, calc_uvs=True)
    for v in bm.verts:
        v.co = Vector((v.co.x * 0.37, v.co.y * 0.80, 0))
    m = bpy.data.materials.new("PhoneScreen")
    nt = nodes_of(m)
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    em, out = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
    em.inputs["Strength"].default_value = 1.0
    if screen:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.name = tex.label = "PHONE_SCREEN"
        tex.image = bpy.data.images.load(screen)
        if tex.image.source == "MOVIE":
            tex.image_user.frame_start, tex.image_user.frame_offset, tex.image_user.frame_duration = 1, 0, f_end
            tex.image_user.use_auto_refresh = True
        nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    else:
        em.inputs["Color"].default_value = lin("#120C3A")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    me = bpy.data.meshes.new("PhoneScreen")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    scr = link(bpy.data.objects.new("PhoneScreen", me))
    scr.parent = ctl
    scr.location = (0, 0, PH.z / 2 + 0.002)
    if not screen and label:   # no clip: the name glows on the screen
        t, _ = text_sign("PhoneLabel", label, 0.3, 0.3, (0, 0, 0), label_color, font)
        t.parent, t.rotation_euler, t.location = ctl, (0, 0, 0), (0, 0, PH.z / 2 + 0.006)
    return ctl, em


def pedestal(name, center, half_x, half_y, top_z, mat_, neon_mat):
    """An arcade plinth: vertical sides on the floor, a flat top, a neon band at the foot."""
    cx, cy = center
    parts = []
    for nm, hx, hy, z0, z1, m in ((name, half_x, half_y, 0.0, top_z, mat_),
                                  (name + "Neon", half_x + 0.012, half_y + 0.012, 0.03, 0.055, neon_mat)):
        o = box(nm, (2 * hx, 2 * hy, z1 - z0), m, loc=(cx, cy, (z0 + z1) / 2), bevel=0.02)
        parts.append(o)
    return parts
