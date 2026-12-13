# Builds a work-switch video in Blender: a neon hallway from the old company's sign to the new one's, the user as
# a voxel figure carrying Clawd (or a moving box), an optional side-quest stop where Clawd grabs a phone.
# Run through render.py, which calls: blender -b --python build_scene.py -- <project> --mode preview|draft|final
import json, math, random, sys
from math import pi, radians, sin
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import studio  # noqa: E402
from common import DRAFT, FORMATS, palette  # noqa: E402
from avatar import ARM_REST, build_box, build_person  # noqa: E402
from studio import (U, area, arm_q, empty, glow, key, link, material, nlerp, smooth, tube,  # noqa: E402
                    rounded_rect)

args = sys.argv[sys.argv.index("--") + 1:]
ROOT = Path(args[0]).resolve()
MODE = args[args.index("--mode") + 1] if "--mode" in args else "final"
P = json.loads((ROOT / "project.json").read_text())
AV = json.loads((ROOT / "avatar.json").read_text())
TL = json.loads((ROOT / "timeline.json").read_text())
VO = json.loads((ROOT / "vo.json").read_text())["lines"]
FPS, F_END, F_DROP, TAPS, EV, LINES = TL["fps"], TL["f_end"], TL["f_drop"], TL["taps"], TL["ev"], TL["lines"]
SIDE, CLAWD = TL["side"], P.get("companion", "clawd") == "clawd"
W, H = FORMATS[P.get("format", "4:5")]
LF = (1350 / 1080) / (H / W)          # keeps the horizontal framing of 4:5 in taller formats
TILT = Vector((0, 0, -0.5 if H / W > 1.5 else 0.0))   # 9:16: aim lower so people sit above the captions
FONT = str(HERE.parent / "assets/fonts/Fredoka-Bold.ttf")


