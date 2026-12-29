"""공통 아바타(골격/근육/반투명 피부/리그)와 장면 생성 도구.

좌표: Z 위, 아바타 정면 -Y, 캐릭터 왼쪽 +X. 단위 m.
모든 포즈는 해석적으로 계산해 프레임마다 bake 한다(런타임 driver/handler 없음).
근육 색과 두께는 부착점 경로 길이의 상대값이며 근활성/EMG/힘이 아니다.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
FRAMES = 120
FPS = 30
V = Vector

# ---------------------------------------------------------------- 리그 정의
UPPER_ARM = (V((0.19, 0, 1.42)), V((0.25, 0, 1.14)), V((0.29, 0, 0.89)), V((0.303, 0, 0.82)))
TORSO_BONES = [
    ("pelvis", None, (0, 0, 0.95), (0, 0, 1.08)),
    ("spine", "pelvis", (0, 0, 1.08), (0, 0, 1.25)),
    ("chest", "spine", (0, 0, 1.25), (0, 0, 1.47)),
    ("neck", "chest", (0, 0, 1.47), (0, 0, 1.56)),
    ("head", "neck", (0, 0, 1.56), (0, 0, 1.78)),
]
SIDES = (("L", 1), ("R", -1))


def mirrored(point, s):
    return V((point[0] * s, point[1], point[2]))


def bone_table():
    bones = [(n, p, V(h), V(t)) for n, p, h, t in TORSO_BONES]
    sh, el, wr, hd = UPPER_ARM
    for side, s in SIDES:
        bones += [
            (f"clavicle.{side}", "chest", V((0.025 * s, 0, 1.44)), mirrored(sh, s)),
            (f"upper_arm.{side}", f"clavicle.{side}", mirrored(sh, s), mirrored(el, s)),
            (f"forearm.{side}", f"upper_arm.{side}", mirrored(el, s), mirrored(wr, s)),
            (f"hand.{side}", f"forearm.{side}", mirrored(wr, s), mirrored(hd, s)),
            (f"thigh.{side}", "pelvis", V((0.095 * s, 0, 0.95)), V((0.095 * s, 0, 0.51))),
            (f"shin.{side}", f"thigh.{side}", V((0.095 * s, 0, 0.51)), V((0.095 * s, 0, 0.09))),
            (f"foot.{side}", f"shin.{side}", V((0.095 * s, 0, 0.09)), V((0.095 * s, -0.15, 0.035))),
        ]
    return bones


def aim(head, tail, xref=V((1, 0, 0))):
    """head→tail 을 bone Y 축, xref 를 X 축 기준으로 하는 4x4 행렬."""
    y = (tail - head).normalized()
    x = xref - y * xref.dot(y)
    if x.length < 1e-5:
        x = V((0, 0, 1)) - y * y.z
    x.normalize()
    z = x.cross(y).normalized()
    m = Matrix.Identity(4)
    for i in range(3):
        m[i][0], m[i][1], m[i][2], m[i][3] = x[i], y[i], z[i], head[i]
    return m


def two_bone_ik(start, target, a, b, pole):
    delta = target - start
    d = max(abs(a - b) + 0.01, min(delta.length, (a + b) * 0.998))
    u = delta.normalized()
    perp = (pole - u * pole.dot(u)).normalized()
    cos_a = max(-1.0, min(1.0, (a * a + d * d - b * b) / (2 * a * d)))
    mid = start + a * (u * cos_a + perp * math.sqrt(1 - cos_a * cos_a))
    return mid, start + u * d


# ---------------------------------------------------------------- 장면 기본
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0  # 초기화가 백업 설정을 되살리므로 여기서 끈다
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start, scene.frame_end = 1, FRAMES


def collection(name):
    col = bpy.data.collections.get(name)
    if not col:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def material(name, color, rough=0.5, metal=0.0, alpha=1.0):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Alpha"].default_value = alpha
    return mat


def mesh_object(name, bm, col, mat, smooth=True):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    collection(col).objects.link(obj)
    return obj


def add_sphere(bm, center, radius, scale=(1, 1, 1), sub=3, matrix=None):
    res = bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=radius)
    for v in res["verts"]:
        co = V((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
        v.co = (matrix @ co if matrix else co) + V(center)
    return res["verts"]


def add_capsule(bm, p0, p1, r0, r1, sub=2):
    part = bmesh.new()
    add_sphere(part, p0, r0, sub=sub)
    add_sphere(part, p1, r1, sub=sub)
    hull = bmesh.ops.convex_hull(part, input=part.verts)
    interior = list({e for e in hull["geom_interior"] if isinstance(e, bmesh.types.BMVert)})
    bmesh.ops.delete(part, geom=interior, context="VERTS")
    bmesh.ops.recalc_face_normals(part, faces=part.faces)
    tmp = bpy.data.meshes.new("tmp")
    part.to_mesh(tmp)
    part.free()
    bm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)


def bind(obj, arm, weights):
    """weights: 정점별 {bone: weight}."""
    groups = {}
    for i, per_vertex in enumerate(weights):
        for bone, w in per_vertex.items():
            if bone not in groups:
                groups[bone] = obj.vertex_groups.new(name=bone)
            groups[bone].add([i], w, "REPLACE")
    mod = obj.modifiers.new("Rig", "ARMATURE")
    mod.object = arm
    mod.use_deform_preserve_volume = True


def rigid(obj, arm, bone):
    bind(obj, arm, [{bone: 1.0}] * len(obj.data.vertices))


# ---------------------------------------------------------------- 아바타
def build_armature():
    data = bpy.data.armatures.new("HumanRig")
    arm = bpy.data.objects.new("HumanRig", data)
    collection("Rig").objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for name, parent, head, tail in bone_table():
        eb = data.edit_bones.new(name)
        eb.head, eb.tail = head, tail
        eb.align_roll(aim(head, tail).col[2].to_3d())
        if parent:
            eb.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    arm.hide_render = True
    data.display_type = "STICK"
    return arm


def skin_capsules():
    """(bone, p0, p1, r0, r1) — 외피 형태이자 자동 weight 기준."""
    caps = [
        ("pelvis", (-0.07, 0.005, 0.95), (0.07, 0.005, 0.95), 0.105, 0.105),
        ("pelvis", (0, 0.0, 0.97), (0, 0, 1.08), 0.135, 0.12),
        ("spine", (0, 0, 1.09), (0, 0, 1.22), 0.118, 0.13),
        ("chest", (0, 0.0, 1.25), (0, 0, 1.36), 0.14, 0.15),
        ("chest", (-0.09, 0, 1.37), (0.09, 0, 1.37), 0.108, 0.108),
        ("neck", (0, 0, 1.45), (0, -0.005, 1.60), 0.058, 0.052),
        ("head", (0, -0.01, 1.64), (0, -0.012, 1.69), 0.088, 0.1),
    ]
    sh, el, wr, hd = UPPER_ARM
    for side, s in SIDES:
        m = lambda p: tuple(mirrored(p, s))
        caps += [
            (f"clavicle.{side}", m((0.04, 0, 1.43)), m((0.175, 0, 1.41)), 0.07, 0.072),
            (f"upper_arm.{side}", m(sh), m(el), 0.066, 0.042),
            (f"forearm.{side}", m(el), m(wr), 0.046, 0.028),
            (f"hand.{side}", m(wr), m(hd), 0.03, 0.036),
            (f"thigh.{side}", (0.095 * s, 0, 0.93), (0.095 * s, 0, 0.51), 0.094, 0.058),
            (f"shin.{side}", (0.095 * s, 0.004, 0.51), (0.095 * s, 0.014, 0.36), 0.058, 0.062),
            (f"shin.{side}", (0.095 * s, 0.014, 0.36), (0.095 * s, 0, 0.1), 0.062, 0.035),
            (f"foot.{side}", (0.095 * s, 0, 0.07), (0.095 * s, -0.14, 0.04), 0.045, 0.038),
        ]
    return caps


def segment_distance(p, a, b, r0, r1):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (p - (a + ab * t)).length - (r0 + (r1 - r0) * t)


def compute_weights(coords):
    caps = [(n, V(a), V(b), r0, r1) for n, a, b, r0, r1 in skin_capsules()]
    result = []
    for co in coords:
        best = {}
        for name, a, b, r0, r1 in caps:
            d = segment_distance(co, a, b, r0, r1)
            best[name] = min(d, best.get(name, 1e9))
        top = sorted(best.items(), key=lambda kv: kv[1])[:3]
        floor = top[0][1]
        raw = {n: math.exp(-(d - floor) / 0.016) for n, d in top}
        total = sum(raw.values())
        result.append({n: w / total for n, w in raw.items() if w / total > 0.01})
    return result


def skin_material():
    mat = bpy.data.materials.new("skin_translucent")
    mat.use_nodes = True
    mat.surface_render_method = "BLENDED"
    mat.use_transparency_overlap = False
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.56, 0.30, 0.21, 1)
    bsdf.inputs["Roughness"].default_value = 0.55
    bsdf.inputs["Specular IOR Level"].default_value = 0.25
    # 정면은 거의 투명, 윤곽으로 갈수록 불투명(형태 식별용)
    weight = nt.nodes.new("ShaderNodeLayerWeight")
    weight.inputs["Blend"].default_value = 0.35
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.inputs["To Min"].default_value = 0.27
    ramp.inputs["To Max"].default_value = 0.92
    nt.links.new(weight.outputs["Facing"], ramp.inputs["Value"])
    nt.links.new(ramp.outputs["Result"], bsdf.inputs["Alpha"])
    return mat


def build_skin_and_clothing(arm):
    bm = bmesh.new()
    for _, a, b, r0, r1 in skin_capsules():
        add_capsule(bm, a, b, r0, r1)
    skin = mesh_object("Skin", bm, "Skin", skin_material())
    remesh = skin.modifiers.new("remesh", "REMESH")
    remesh.mode, remesh.voxel_size = "VOXEL", 0.011
    smooth = skin.modifiers.new("smooth", "SMOOTH")
    smooth.iterations, smooth.factor = 8, 0.6
    deps = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(skin.evaluated_get(deps))
    skin.modifiers.clear()
    skin.data = mesh
    for poly in mesh.polygons:
        poly.use_smooth = True
    mesh.materials.clear()
    mesh.materials.append(bpy.data.materials["skin_translucent"])
    weights = compute_weights([v.co.copy() for v in mesh.vertices])
    bind(skin, arm, weights)

    # 반바지: 골반~허벅지 상부의 불투명 가림복
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.normal_update()
    keep = lambda v: 0.79 < v.co.z < 1.035 and abs(v.co.x) < 0.2
    index_of = [v.index for v in bm.verts if keep(v)]
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not keep(v)], context="VERTS")
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * 0.006
    shorts = mesh_object("Shorts", bm, "Clothing", material("shorts", (0.015, 0.09, 0.11), rough=0.8))
    bind(shorts, arm, [weights[i] for i in index_of])
    return skin


def build_skeleton(arm):
    ivory = material("bone_ivory", (0.80, 0.74, 0.58), rough=0.6)

    def part(name, bone, fill):
        bm = bmesh.new()
        fill(bm)
        rigid(mesh_object(name, bm, "Skeleton", ivory), arm, bone)

    def long_bone(a, b, r, knob):
        def fill(bm):
            add_capsule(bm, a, b, r, r * 0.85)
            add_sphere(bm, a, knob, sub=2)
            add_sphere(bm, b, knob * 0.9, sub=2)
        return fill

    for bone, z0, z1, n in (("pelvis", 0.99, 1.07, 2), ("spine", 1.09, 1.23, 4), ("chest", 1.25, 1.45, 6), ("neck", 1.48, 1.56, 3)):
        def fill(bm, z0=z0, z1=z1, n=n):
            for i in range(n):
                z = z0 + (z1 - z0) * (i + 0.5) / n
                add_sphere(bm, (0, 0.045, z), 0.026, scale=(1, 0.9, 0.62), sub=2)
        part(f"vertebrae_{bone}", bone, fill)

    def ribs(bm):
        for i in range(6):
            z = 1.39 - i * 0.034
            rx = 0.092 + 0.016 * min(i, 3)
            ry = 0.08 + 0.004 * min(i, 3)
            for s in (-1, 1):
                pts = []
                for k in range(11):
                    a = math.pi * k / 10
                    pts.append(V((s * rx * math.sin(a), 0.045 * math.cos(a) * ry / 0.05 * 0.8 - 0.006, z - 0.035 * k / 10)))
                for a, b in zip(pts, pts[1:]):
                    add_capsule(bm, a, b, 0.0055, 0.0055, sub=1)
        add_capsule(bm, (0, -0.078, 1.37), (0, -0.088, 1.23), 0.013, 0.009)
    part("ribcage", "chest", ribs)

    def skull(bm):
        add_sphere(bm, (0, -0.005, 1.675), 0.072, scale=(0.95, 1.05, 1.0))
        add_sphere(bm, (0, -0.035, 1.625), 0.038, scale=(1.1, 1.0, 0.65))
    part("skull", "head", skull)

    def pelvis_bone(bm):
        for s in (-1, 1):
            add_sphere(bm, (0.072 * s, 0.015, 1.0), 0.062, scale=(0.95, 0.42, 1.0))
            add_capsule(bm, (0.095 * s, 0, 0.95), (0.02 * s, -0.04, 0.9), 0.02, 0.014)
        add_sphere(bm, (0, 0.045, 0.96), 0.038, scale=(1.0, 0.7, 1.25))
    part("pelvis_bone", "pelvis", pelvis_bone)

    sh, el, wr, hd = UPPER_ARM
    for side, s in SIDES:
        m = lambda p: tuple(mirrored(p, s))
        part(f"clavicle_bone.{side}", f"clavicle.{side}", long_bone(m((0.03, -0.055, 1.43)), m((0.175, -0.015, 1.435)), 0.009, 0.013))
        part(f"scapula.{side}", f"clavicle.{side}", lambda bm, s=s: add_sphere(bm, (0.11 * s, 0.072, 1.35), 0.058, scale=(0.85, 0.2, 1.2)))
        part(f"humerus.{side}", f"upper_arm.{side}", long_bone(m(sh), m(el), 0.017, 0.028))
        for suffix, dx in (("radius", 0.014), ("ulna", -0.014)):
            part(f"{suffix}.{side}", f"forearm.{side}", long_bone(m((el.x + dx, 0, el.z - 0.012)), m((wr.x + dx * 0.8, 0, wr.z + 0.008)), 0.0085, 0.013))

        def hand_bones(bm, s=s):
            for k in (-1.5, -0.5, 0.5, 1.5):
                add_capsule(bm, (0.292 * s, k * 0.012, 0.88), (0.303 * s, k * 0.015, 0.82), 0.006, 0.005, sub=1)
        part(f"hand_bones.{side}", f"hand.{side}", hand_bones)
        part(f"femur.{side}", f"thigh.{side}", long_bone((0.095 * s, 0, 0.945), (0.095 * s, 0, 0.53), 0.022, 0.038))
        part(f"patella.{side}", f"thigh.{side}", lambda bm, s=s: add_sphere(bm, (0.095 * s, -0.045, 0.515), 0.022, scale=(1, 0.6, 1.1), sub=2))
        part(f"tibia.{side}", f"shin.{side}", long_bone((0.095 * s, 0, 0.485), (0.095 * s, 0, 0.1), 0.019, 0.032))
        part(f"fibula.{side}", f"shin.{side}", long_bone((0.126 * s, 0.014, 0.47), (0.12 * s, 0.008, 0.1), 0.008, 0.012))

        def foot_bones(bm, s=s):
            add_sphere(bm, (0.095 * s, 0.015, 0.055), 0.03, sub=2)
            for k in (-1, 0, 1):
                add_capsule(bm, (0.095 * s + k * 0.014, -0.01, 0.06), (0.095 * s + k * 0.022, -0.14, 0.03), 0.009, 0.007, sub=1)
        part(f"foot_bones.{side}", f"foot.{side}", foot_bones)


# ---------------------------------------------------------------- 근육
# path: [(bone, (x, y, z) 왼쪽 rest 좌표)], width/thick: 반폭/반두께, out: 두께 방향
def muscle_table():
    def strands(specs):
        return [[(bone, p) for bone, p in s] for s in specs]

    table = {
        "quadriceps": dict(width=0.024, thick=0.019, out=(0, -1, 0), paths=strands([
            [("pelvis", (0.11 + dx, -0.06, 0.95)), ("thigh", (0.095 + dx * 2.1, -0.076, 0.75)),
             ("thigh", (0.095 + dx * 1.1, -0.06, 0.56)), ("thigh", (0.095, -0.062, 0.505)), ("shin", (0.095, -0.042, 0.43))]
            for dx in (-0.022, 0.006, 0.03)])),
        "hamstrings": dict(width=0.022, thick=0.018, out=(0, 1, 0), paths=strands([
            [("pelvis", (0.075, 0.075, 0.91)), ("thigh", (0.095 + dx, 0.062, 0.72)), ("thigh", (0.095 + dx, 0.048, 0.57)), ("shin", (0.095 + dx, 0.03, 0.45))]
            for dx in (-0.028, 0.028)])),
        "gluteus": dict(width=0.05, thick=0.028, out=(0, 1, 0), paths=strands([
            [("pelvis", (0.045, 0.075, 1.04)), ("pelvis", (0.09, 0.095, 0.95)), ("thigh", (0.12, 0.045, 0.84))]])),
        "calves": dict(width=0.022, thick=0.022, out=(0, 1, 0), paths=strands([
            [("thigh", (0.095 + dx, 0.035, 0.54)), ("shin", (0.095 + dx, 0.052, 0.37)), ("shin", (0.095, 0.03, 0.2)), ("shin", (0.095, 0.022, 0.11))]
            for dx in (-0.022, 0.022)])),
        "obliques": dict(width=0.03, thick=0.01, out=(1, -0.4, 0), paths=strands([
            [("chest", (x, y, z)), ("spine", (0.112, -0.055, 1.13)), ("pelvis", (px, -0.06, 1.02))]
            for x, y, z, px in ((0.115, -0.08, 1.27, 0.09), (0.135, -0.035, 1.25, 0.12))])),
        "neck_group": dict(width=0.014, thick=0.012, out=(0, -1, 0), paths=strands([
            [("head", (0.055, 0.0, 1.63)), ("neck", (0.038, -0.052, 1.52)), ("chest", (0.018, -0.092, 1.44))]])),
        "abdominals": dict(width=0.027, thick=0.011, out=(0, -1, 0), paths=strands([
            [("chest", (0.038, -0.122, 1.24)), ("spine", (0.038, -0.112, 1.13)), ("pelvis", (0.036, -0.108, 1.0))]])),
        "pectoralis_major": dict(width=0.024, thick=0.015, out=(0, -1, 0), paths=strands([
            [("chest", (0.016, -0.128, z)), ("chest", (0.09, -0.135, mid)), ("upper_arm", (0.212, -0.045, 1.345))]
            for z, mid in ((1.415, 1.405), (1.37, 1.375), (1.325, 1.335), (1.285, 1.295))])),
        "anterior_deltoid": dict(width=0.022, thick=0.017, out=(0.4, -1, 0), paths=strands([
            [("clavicle", (0.155, -0.045, 1.455)), ("upper_arm", (0.228, -0.058, 1.39)), ("upper_arm", (0.228, -0.022, 1.29))]])),
        "lateral_deltoid": dict(width=0.026, thick=0.018, out=(1, 0, 0), paths=strands([
            [("clavicle", (0.18, 0.005, 1.475)), ("upper_arm", (0.262, 0.005, 1.39)), ("upper_arm", (0.24, 0.0, 1.27))]])),
        "triceps": dict(width=0.022, thick=0.019, out=(0, 1, 0), paths=strands([
            [("upper_arm", (0.195 + dx, 0.035, 1.36)), ("upper_arm", (0.224 + dx, 0.052, 1.27)), ("upper_arm", (0.252, 0.036, 1.14)), ("forearm", (0.254, 0.028, 1.10))]
            for dx in (-0.01, 0.022)])),
        "biceps": dict(width=0.022, thick=0.021, out=(0, -1, 0), paths=strands([
            [("clavicle", (0.18, -0.04, 1.42)), ("upper_arm", (0.222, -0.05, 1.29)), ("upper_arm", (0.242, -0.042, 1.17)), ("forearm", (0.258, -0.022, 1.08))]])),
        "forearm_group": dict(width=0.022, thick=0.02, out=(1, 0, 0), paths=strands([
            [("upper_arm", (0.262, -0.005, 1.155)), ("forearm", (0.272, -0.008, 1.07)), ("forearm", (0.285, 0.0, 0.92))]])),
        "latissimus_dorsi": dict(width=0.028, thick=0.012, out=(0.5, 1, 0), paths=strands([
            [("pelvis" if z < 1.08 else "spine" if z < 1.25 else "chest", (0.024, 0.108, z)),
             ("chest", (x, y, mid)), ("chest", (0.158, 0.052, 1.31)), ("upper_arm", (0.198, 0.012, 1.34))]
            for z, x, y, mid in ((1.06, 0.095, 0.116, 1.14), (1.13, 0.105, 0.122, 1.19), (1.2, 0.115, 0.125, 1.235), (1.27, 0.12, 0.124, 1.275))])),
        "upper_back": dict(width=0.022, thick=0.01, out=(0, 1, 0), paths=strands([
            [("chest", (0.018, 0.11, z)), ("chest", (0.08, 0.125, mid)), ("clavicle", (0.165, 0.06, 1.43))]
            for z, mid in ((1.47, 1.465), (1.405, 1.42), (1.345, 1.37))])),
    }
    return table


def catmull(points, n):
    pts = [points[0]] + points + [points[-1]]
    seg = len(points) - 1
    out = []
    for i in range(n):
        t = i / (n - 1) * seg
        k = min(int(t), seg - 1)
        u = t - k
        p0, p1, p2, p3 = pts[k], pts[k + 1], pts[k + 2], pts[k + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3))
    return out


def poly_length(points):
    return sum((b - a).length for a, b in zip(points, points[1:]))


RINGS, SEGS = 18, 10


def muscle_verts(paths, out, width, thick, bulge):
    width, thick = width * 1.35, thick * 1.2
    verts = []
    for path in paths:
        line = catmull(path, RINGS)
        for i, c in enumerate(line):
            tangent = (line[min(i + 1, RINGS - 1)] - line[max(i - 1, 0)]).normalized()
            n = out - tangent * out.dot(tangent)
            n = n.normalized() if n.length > 1e-4 else tangent.orthogonal().normalized()
            side = tangent.cross(n).normalized()
            t = i / (RINGS - 1)
            profile = 0.16 + 0.84 * math.sin(math.pi * t) ** 0.65
            for k in range(SEGS):
                a = 2 * math.pi * k / SEGS
                verts.append(c + side * math.cos(a) * width * profile * (1 + (bulge - 1) * 0.6)
                             + n * math.sin(a) * thick * profile * bulge)
    return verts


def muscle_faces(n_paths):
    faces = []
    for p in range(n_paths):
        base = p * RINGS * SEGS
        for i in range(RINGS - 1):
            for k in range(SEGS):
                a, b = base + i * SEGS + k, base + i * SEGS + (k + 1) % SEGS
                faces.append((a, b, b + SEGS, a + SEGS))
        faces.append(tuple(base + k for k in range(SEGS))[::-1])
        faces.append(tuple(base + (RINGS - 1) * SEGS + k for k in range(SEGS)))
    return faces


NEUTRAL = (0.36, 0.20, 0.19)
LIGHT = (0.95, 0.56, 0.44)
DARK = (0.30, 0.004, 0.006)


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def build_muscles(rest, poses, targets):
    """poses: 프레임별 {bone: pose matrix}. targets: 색을 변화시킬 근육 id."""
    report = {}
    for muscle_id, spec in muscle_table().items():
        for side, s in SIDES:
            def bone_name(b):
                return b if b in ("pelvis", "spine", "chest", "neck", "head") else f"{b}.{side}"

            local_paths = [[(bone_name(b), rest[bone_name(b)].inverted() @ mirrored(p, s)) for b, p in path] for path in spec["paths"]]
            anchor = local_paths[0][len(local_paths[0]) // 2][0]
            out_local = rest[anchor].to_3x3().inverted() @ mirrored(spec["out"], s)
            frames, lengths = [], []
            for pose in poses:
                world = [[pose[b] @ p for b, p in path] for path in local_paths]
                frames.append((world, pose[anchor].to_3x3() @ out_local))
                lengths.append(sum(poly_length(p) for p in world) / len(world))
            lmin, lmax = min(lengths), max(lengths)
            moving = lmax > 1e-6 and (lmax - lmin) / lmax >= 0.03
            is_target = muscle_id in targets
            shortening = [max(0.0, min(1.0, (lmax - L) / (lmax - lmin))) if moving else 0.5 for L in lengths]

            name = f"muscle_{muscle_id}.{side}"
            mat = material(name, mix(LIGHT, DARK, shortening[0]) if is_target and moving else NEUTRAL, rough=0.45)
            coords = [muscle_verts(w, o, spec["width"], spec["thick"], 0.82 + 0.42 * sh) for (w, o), sh in zip(frames, shortening)]
            mesh = bpy.data.meshes.new(name)
            mesh.from_pydata(coords[0], [], muscle_faces(len(local_paths)))
            for poly in mesh.polygons:
                poly.use_smooth = True
            mesh.materials.append(mat)
            obj = bpy.data.objects.new(name, mesh)
            collection("Muscles").objects.link(obj)

            if any((a - b).length > 1e-4 for f in coords[1:] for a, b in zip(f, coords[0])):
                obj.shape_key_add(name="Basis")
                for f in range(1, FRAMES):
                    key = obj.shape_key_add(name=f"f{f + 1:03d}", from_mix=False)
                    for i, co in enumerate(coords[f]):
                        key.data[i].co = co
                    for frame, value in ((f, 0.0), (f + 1, 1.0), (f + 2, 0.0)):
                        key.value = value
                        key.keyframe_insert("value", frame=frame)
            if is_target and moving:
                socket = mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"]
                for f, sh in enumerate(shortening, 1):
                    socket.default_value = (*mix(LIGHT, DARK, sh), 1)
                    socket.keyframe_insert("default_value", frame=f)
            report[f"{muscle_id}.{side}"] = {
                "target": is_target,
                "lengthMinM": round(lmin, 4),
                "lengthMaxM": round(lmax, 4),
                "relativeChange": round((lmax - lmin) / lmax, 4),
                "colorAnimated": is_target and moving,
                "shortening": {str(f): round(shortening[f - 1], 3) for f in (1, 31, 61, 91, 120)},
            }
    return report


# ---------------------------------------------------------------- 포즈 → 리그
def rotate_x(angle):
    return Matrix.Rotation(angle, 4, "X")


def solve_pose(rest, spec):
    """spec: hip(Vector), lean(rad, +면 뒤로), scap(Vector),
    hand(side)->(grip, pole), leg(side)->(knee, ankle, foot_dir)."""
    hip = V(spec["hip"])
    torso = Matrix.Translation(hip) @ rotate_x(-spec["lean"]) @ Matrix.Translation(V((0, 0, -0.95)))
    pose = {name: torso @ rest[name] for name, *_ in TORSO_BONES}
    info = {}
    sh, el, wr, hd = UPPER_ARM
    a, b, c = (el - sh).length, (wr - el).length, (hd - wr).length
    for side, s in SIDES:
        clav_head = torso @ V((0.025 * s, 0, 1.44))
        shoulder = torso @ mirrored(sh, s) + mirrored(spec.get("scap", V((0, 0, 0))), s)
        pose[f"clavicle.{side}"] = aim(clav_head, shoulder)
        grip, pole = spec["hand"](side, s)
        hand_dir = (grip - shoulder).normalized()
        for _ in range(8):
            wrist_target = grip - hand_dir * c
            elbow, wrist = two_bone_ik(shoulder, wrist_target, a, b, pole)
            hand_dir = ((grip - wrist).normalized() + (wrist - elbow).normalized()).normalized()
            if "hand_dir" in spec:
                hand_dir = spec["hand_dir"](side, s).normalized()
        elbow, wrist = two_bone_ik(shoulder, grip - hand_dir * c, a, b, pole)
        upper, fore = (elbow - shoulder).normalized(), (wrist - elbow).normalized()
        hinge = -upper.cross(fore)
        if hinge.length < 0.02:
            hinge = V((1, 0, 0))
        hinge.normalize()
        pose[f"upper_arm.{side}"] = aim(shoulder, elbow, hinge)
        pose[f"forearm.{side}"] = aim(elbow, wrist, hinge)
        hand_end = wrist + (grip - wrist).normalized() * c
        pose[f"hand.{side}"] = aim(wrist, hand_end, hinge)
        knee, ankle, foot_dir = spec["leg"](side, s)
        hip_joint = torso @ V((0.095 * s, 0, 0.95))
        knee_axis = (knee - hip_joint).cross(ankle - knee)
        knee_axis = knee_axis.normalized() if knee_axis.length > 1e-3 else V((1, 0, 0))
        pose[f"thigh.{side}"] = aim(hip_joint, knee, knee_axis)
        pose[f"shin.{side}"] = aim(knee, ankle, knee_axis)
        pose[f"foot.{side}"] = aim(ankle, ankle + foot_dir.normalized() * 0.16)
        info[side] = {
            "gripErrorM": (hand_end - grip).length,
            "elbowFlexDeg": math.degrees(upper.angle(fore)),
            "kneeFlexDeg": math.degrees((knee - hip_joint).angle(ankle - knee)),
        }
    return pose, info


def animate_armature(arm, poses):
    bones = bone_table()
    rest = {n: arm.data.bones[n].matrix_local.copy() for n, *_ in bones}
    previous = {}
    for f, pose in enumerate(poses, 1):
        for name, parent, *_ in bones:
            base = pose[parent] @ rest[parent].inverted() @ rest[name] if parent else rest[name]
            loc, rot, _ = (base.inverted() @ pose[name]).decompose()
            if name in previous:
                rot.make_compatible(previous[name])
            previous[name] = rot
            pb = arm.pose.bones[name]
            pb.rotation_mode = "QUATERNION"
            pb.location, pb.rotation_quaternion = loc, rot
            pb.keyframe_insert("location", frame=f)
            pb.keyframe_insert("rotation_quaternion", frame=f)


def add_targets(poses):
    """손/발 IK 목표 위치를 확인할 수 있는 guide empty (pose 는 이 값으로 bake 됨)."""
    for side, _ in SIDES:
        for label, bone in (("hand", "hand"), ("foot", "foot")):
            empty = bpy.data.objects.new(f"IK_{label}.{side}", None)
            empty.empty_display_size = 0.04
            collection("Guides").objects.link(empty)
            for f, pose in enumerate(poses, 1):
                m = pose[f"{bone}.{side}"]
                empty.location = m.translation + (m.to_3x3() @ V((0, 0.07, 0)) if label == "hand" else V((0, 0, 0)))
                empty.keyframe_insert("location", frame=f)


# ---------------------------------------------------------------- 기구 도구
def steel(name="frame"):
    colors = {
        "frame": ((0.045, 0.052, 0.065), 0.38, 0.7),
        "chrome": ((0.55, 0.57, 0.6), 0.22, 1.0),
        "pad": ((0.025, 0.027, 0.032), 0.75, 0.0),
        "plate": ((0.11, 0.12, 0.14), 0.5, 0.6),
        "cable": ((0.01, 0.01, 0.012), 0.5, 0.2),
        "accent": ((0.02, 0.23, 0.3), 0.4, 0.3),
    }
    color, rough, metal = colors[name]
    return material(f"equip_{name}", color, rough=rough, metal=metal)


def tube(name, p0, p1, r, mat="frame", segments=16):
    bm = bmesh.new()
    d = V(p1) - V(p0)
    matrix = Matrix.Translation((V(p0) + V(p1)) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=r, radius2=r, depth=d.length, matrix=matrix)
    return mesh_object(name, bm, "Equipment", steel(mat), smooth=False)


def box(name, center, size, mat="frame", tilt=0.0, bevel=0.012):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    obj = mesh_object(name, bm, "Equipment", steel(mat), smooth=False)
    obj.location = center
    obj.rotation_euler.x = tilt
    mod = obj.modifiers.new("bevel", "BEVEL")
    mod.width, mod.segments = bevel, 3
    return obj


def stretch_tube(name, ends, r, mat="cable"):
    """ends: 프레임별 (p0, p1). 길이와 방향을 bake."""
    obj = tube(name, (0, 0, -0.5), (0, 0, 0.5), r, mat, segments=10)
    obj.rotation_mode = "QUATERNION"
    for f, (p0, p1) in enumerate(ends, 1):
        d = V(p1) - V(p0)
        obj.location = (V(p0) + V(p1)) / 2
        obj.rotation_quaternion = d.to_track_quat("Z", "Y")
        obj.scale = (1, 1, d.length)
        for path in ("location", "rotation_quaternion", "scale"):
            obj.keyframe_insert(path, frame=f)
    return obj


def follow(obj, offsets):
    base = V(obj.location)
    for f, offset in enumerate(offsets, 1):
        obj.location = base + V(offset)
        obj.keyframe_insert("location", frame=f)


def weight_stack(x, y, lifts, z0=0.12):
    """lifts: 프레임별 상승 높이(m)."""
    for s in (-1, 1):
        tube(f"stack_guide{s}", (x + s * 0.09, y, 0.06), (x + s * 0.09, y, z0 + 0.72), 0.011, "chrome")
    for i in range(9):
        plate = box(f"stack_plate{i}", (x, y, z0 + i * 0.042), (0.24, 0.12, 0.036), "plate", bevel=0.006)
        if i >= 4:
            follow(plate, [(0, 0, h) for h in lifts])
    box("stack_base", (x, y, 0.05), (0.34, 0.2, 0.06))
    box("stack_top", (x, y, z0 + 0.74), (0.34, 0.14, 0.045))


# ---------------------------------------------------------------- 카메라/조명
def setup_stage(camera_pos, target, lens):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("studio")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.66, 0.71, 0.77, 1)
    bg.inputs["Strength"].default_value = 0.85
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=12)
    mesh_object("floor", bm, "Lighting", material("floor", (0.42, 0.46, 0.52), rough=0.9))
    for name, pos, energy, size in (("key", (2.2, -2.4, 3.0), 90, 1.6), ("fill", (-2.8, -0.8, 1.8), 35, 2.5), ("rim", (-0.6, 2.6, 2.6), 70, 1.2)):
        light = bpy.data.lights.new(name, "AREA")
        light.energy, light.size = energy, size
        obj = bpy.data.objects.new(name, light)
        obj.location = pos
        obj.rotation_euler = (V(target) - V(pos)).to_track_quat("-Z", "Y").to_euler()
        collection("Lighting").objects.link(obj)
    cam = bpy.data.cameras.new("camera")
    cam.lens = lens
    obj = bpy.data.objects.new("camera", cam)
    obj.location = camera_pos
    obj.rotation_euler = (V(target) - V(camera_pos)).to_track_quat("-Z", "Y").to_euler()
    collection("Camera").objects.link(obj)
    scene.camera = obj
    r = scene.render
    r.engine = "BLENDER_EEVEE"
    r.resolution_x, r.resolution_y = 1280, 720
    scene.eevee.taa_render_samples = 32
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = -0.12


# ---------------------------------------------------------------- QA
def collisions(skin, names, frames=(1, 16, 31, 46, 61)):
    """접촉이 없어야 하는 기구가 외피와 교차하는지 검사."""
    scene = bpy.context.scene
    found = {}
    # 손은 그립/바와 의도적으로 접촉하므로 제외
    hand_groups = {g.index for g in skin.vertex_groups if g.name.startswith("hand.")}
    hands = {v.index for v in skin.data.vertices if sum(g.weight for g in v.groups if g.group in hand_groups) > 0.3}
    for frame in frames:
        scene.frame_set(frame)
        deps = bpy.context.evaluated_depsgraph_get()

        def tree(obj, skip=frozenset()):
            ev = obj.evaluated_get(deps)
            mesh = ev.to_mesh()
            verts = [ev.matrix_world @ v.co for v in mesh.vertices]
            polys = [tuple(p.vertices) for p in mesh.polygons if not skip.intersection(p.vertices)]
            ev.to_mesh_clear()
            return BVHTree.FromPolygons(verts, polys)

        body = tree(skin, hands)
        for name in names:
            hits = len(body.overlap(tree(bpy.data.objects[name])))
            if hits:
                found.setdefault(name, {})[str(frame)] = hits
    scene.frame_set(1)
    return found


def phase(frame_index):
    """0(시작) → 1(수축 위치) → 0, 첫/끝 프레임이 이어지는 cos 곡선."""
    return 0.5 - 0.5 * math.cos(2 * math.pi * frame_index / FRAMES)


def parse_args(default_out):
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / default_out))
    parser.add_argument("--force", action="store_true", help="기존 .blend 덮어쓰기 허용")
    args = parser.parse_args(argv)
    out = Path(args.out).resolve()
    if ROOT not in out.parents:
        raise SystemExit(f"출력은 프로젝트 폴더 안이어야 합니다: {out}")
    if out.exists() and not args.force:
        raise SystemExit(f"이미 존재합니다(--force 로 덮어쓰기): {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    return out


def build_exercise(exercise_id, targets, pose_spec, equipment, camera, clear_of, out):
    """pose_spec(p) -> solve_pose 입력, equipment(params, poses) 가 기구 생성."""
    reset_scene()
    arm = build_armature()
    rest = {n: arm.data.bones[n].matrix_local.copy() for n, *_ in bone_table()}
    params = [phase(i) for i in range(FRAMES)]
    solved = [solve_pose(rest, pose_spec(p)) for p in params]
    poses = [s[0] for s in solved]
    animate_armature(arm, poses)
    add_targets(poses)
    skin = build_skin_and_clothing(arm)
    build_skeleton(arm)
    muscles = build_muscles(rest, poses, targets)
    equipment(params, poses)
    setup_stage(*camera)
    infos = [s[1] for s in solved]
    stat = lambda key: [round(min(i[s][key] for i in infos for s in "LR"), 3), round(max(i[s][key] for i in infos for s in "LR"), 3)]
    seam = max((poses[0][b].translation - poses[-1][b].translation).length for b in poses[0])
    qa = {
        "exercise": exercise_id,
        "blenderVersion": bpy.app.version_string,
        "frames": FRAMES,
        "fps": FPS,
        "handToGripErrorM": stat("gripErrorM"),
        "elbowFlexDeg": stat("elbowFlexDeg"),
        "kneeFlexDeg": stat("kneeFlexDeg"),
        "loopSeamMaxJointStepM": round(seam, 4),
        "unintendedIntersections": collisions(skin, clear_of),
        "muscles": muscles,
    }
    qa_path = ROOT / "blender" / "qa" / f"{exercise_id}.json"
    qa_path.parent.mkdir(parents=True, exist_ok=True)
    qa_path.write_text(json.dumps(qa, ensure_ascii=False, indent=2), encoding="utf-8")
    bpy.context.scene["exercise_id"] = exercise_id
    bpy.context.scene["muscle_note"] = "relative path length illustration; not activation/EMG/force"
    bpy.context.scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
    print("SAVED", out)
    print("QA", json.dumps({k: v for k, v in qa.items() if k != "muscles"}, ensure_ascii=False))
    print("MUSCLES", {k: v["relativeChange"] for k, v in muscles.items() if v["target"]})
