# A voxel person in Clawd's block language, built from avatar.json (filled in by the agent from the user's photo;
# schema and examples in references/avatar.md). Faces -Y at rest, feet on z=0, about 1.9 m tall.
from mathutils import Vector

from studio import box, empty, lin, material, tube

HIP_Z = 0.92
ARM_REST = Vector((0, 0, -1))


def _grizzle(name, color, grey):
    """Hair or beard: a hard noise between the colour and grey, `grey` (0..1) of it grey (salt and pepper)."""
    m = material(name, color, rough=0.8)
    if grey <= 0.02:
        return m
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    noise, cr = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeValToRGB")
    noise.inputs["Scale"].default_value = 140.0
    cr.color_ramp.interpolation = "CONSTANT"
    cr.color_ramp.elements[0].color, cr.color_ramp.elements[1].color = lin(color), lin("#A39D96")
    cr.color_ramp.elements[1].position = 0.7 - 0.4 * min(1.0, grey)
    nt.links.new(noise.outputs["Fac"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def build_person(spec):
    """Returns the rig: root, legs (hip pivots), torso, neck (head pivot), arms (shoulder, elbow) and smile."""
    skin = material("Skin", spec.get("skin", "#C48C69"), rough=0.55)
    hair_s, beard_s, glass_s = spec.get("hair", {}), spec.get("beard", {}), spec.get("glasses", {})
    top_s, bottom_s = spec.get("top", {}), spec.get("bottom", {})
    head_s = spec.get("headwear", {})
    acc = set(spec.get("accessories", []))
    top_c = top_s.get("color", "#EFE9DC")
    top = material("Top", top_c, rough=0.85)
    bottom = material("Bottom", bottom_s.get("color", "#242A3C"), rough=0.8)
    shoe = material("Shoes", spec.get("shoes", {}).get("color", "#ECE8E0"), rough=0.6)
    silver = material("Metal", "#D9DDE2", rough=0.18, metal=1.0)
    gold = material("Gold", "#E2B65A", rough=0.2, metal=1.0)
    dark = material("Dark", "#1A1718", rough=0.4)
    teeth = material("Teeth", "#F4F1EA", rough=0.4)

    root = empty("Person", size=0.5)
    root.scale = (spec.get("height", 1.0),) * 3
    legs = {}
    for side, s in (("R", -1), ("L", 1)):
        hp = empty(f"Hip.{side}", root, (s * 0.11, 0, HIP_Z), 0.1)
        style = bottom_s.get("style", "trousers")
        if style == "shorts":
            box(f"Leg.{side}", (0.19, 0.21, 0.36), bottom, hp, (0, 0, -0.18), bevel=0.02)
            box(f"Shin.{side}", (0.13, 0.15, 0.5), skin, hp, (0, 0, -0.6), bevel=0.02)
        elif style == "skirt":
            box(f"Shin.{side}", (0.13, 0.15, 0.84), material("Legs", bottom_s.get("legs", spec.get("skin", "#C48C69"))),
                hp, (0, 0, -0.42), bevel=0.02)
        else:
            box(f"Leg.{side}", (0.18, 0.2, 0.84), bottom, hp, (0, 0, -0.42), bevel=0.02)
        box(f"Shoe.{side}", (0.19, 0.31, 0.09), shoe, hp, (0, -0.045, -0.875), bevel=0.025)
        legs[side] = hp
    torso = empty("Torso", root, (0, 0, HIP_Z), 0.2)
    if bottom_s.get("style") == "skirt":
        box("Skirt", (0.52, 0.32, 0.42), bottom, torso, (0, 0, -0.16), bevel=0.03)
    else:
        box("Belt", (0.47, 0.27, 0.12), bottom, torso, (0, 0, 0.02), bevel=0.02)

    # ---------------------------------------------------------------- top
    style = top_s.get("style", "tee")
    box("Top", (0.54, 0.3, 0.6), top, torso, (0, 0, 0.36), bevel=0.04)
    if style == "shirt":
        for s in (-1, 1):
            box(f"Collar.{s}", (0.1, 0.05, 0.05), top, torso, (s * 0.05, -0.15, 0.64), bevel=0.012)
        box("Placket", (0.03, 0.01, 0.5), material("Placket", top_s.get("inner", top_c), rough=0.8), torso,
            (0, -0.152, 0.36), bevel=0.004)
    elif style == "blazer":
        box("Shirt", (0.16, 0.01, 0.5), material("Shirt", top_s.get("inner", "#F2F2F2"), rough=0.8), torso,
            (0, -0.152, 0.38), bevel=0.004)
    elif style == "hoodie":
        box("Hood", (0.38, 0.13, 0.17), top, torso, (0, 0.15, 0.64), bevel=0.04)
        for s in (-1, 1):
            box(f"String.{s}", (0.012, 0.012, 0.16), material("String", "#F4F1EA"), torso, (s * 0.05, -0.155, 0.5))
    box("Neck", (0.13, 0.13, 0.1), skin, torso, (0, 0, 0.69))
    if "chain" in acc:
        tube("Chain", [(-0.1, -0.156, 0.62), (-0.04, -0.156, 0.47), (0, -0.156, 0.44), (0.04, -0.156, 0.47),
                       (0.1, -0.156, 0.62)], silver, 0.007).parent = torso
    if "lanyard" in acc:
        tube("Lanyard", [(-0.1, -0.156, 0.64), (0, -0.157, 0.36), (0.1, -0.156, 0.64)],
             material("LanyardStrap", top_s.get("lanyard", "#2B6CF0")), 0.008).parent = torso
        box("Badge", (0.08, 0.012, 0.1), material("BadgeCard", "#F4F1EA"), torso, (0, -0.16, 0.3), bevel=0.006)

    # ---------------------------------------------------------------- head
    neck = empty("NeckPivot", torso, (0, 0, 0.7), 0.15)
    neck.scale = (1.12, 1.12, 1.12)   # a slightly big head reads better in voxels
    box("Head", (0.32, 0.32, 0.36), skin, neck, (0, 0, 0.18), bevel=0.03)
    for s in (-1, 1):
        box(f"Ear.{s}", (0.035, 0.07, 0.09), skin, neck, (s * 0.172, 0.02, 0.18), bevel=0.012)
        if "earrings" in acc:
            box(f"Earring.{s}", (0.02, 0.02, 0.03), gold, neck, (s * 0.18, 0.0, 0.12), bevel=0.006)
    box("Nose", (0.05, 0.05, 0.075), skin, neck, (0, -0.178, 0.14), bevel=0.015)
    hair_c = hair_s.get("color", "#211C19")
    hair = _grizzle("Hair", hair_c, hair_s.get("grey", 0.0))
    fade = material("HairFade", hair_s.get("sides", hair_c), rough=0.75)
    hs = hair_s.get("style", "short")
    covered = head_s.get("style") in ("hijab", "beanie")
    if hs != "bald" and not covered:
        if hs == "buzz":
            box("HairTop", (0.33, 0.33, 0.04), fade, neck, (0, 0, 0.365), bevel=0.012)
            box("HairSides", (0.334, 0.3, 0.1), fade, neck, (0, 0.02, 0.3), bevel=0.012)
        elif hs == "afro":
            box("Afro", (0.48, 0.44, 0.3), hair, neck, (0, 0.05, 0.38), bevel=0.08)
        else:
            box("HairTop", (0.34, 0.34, 0.08), hair, neck, (0, 0.005, 0.38), bevel=0.025)
            box("HairSides", (0.336, 0.3, 0.13), fade, neck, (0, 0.02, 0.29), bevel=0.02)
            box("HairBack", (0.33, 0.04, 0.22), fade, neck, (0, 0.155, 0.24), bevel=0.015)
        if hs == "quiff":
            box("Quiff", (0.24, 0.08, 0.07), hair, neck, (0.02, -0.14, 0.42), bevel=0.025)
        elif hs == "curly":
            for i, (x, y) in enumerate((x, y) for x in (-0.1, 0, 0.1) for y in (-0.1, 0, 0.1)):
                box(f"Curl.{i}", (0.12, 0.12, 0.08), hair, neck, (x, y, 0.42 + 0.02 * ((i * 7) % 3)), bevel=0.04)
        elif hs == "long":
            for s in (-1, 1):
                box(f"HairLong.{s}", (0.045, 0.27, 0.42), hair, neck, (s * 0.18, 0.03, 0.14), bevel=0.02)
            box("HairLongBack", (0.36, 0.05, 0.5), hair, neck, (0, 0.17, 0.1), bevel=0.02)
        elif hs == "bun":
            box("Bun", (0.15, 0.15, 0.13), hair, neck, (0, 0.08, 0.46), bevel=0.05)
        elif hs == "ponytail":
            box("Tie", (0.06, 0.05, 0.05), dark, neck, (0, 0.19, 0.3), bevel=0.015)
            box("Tail", (0.09, 0.08, 0.3), hair, neck, (0, 0.21, 0.13), bevel=0.03)
    head_c = head_s.get("color", "#2A2A2E")
    hm = material("Headwear", head_c, rough=0.8)
    if head_s.get("style") == "cap":
        box("CapCrown", (0.345, 0.345, 0.11), hm, neck, (0, 0, 0.395), bevel=0.04)
        box("CapBrim", (0.3, 0.15, 0.022), hm, neck, (0, -0.22, 0.355), bevel=0.01)
    elif head_s.get("style") == "beanie":
        box("Beanie", (0.35, 0.35, 0.16), hm, neck, (0, 0, 0.37), bevel=0.05)
    elif head_s.get("style") == "hijab":
        box("HijabTop", (0.37, 0.36, 0.09), hm, neck, (0, 0.01, 0.4), bevel=0.04)
        for s in (-1, 1):
            box(f"HijabSide.{s}", (0.035, 0.36, 0.44), hm, neck, (s * 0.185, 0.01, 0.17), bevel=0.02)
        box("HijabBack", (0.37, 0.04, 0.44), hm, neck, (0, 0.18, 0.17), bevel=0.02)
        box("HijabDrape", (0.42, 0.36, 0.14), hm, neck, (0, 0.0, -0.06), bevel=0.04)

    # ---------------------------------------------------------------- face: eyes or glasses, beard, smile
    gs = glass_s.get("style", "none")
    if gs not in ("sunglasses", "aviator"):
        white = material("EyeWhite", "#F4F1EA", rough=0.4)
        for s in (-1, 1):
            box(f"EyeWhite.{s}", (0.08, 0.012, 0.045), white, neck, (s * 0.075, -0.162, 0.2), bevel=0.008)
            box(f"Pupil.{s}", (0.038, 0.016, 0.045), dark, neck, (s * 0.068, -0.165, 0.2), bevel=0.008)
            box(f"Brow.{s}", (0.09, 0.02, 0.022), material("Brow", hair_s.get("brows", hair_c)), neck,
                (s * 0.075, -0.164, 0.255), bevel=0.006)
    if gs != "none":
        frame_m = material("Frame", glass_s.get("frame", "#D9DDE2"), rough=0.2, metal=0.8 if gs == "aviator" else 0.2)
        if gs in ("sunglasses", "aviator"):
            lens = material("Lens", glass_s.get("lens", "#2D4F8F"), rough=0.05, coat=1.0)
            for s in (-1, 1):
                box(f"Lens.{s}", (0.118, 0.022, 0.088), lens, neck, (s * 0.077, -0.168, 0.205), bevel=0.02)
        else:   # clear glasses: rims only
            for s in (-1, 1):
                for i, (sx, sz, dx, dz) in enumerate(((0.12, 0.012, 0, 0.042), (0.12, 0.012, 0, -0.042),
                                                      (0.012, 0.09, -0.056, 0), (0.012, 0.09, 0.056, 0))):
                    box(f"Rim.{s}.{i}", (sx, 0.016, sz), frame_m, neck, (s * 0.077 + dx, -0.172, 0.205 + dz), bevel=0.004)
        for s in (-1, 1):
            box(f"Temple.{s}", (0.014, 0.3, 0.014), frame_m, neck, (s * 0.166, -0.02, 0.235), bevel=0.004)
        box("GlassBar", (0.3, 0.02, 0.016), frame_m, neck, (0, -0.172, 0.251), bevel=0.005)
        box("Bridge", (0.05, 0.02, 0.014), frame_m, neck, (0, -0.172, 0.222), bevel=0.005)
    bs = beard_s.get("style", "none")
    beard = _grizzle("Beard", beard_s.get("color", hair_c), beard_s.get("grey", 0.0))
    if bs in ("stubble", "short", "full"):
        big = {"stubble": 0.85, "short": 1.0, "full": 1.35}[bs]
        for s in (-1, 1):
            box(f"BeardSide.{s}", (0.02, 0.2, 0.12 * big), beard, neck, (s * 0.157, -0.04, 0.06 - 0.02 * (big - 1)),
                bevel=0.008)
        box("Beard", (0.3, 0.03, 0.1 * big), beard, neck, (0, -0.153, 0.045 - 0.04 * (big - 1)), bevel=0.012)
        box("BeardChin", (0.2, 0.22, 0.05), beard, neck, (0, -0.04, -0.005 - 0.04 * (big - 1)), bevel=0.012)
    if bs in ("goatee",):
        box("Goatee", (0.1, 0.03, 0.09), beard, neck, (0, -0.153, 0.03), bevel=0.01)
    if bs in ("stubble", "short", "full", "goatee", "mustache"):
        box("Mustache", (0.15, 0.03, 0.026), beard, neck, (0, -0.166, 0.105), bevel=0.008)
    smile = box("Smile", (0.12, 0.02, 0.032), teeth, neck, (0, -0.172, 0.066), bevel=0.008)
    if bs in ("none", "mustache"):
        box("Lip", (0.14, 0.016, 0.012), material("Lip", "#7A3E35"), neck, (0, -0.17, 0.046), bevel=0.004)

    # ---------------------------------------------------------------- arms: shoulder and elbow pivots
    long_sleeve = style in ("shirt", "blazer", "hoodie", "sweater", "longsleeve")
    arms = {}
    for side, s in (("R", -1), ("L", 1)):
        sh = empty(f"Shoulder.{side}", torso, (s * 0.31, 0, 0.55), 0.1)
        sh.rotation_mode = "QUATERNION"
        box(f"Sleeve.{side}", (0.17, 0.17, 0.21), top, sh, (0, 0, -0.08), bevel=0.03)
        box(f"Upper.{side}", (0.105, 0.105, 0.14), top if long_sleeve else skin, sh, (0, 0, -0.22), bevel=0.02)
        el = empty(f"Elbow.{side}", sh, (0, 0, -0.29), 0.08)
        el.rotation_mode = "QUATERNION"
        box(f"Fore.{side}", (0.105, 0.105, 0.25) if long_sleeve else (0.1, 0.1, 0.25), top if long_sleeve else skin,
            el, (0, 0, -0.12), bevel=0.02)
        box(f"Hand.{side}", (0.1, 0.11, 0.1), skin, el, (0, 0, -0.3), bevel=0.025)
        if side == "L" and "watch" in acc:
            box("WatchBand", (0.115, 0.115, 0.045), material("WatchBand", "#2A2A2E"), el, (0, 0, -0.215), bevel=0.012)
            box("WatchFace", (0.02, 0.06, 0.055), silver, el, (0.062, 0, -0.215), bevel=0.01)
        if side == "R" and "bracelet" in acc:
            box("Bracelet", (0.115, 0.115, 0.03), silver, el, (0, 0, -0.225), bevel=0.012)
        arms[side] = (sh, el)
    return dict(root=root, legs=legs, torso=torso, neck=neck, arms=arms, smile=smile)


def build_box():
    """The classic moving box (for walking out without Clawd): cardboard, a plant, a mug and a laptop poking out.
    Origin at the bottom centre, about 0.5 wide."""
    card = material("Cardboard", "#B98A55", rough=0.9)
    tape = material("Tape", "#D8C29A", rough=0.5)
    root = empty("Box", size=0.3)
    box("BoxBody", (0.52, 0.36, 0.3), card, root, (0, 0, 0.15), bevel=0.012)
    box("BoxTape", (0.53, 0.06, 0.02), tape, root, (0, 0, 0.3), bevel=0.004)
    for s in (-1, 1):   # open flaps
        f = box(f"Flap.{s}", (0.52, 0.012, 0.16), card, root, (0, s * 0.19, 0.36), bevel=0.004)
        f.rotation_euler = (s * 0.5, 0, 0)
    box("Pot", (0.1, 0.1, 0.1), material("Pot", "#C0563C", rough=0.7), root, (-0.15, 0.05, 0.33), bevel=0.015)
    leaf = material("Leaf", "#3FA34D", rough=0.6)
    for i, (dx, dz, sz) in enumerate(((-0.03, 0.43, 0.08), (0.03, 0.47, 0.07), (0.0, 0.52, 0.06))):
        box(f"Leaf.{i}", (sz, sz, sz), leaf, root, (-0.15 + dx, 0.05, dz), bevel=0.02)
    box("Mug", (0.08, 0.08, 0.1), material("Mug", "#F4F1EA", rough=0.4), root, (0.16, -0.04, 0.33), bevel=0.012)
    box("Laptop", (0.3, 0.02, 0.2), material("Laptop", "#9DA3AB", rough=0.3, metal=0.7), root, (0.0, 0.1, 0.36),
        bevel=0.01)
    return root