def T(f): return (f - 1) / FPS
def F(t): return round(t * FPS) + 1
def ramp(f, a, b): return smooth((f - a) / max(1, b - a))
def Rz(a): return Matrix.Rotation(a, 4, "Z")
def Tr(v): return Matrix.Translation(Vector(v))
def Sc(s): return Matrix.Diagonal((s, s, s, 1.0))
def tint(hexcol):   # a neon colour as a light colour, brightest channel at 1
    c = [int(hexcol.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / max(max(c), 1e-6) for x in c)
def logo(sec): return {"file": sec.get("logo"), "text": sec.get("company") or sec.get("name")}
def path_of(sec, k):
    return str((ROOT / sec[k]).resolve()) if sec.get(k) else None


SPANS = [(LINES[l["beat"]], l) for l in VO]


def vo_env(f):
    for start, line in SPANS:
        if 0 <= f - start < len(line["env"]):
            return line["env"][f - start]
    return 0.0


def talking(f):
    return CLAWD and any(0 <= f - s < len(l["env"]) for s, l in SPANS)


studio.clear()
SET = palette(P)
studio.setup_render(W, H, FPS, F_END, samples=16 if MODE != "final" else 64, sky=SET["sky"])
sc = bpy.context.scene
if MODE != "final":
    sc.render.resolution_x, sc.render.resolution_y = DRAFT[P.get("format", "4:5")]
vl = bpy.context.view_layer

# ---------------------------------------------------------------- the hallway: stations along X
WALL_Y, COVE, PED_Y, PED_TOP = 1.7, 0.6, 0.78, 0.9
SIGN_TOP, SIGN_H = 3.12, 0.62   # signs hang from one line, top-aligned; bold square marks stay clear of heads
SIGN_C = SIGN_TOP - SIGN_H / 2
X_FROM, X_SIDE, X_TO = 0.0, 7.5, (15.0 if SIDE else 11.0)
studio.backdrop(WALL_Y, COVE, -8.0, X_TO + 9, SET["wall"])
NEON_A, NEON_B = glow("NeonA", SET["a"], 7), glow("NeonB", SET["b"], 9)
for i, z in enumerate((1.25, 3.55)):
    tube(f"NeonStrip.{i}", [(-8, WALL_Y - 0.05, z), (X_TO + 9, WALL_Y - 0.05, z)], NEON_A, 0.022)
for g, x0 in enumerate(x + 2.2 for x in ((X_FROM, X_SIDE, X_TO) if SIDE else (X_FROM, X_TO))):
    for i in range(4):
        x = x0 + 0.45 * i
        tube(f"NeonBar.{g}.{i}", [(x, WALL_Y - 0.05, 1.5), (x, WALL_Y - 0.05, 3.3)], (NEON_B, NEON_A)[i % 2], 0.022)

P_FROM = dict(P["from"], logo=path_of(P["from"], "logo"))
P_TO = dict(P["to"], logo=path_of(P["to"], "logo"))
studio.logo_sign("SignFrom", logo(P_FROM), 1.9, SIGN_H, (X_FROM, WALL_Y - 0.06, SIGN_C), P_FROM.get("neon"), FONT)
_, to_em = studio.logo_sign("SignTo", logo(P_TO), 2.0, SIGN_H, (X_TO, WALL_Y - 0.06, SIGN_C), P_TO.get("neon"), FONT)
if SIDE:
    SQ = dict(P["side_quest"], logo=path_of(P["side_quest"], "logo"))
    sq_sign, _ = studio.logo_sign("SignSide", logo(SQ), 1.9, SIGN_H, (X_SIDE, WALL_Y - 0.04, SIGN_C), SQ.get("neon"), FONT)
    vl.update()
    sq_w, sq_h = studio.face_size(sq_sign)
    tube("SideFrame", rounded_rect(X_SIDE, SIGN_TOP - sq_h / 2, sq_w + 0.5, sq_h + 0.42, 0.3,
                                   WALL_Y - 0.05), NEON_B, 0.026, closed=True)

PLINTH = material("Pedestal", SET["plinth"], rough=0.3, metal=0.4, coat=0.5)
NEON_BAND = glow("NeonBand", SET["a"], 5)
for nm, x in (("PedFrom", X_FROM), ("PedSide", X_SIDE), ("PedTo", X_TO)):
    if nm != "PedSide" or SIDE:
        studio.pedestal(nm, (x, PED_Y), 0.32, 0.26, PED_TOP, PLINTH, NEON_BAND)

key_l = area("Key", (-2.5, -3.6, 3.6), (0, 0, 1.3), 700, 3.0, (1.0, 0.95, 0.88))
area("Fill", (X_TO / 2, -5.0, 2.2), (X_TO / 2, 0, 1.2), 900, 14.0, (0.75, 0.8, 1.0))
rim_c = area("Rim.A", (2.0, 1.2, 2.6), (0, 0, 1.3), 500, 1.2, tint(SET["a"]))
rim_m = area("Rim.B", (-2.0, 1.2, 2.2), (0, 0, 1.2), 350, 1.2, tint(SET["b"]))
LIGHTS = [(key_l, Vector((-2.5, -3.6, 3.6)), Vector((0, 0, 1.3))), (rim_c, Vector((2.0, 1.2, 2.6)), Vector((0, 0, 1.3))),
          (rim_m, Vector((-2.0, 1.2, 2.2)), Vector((0, 0, 1.2)))]

# ---------------------------------------------------------------- the person, and what they carry
person = build_person(AV)
me, legs, torso, neck, earm, smile = (person[k] for k in ("root", "legs", "torso", "neck", "arms", "smile"))
CARRY = Vector((0, -0.31, 1.0))          # the carried thing's base, in the person's frame: in front, at hip height
CS, PK = 0.33, 1.5                       # Clawd's scale; the phone is 1.5x Clawd-sized so it reads
if CLAWD:
    c = studio.build_clawd()
    comp, body, eyes, EYE_REST, mouth, arms = c["root"], c["body"], c["eyes"], c["eye_rest"], c["mouth"], c["arms"]
    D_HIT, D_UP = Vector((0.25, -0.75, -0.6)), Vector((-0.2, -0.6, 0.75))
    arms["R"].rotation_quaternion = arm_q("R", D_HIT)
    arms["R"].scale = (1.25, 0.86, 0.86)
    comp.matrix_world = Matrix.Identity(4)
    vl.update()
    blk = bpy.data.objects["ArmBlock.R"]
    N, Y_P = Vector((0, -0.6, 0.8)), Vector((0, 0.8, 0.6))   # screen up toward the viewer; top toward Clawd
    corners = [blk.matrix_world @ Vector((x, y, z)) for x in (-U, U) for y in (-U, U) for z in (-U, U)]
    deep = min(corners, key=lambda p: p.dot(N))
    tip = blk.matrix_world @ Vector((-U, 0, 0))
    hit = tip - N * (tip - deep).dot(N)          # the arm's lowest corner lands on the screen
    HOLD = Tr(hit - PK * (0.22 * Y_P + (studio.PH.z / 2 + 0.002) * N)) @ studio.frame(Y_P, N).to_4x4() @ Sc(PK)
    HOLD = Sc(CS) @ HOLD                         # in Clawd's root frame, world units
    arms["R"].rotation_quaternion, arms["R"].scale = Quaternion(), (1, 1, 1)
else:
    comp, CS = build_box(), 1.0
    HOLD = Tr((0.04, -0.02, 0.31)) @ Rz(pi / 2) @ Matrix.Rotation(radians(-25), 4, "X") @ Sc(0.33 * PK)
if SIDE:
    # the phone plays the side quest's clip; with only an SVG logo it shows the name in neon instead
    phone, scr_em = studio.build_phone(TL["screen"], F_END, label=SQ.get("name"), font=FONT,
                                         label_color=SET["b"])
    PHONE_PED = Tr((X_SIDE + 0.1, PED_Y - 0.08, PED_TOP + 0.42 * 0.33 * PK)) @ \
        studio.frame((0, 0.6, 0.8), (0, -0.8, 0.6)).to_4x4() @ Sc(0.33 * PK)

# ================================================================ the person's path: (x, y, heading, walking)
P0, P1 = EV["pick"]
Q0, Q1 = EV["place"]
W1 = EV["walk1"]
W2 = EV.get("walk2")
G0, G1 = EV.get("grab", (10 ** 6, 10 ** 6))
A = W2[1] if SIDE else W1[1]                 # arrival at the new company


def path(f):
    t = T(f)
    if t < 2.4:                               # walks in, turns to the old company's pedestal
        x = X_FROM - 2.6 + 2.6 * smooth(t / 2.4) ** 0.8
        return x, 0.12 * ramp(f, F(2.1), F(2.6)), radians(60) + radians(120) * ramp(f, F(2.1), F(2.7)), \
            1 - ramp(f, F(2.0), F(2.4))
    if f < P1 + 6:
        return X_FROM, 0.12, pi, 0.0
    if f < W1[0]:                             # turns to the camera while the intro plays
        return X_FROM, 0.12 - 0.12 * ramp(f, P1 + 6, P1 + 20), pi * (1 - ramp(f, P1 + 6, P1 + 22)), 0.0
    stop1 = X_SIDE - 0.35 if SIDE else X_TO
    if f < (G0 - 8 if SIDE else W1[1]):
        k = ramp(f, W1[0], W1[1])
        return X_FROM + (stop1 - X_FROM) * k, 0.0, radians(55) * ramp(f, W1[0], W1[0] + 10), \
            min(1, (f - W1[0]) / 6, (W1[1] - f) / 6 + 0.3)
    if SIDE and f < W2[0]:                    # pauses by the side quest, turned toward it
        return stop1, 0.0, radians(55) + radians(55) * ramp(f, G0 - 8, G0) * (1 - ramp(f, G1 + 2, W2[0])), 0.0
    if SIDE and f < W2[1]:
        k = ramp(f, W2[0], W2[1])
        return stop1 + (X_TO - stop1) * k, 0.0, radians(55), min(1, (f - W2[0]) / 6, (W2[1] - f) / 6 + 0.3)
    if f < Q1 + 4:                            # turns to the new pedestal, sets down what they carry
        return X_TO, 0.12 * ramp(f, A, A + 12), radians(55) + radians(125) * ramp(f, A, A + 14), 0.0
    k = ramp(f, Q1 + 4, Q1 + 22)              # steps aside and turns to the camera
    return X_TO - 0.95 * k, 0.12 - 0.12 * k, pi - radians(205) * k, 0.6 * sin(pi * k)


DIST = [0.0]
for f in range(2, F_END + 2):
    a, b = path(f - 1), path(f)
    DIST.append(DIST[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))


def person_matrix(f):
    x, y, th, w = path(f)
    ph = 2 * pi * DIST[f - 1] / 1.3
    return Tr((x, y, 0.025 * abs(sin(ph)) * w)) @ Rz(th), ph, w


CARRY_POSE = {"R": ((0.08, -0.22, -1), (0.35, -0.55, -0.35)), "L": ((-0.08, -0.22, -1), (-0.35, -0.55, -0.35))}
REACH_POSE = {"R": ((0.05, -0.9, -0.55), (0.25, -1, -0.15)), "L": ((-0.05, -0.9, -0.55), (-0.25, -1, -0.15))}
DOWN_POSE = {"R": ((-0.12, 0, -1), (-0.05, -0.1, -1)), "L": ((0.12, 0, -1), (0.05, -0.1, -1))}
FIST_POSE = {"R": ((-0.5, -0.2, 0.85), (-0.1, -0.1, 1)), "L": ((0.12, 0, -1), (0.05, -0.1, -1))}


def blend_pose(a, b, w):
    return {s: (nlerp(a[s][0], b[s][0], w), nlerp(a[s][1], b[s][1], w)) for s in a}


def pose_arm(side, f, d_upper, d_fore):
    sh, el = earm[side]
    qu = ARM_REST.rotation_difference(Vector(d_upper).normalized())
    qf = ARM_REST.rotation_difference(Vector(d_fore).normalized())
    key(sh, "rotation_quaternion", f, qu)
    key(el, "rotation_quaternion", f, qu.inverted() @ qf)


F_OUT = LINES["outro"]
for f in range(1, F_END + 1):
    M, ph, w = person_matrix(f)
    key(me, "location", f, M.translation)
    key(me, "rotation_euler", f, M.to_euler())
    for side, s in (("R", 1), ("L", -1)):
        key(legs[side], "rotation_euler", f, (radians(26) * sin(ph) * s * w, 0, 0))
    key(torso, "rotation_euler", f, (radians(3) * w, 0, radians(4) * sin(ph) * w))
    swing = {"R": ((-0.12, 0.35 * sin(ph) * w, -1), (-0.05, 0.5 * sin(ph) * w - 0.15, -1)),
             "L": ((0.12, -0.35 * sin(ph) * w, -1), (0.05, -0.5 * sin(ph) * w - 0.15, -1))}
    if f < P0:
        pose = swing
    elif f < P0 + 12:
        pose = blend_pose(swing, REACH_POSE, ramp(f, P0, P0 + 12))
    elif f < P1:
        pose = blend_pose(REACH_POSE, CARRY_POSE, ramp(f, P0 + 14, P1))
    elif f < Q0:
        pose = CARRY_POSE
    elif f < Q1:
        pose = blend_pose(CARRY_POSE, REACH_POSE, ramp(f, Q0, Q0 + 18)) if f < Q0 + 26 else \
            blend_pose(REACH_POSE, DOWN_POSE, ramp(f, Q0 + 26, Q1))
    elif f < F_OUT:
        pose = blend_pose(DOWN_POSE, swing, ramp(f, Q1, Q1 + 10))
    else:   # a fist pump on the last line
        pose = blend_pose(swing, FIST_POSE, ramp(f, F_OUT, F_OUT + 8) * (1 - ramp(f, F_OUT + 40, F_OUT + 52)))
    for side in ("R", "L"):
        pose_arm(side, f, *pose[side])
    look = 1.0 if (LINES["walk"] <= f < LINES["walk"] + 40 or G0 <= f < G1 + 20 or Q0 <= f < Q1) else 0.0
    beat = sin(2 * pi * (T(f) - T(F_DROP)) * 138 / 60) if f >= F_DROP else 0.0
    key(neck, "rotation_euler", f, (radians(-14) * look - radians(2.5) * beat, 0, 0))
key(smile, "scale", 1, (1, 1, 1))
key(smile, "scale", Q1 + 10, (1, 1, 1))
key(smile, "scale", Q1 + 18, (1.25, 1, 1.4))


# ================================================================ the companion: where it is, what it does
def comp_matrix(f):
    """The carried thing's root in the world (without Clawd's scale)."""
    sit_a, sit_b = Tr((X_FROM, PED_Y, PED_TOP)), Tr((X_TO, PED_Y, PED_TOP))
    carried = lambda: person_matrix(f)[0] @ Tr(CARRY)  # noqa: E731
    if f < P0 + 12:
        return sit_a
    if f < P1:   # lifted off, turning to face out with the person
        k = ramp(f, P0 + 12, P1)
        m = carried()
        loc = sit_a.translation.lerp(m.translation, k) + Vector((0, 0, 0.12 * sin(pi * k)))
        return Tr(loc) @ sit_a.to_quaternion().slerp(m.to_quaternion(), k).to_matrix().to_4x4()
    if f < Q0 + 10:
        return carried()
    if f < Q0 + 26:
        k = ramp(f, Q0 + 10, Q0 + 26)
        m = carried()
        loc = m.translation.lerp(sit_b.translation, k) + Vector((0, 0, 0.1 * sin(pi * k)))
        return Tr(loc) @ m.to_quaternion().to_matrix().to_4x4()
    k = ramp(f, Q1 + 2, Q1 + 14)   # on the new pedestal: hop-spins around to face the camera
    return sit_b @ Rz(pi * (1 - k)) @ Tr((0, 0, 0.12 * sin(pi * k) * CLAWD))


def since_tap(f):
    past = [t for t in TAPS if t <= f]
    return (f - past[-1], past[-1]) if past else (99, None)


def lift(f):
    k, prev = since_tap(f)
    nxt = next((t for t in TAPS if t > f), None)
    return 1.0 if prev is None or nxt is None else [0, 0.55, 1.0, 0.8, 0.35][min(k, 4)]


BLINKS = [F(t) for t in (1.6, 4.4, 8.9, 16.2, 21.0, 25.1, 29.3, 33.0, 37.4)]
REST_R, REST_L = Vector((-1, 0, -0.35)), Vector((1, 0, -0.35))
for f in range(1, F_END + 1):
    t = T(f)
    e = vo_env(f) if CLAWD else 0.0
    tapping = bool(TAPS) and G1 <= f < TAPS[-1] + 3
    cheer = f >= EV["cheer"][0]
    hop = (0.06 * e * abs(sin(pi * 2.4 * t))) if talking(f) else 0.0
    if cheer and CLAWD:
        hop = max(hop, 0.1 * abs(sin(2 * pi * t * 138 / 60 / 2)))
    look = radians(28) * sin(2 * pi * 0.9 * (t - T(LINES["walk"]))) if CLAWD and LINES["walk"] <= f < LINES["walk"] + 45 \
        else 0.0
    M = comp_matrix(f) @ Tr((0, 0, hop)) @ Rz(look)
    comp.matrix_world = M @ Sc(CS)
    for prop in ("location", "rotation_euler", "scale"):
        key(comp, prop, f)
    k, _ = since_tap(f)
    if CLAWD:
        sq = 0.08 * e * (1 - abs(sin(pi * 2.4 * t))) ** 4 if talking(f) else 0.0
        if tapping:
            sq = 0.03 if k == 0 else 0.012 if k == 1 else 0.0
        key(body, "scale", f, (1 + sq / 2, 1 + sq / 2, 1 - sq))
        wig = Quaternion((0, 1, 0), radians(16) * e * sin(2 * pi * 4 * t))
        dr, dl = wig @ nlerp(REST_R, (-0.6, 0, 1), e), wig @ nlerp(REST_L, (0.6, 0, 1), e)
        sr = thr = 1.0
        if G0 - 6 <= f < G1:
            reach = ramp(f, G0 - 6, G0 + 2)
            dl, dr = nlerp(dl, (0.4, 0.4, 0.3), reach), nlerp(dr, (-0.4, 0.4, 0.3), reach)
        elif tapping:
            a = lift(f)
            dr = nlerp(D_HIT, D_UP, a)
            dl = nlerp((0.5, -0.8, -0.3), (0.55, -0.7, -0.1), 1 - a)
            sr, thr = 1.25 - 0.3 * a, 0.86 + 0.2 * a
        elif cheer:
            b = abs(sin(2 * pi * t * 138 / 60 / 2))
            dr, dl = nlerp((-0.6, -0.2, 0.8), (-0.3, -0.2, 1), b), nlerp((0.6, -0.2, 0.8), (0.3, -0.2, 1), b)
        key(arms["R"], "rotation_quaternion", f, arm_q("R", dr))
        key(arms["L"], "rotation_quaternion", f, arm_q("L", dl))
        key(arms["R"], "scale", f, (sr, thr, thr))
        mw, mh = (1.0 - 0.35 * e, 0.3 + 1.5 * e) if talking(f) else (1.45, 0.6) if tapping or cheer else (1.0, 0.3)
        key(mouth, "scale", f, (mw, 1, mh))
        bl = any(abs(f - b) <= 2 for b in BLINKS)
        for eo, rest in zip(eyes, EYE_REST):
            eo.location = rest + (Vector((0, 0, -0.06)) if tapping else Vector())
            eo.scale = (1.15 if tapping else 1.0, 1, 0.1 if bl else 0.55 if tapping else 1.0)
            eo.keyframe_insert("location", frame=f)
            eo.keyframe_insert("scale", frame=f)
    if SIDE:   # the phone: on its pedestal, snatched on the grab, then held (or dropped into the box)
        if f < G0:
            pm = PHONE_PED
        else:
            held = M @ HOLD
            k2 = ramp(f, G0, G1)
            loc = PHONE_PED.translation.lerp(held.translation, k2) + Vector((0, 0, 0.12 * sin(pi * k2)))
            q = PHONE_PED.decompose()[1].slerp(held.decompose()[1], k2)
            kick = -(held.to_3x3() @ Vector((0, 0, 1))).normalized() * 0.006 if tapping and k == 0 else Vector()
            pm = Tr(loc + kick) @ q.to_matrix().to_4x4() @ Sc(0.33 * PK)
        phone.matrix_world = pm
        for prop in ("location", "rotation_euler", "scale"):
            key(phone, prop, f)
        scr_em.inputs["Strength"].default_value = 1.3 if tapping and k == 0 else 1.0
        scr_em.inputs["Strength"].keyframe_insert("default_value", frame=f)

# The new company's sign flickers on as they arrive (paired keys: snaps, not fades)
S0 = EV["sign_on"][0]
base = [em.inputs["Strength"].default_value for em in to_em]
for f, v in ((1, 0.04), (S0, 0.04), (S0 + 1, 1), (S0 + 3, 1), (S0 + 4, 0.06), (S0 + 8, 0.06), (S0 + 9, 1),
             (S0 + 10, 1), (S0 + 11, 0.15), (S0 + 14, 0.15), (S0 + 15, 1)):
    for em, b in zip(to_em, base):
        em.inputs["Strength"].default_value = b * v
        em.inputs["Strength"].keyframe_insert("default_value", frame=f)

# ================================================================ camera: a shot list, cuts between shots
cam_data = bpy.data.cameras.new("Cam")
cam = link(bpy.data.objects.new("Camera", cam_data))
sc.camera = cam
cam_tgt = empty("CamTarget", size=0.2)
c_ = cam.constraints.new("TRACK_TO")
c_.target, c_.track_axis, c_.up_axis = cam_tgt, "TRACK_NEGATIVE_Z", "UP_Y"
CUT = {"walk": T(W1[0]), "end": T(EV["card"][0])}
if SIDE:
    CUT.update(side=T(G0) - 1.5, close=T(W2[0]) + 0.6, low=T(W2[0]) + 3.6)
CUT.update(to=T(EV["sign_on"][0]), both=T(Q1) + 0.2)


def shot(f):
    t = T(f)
    xe = path(f)[0]
    if t < CUT["walk"]:      # the old company: wide on the sign, pushing in as they pick up the companion
        k = smooth(t / CUT["walk"])
        return Vector((X_FROM + 0.2 - 0.1 * k, -3.4 + 0.9 * k, 1.5)), Vector((X_FROM - 0.1, 0.3, 1.55)), 30
    if SIDE and t < CUT["side"] or not SIDE and t < CUT["to"] - 2.0:   # walking, waist up
        return Vector((xe + 0.8, -2.3, 1.5)), Vector((xe + 0.2, 0.0, 1.35)), 40
    if SIDE and t < CUT["close"]:    # the side quest: its sign, the pedestal, the grab
        k = smooth((t - CUT["side"]) / (CUT["close"] - CUT["side"]))
        return Vector((X_SIDE + 0.75 - 0.2 * k, -2.3 + 0.2 * k, 1.55)), Vector((X_SIDE - 0.1, 0.4, 1.45)), 30
    if SIDE and t < CUT["low"]:      # close on the companion, the face above
        cc = comp_matrix(f) @ Vector((0, 0, 0.3))
        return cc + Vector((0.5, -1.7, 0.35)), cc + Vector((-0.05, 0, -0.02)), 36
    if t < CUT["to"]:                # low tracking toward the new company
        return Vector((xe - 0.7, -2.3, 1.2)), Vector((xe + 0.6, 0.3, 1.5)), 34
    if t < CUT["both"]:              # the new company: the sign flickers on, the companion is set down
        k = smooth((t - CUT["to"]) / (CUT["both"] - CUT["to"]))
        return Vector((X_TO - 0.1, -3.0 + 0.4 * k, 1.55)), Vector((X_TO - 0.05, 0.4, 1.65)), 30
    if t < CUT["end"]:               # both under the sign
        k = smooth((t - CUT["both"]) / (CUT["end"] - CUT["both"]))
        return Vector((X_TO - 0.25, -3.0 + 0.3 * k, 1.5)), Vector((X_TO - 0.3, 0.6, 1.62)), 32
    k = smooth((t - CUT["end"]) / 3.0)   # end card: pull back and up to the sign
    return Vector((X_TO - 0.25, -2.7 - 0.8 * k, 1.5 + 0.2 * k)), Vector((X_TO - 0.3, 0.6, 1.62 + 0.3 * k)), 32


rng = random.Random(3)
for f in range(1, F_END + 1):
    p, g, lens = shot(f)
    if F_DROP <= f < F_DROP + 4:   # the drop shakes the camera
        p = p + Vector((rng.uniform(-1, 1), 0, rng.uniform(-1, 1))) * 0.03 * (F_DROP + 4 - f) / 4
    key(cam, "location", f, p)
    key(cam_tgt, "location", f, g + TILT)
    cam_data.lens = lens * LF
    cam_data.keyframe_insert("lens", frame=f)
    xe = path(f)[0]
    for lo, off, aim in LIGHTS:
        lo.location = off + Vector((xe, 0, 0))
        lo.rotation_euler = (aim + Vector((xe, 0, 0)) - lo.location).to_track_quat("-Z", "Y").to_euler()
        key(lo, "location", f)
        key(lo, "rotation_euler", f)

# ================================================================ audio + output
under = 0.27
vol = [(1, under), (F_DROP - 6, under), (F_DROP - 1, 0.06), (F_DROP, 1.1)]
for s_, l in SPANS:   # dip under every line after the drop
    if s_ + len(l["env"]) > F_DROP + 8:
        a_ = max(s_, F_DROP + 14)
        vol += [(a_ - 6, 1.1), (a_, 0.4), (s_ + len(l["env"]), 0.4), (s_ + len(l["env"]) + 8, 1.1)]
vol += [(F_END - 20, 1.1), (F_END, 0.0)]
vol = sorted(dict(vol).items())
audio = [(l["beat"], str(ROOT / l["wav"]), 1 + i % 2, s_, 1.5) for i, (s_, l) in enumerate(SPANS)]
audio.append(("Music", str(ROOT / "music.wav"), 3, 1, vol))
(ROOT / "render").mkdir(exist_ok=True)
studio.output(str(ROOT / "render" / f"{MODE}_raw.mp4"), audio)
sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "scene.blend"))
print("built", F_END, "frames, mode", MODE)

if "--stills" in args:
    frames = [int(x) for x in args[args.index("--stills") + 1].split(",")]
    r = sc.render
    r.image_settings.media_type, r.image_settings.file_format = "IMAGE", "PNG"
    (ROOT / "preview").mkdir(exist_ok=True)
    for old in (ROOT / "preview").glob("f*.png"):
        old.unlink()
    for f in frames:
        sc.frame_set(f)
        r.filepath = str(ROOT / "preview" / f"f{f:04d}.png")
        bpy.ops.render.render(write_still=True)
elif "--animate" in args:
    bpy.ops.render.render(animation=True)
