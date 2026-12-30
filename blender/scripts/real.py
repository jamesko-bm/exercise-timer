"""BodyParts3D 해부 메시 기반 아바타.

BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International.
변경: 좌표/단위 변환, 리깅, 손가락 굽힘, 외피 remesh, 가림복, 재질, 애니메이션.
광배근과 복직근은 원본에 없어 이 프로젝트에서 골격·외피에 맞춰 직접 만든 근사 형상이다.
"""
import json
import math
import re
import sys
from collections import defaultdict

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

import common as c
import style_timing
import widen
from common import (  # noqa: F401  (build 스크립트가 real 을 common 처럼 사용)
    FPS, FRAMES, ROOT, V, aim, box, collection, follow, material, mesh_object, parse_args,
    phase, rigid, steel, stretch_tube, tube, two_bone_ik, weight_stack,
)

DATA = ROOT / "blender" / "external" / "bodyparts3d"
OBJ = DATA / "isa_BP3D_4.0_obj_99"
SIDES = (("L", 1), ("R", -1))
CURL_R = 0.027  # 손가락이 감싸는 반지름(그립 중심까지)


# ---------------------------------------------------------------- 원본 읽기
def element_table():
    by_name, names = defaultdict(set), defaultdict(list)
    for line in (DATA / "isa_element_parts.txt").read_text(encoding="utf-8").splitlines()[1:]:
        _, name, element = line.split("\t")
        by_name[name].add(element)
        names[element].append(name)
    return by_name, names


def specific_name(element, by_name, names):
    return min(names[element], key=lambda n: (len(by_name[n]), len(n)))


Y0 = 0.0  # 고관절 y 를 0 으로 맞추는 보정


def load_obj(element):
    verts, faces = [], []
    for line in (OBJ / f"{element}.obj").read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("v "):
            x, y, z = map(float, line.split()[1:4])
            verts.append((x * 0.001, y * 0.001 - Y0, (z + 78) * 0.001))
        elif line.startswith("f "):
            faces.append([int(p.split("/")[0]) - 1 for p in line.split()[1:]])
    return np.array(verts, dtype=np.float64), faces


# ---------------------------------------------------------------- 관절 위치
def sphere_center(points):
    a = np.c_[2 * points, np.ones(len(points))]
    b = (points ** 2).sum(axis=1)
    return np.linalg.lstsq(a, b, rcond=None)[0][:3]


def end_center(verts, frac, top):
    z = verts[:, 2]
    span = z.max() - z.min()
    mask = z > z.max() - span * frac if top else z < z.min() + span * frac
    return verts[mask].mean(axis=0)


class Body:
    def __init__(self):
        global Y0
        self.by_name, self.names = element_table()
        Y0 = 0.0
        femur, _ = load_obj(next(iter(self.by_name["left femur"])))
        head = femur[femur[:, 2] > femur[:, 2].max() - 0.05]
        head = head[head[:, 0] < np.median(head[:, 0])]
        Y0 = float(sphere_center(head)[1])
        self.joints = {}
        for side, s in SIDES:
            word = "left" if s > 0 else "right"
            get = lambda n: np.vstack([load_obj(e)[0] for e in sorted(self.by_name[n.format(word)])])
            femur = get("{} femur")
            head = femur[femur[:, 2] > femur[:, 2].max() - 0.05]
            head = head[np.abs(head[:, 0]) < np.median(np.abs(head[:, 0]))]
            tibia, humerus = get("{} tibia"), get("{} humerus")
            clavicle = get("{} clavicle")
            forearm = np.vstack([get("{} radius"), get("{} ulna")])
            wrist = end_center(forearm, 0.05, False)
            knuckle = end_center(get("proximal phalanx of {} middle finger"), 0.15, True)
            toe = get("distal phalanx of {} big toe").mean(axis=0)
            j = {
                "hip": sphere_center(head), "knee": end_center(femur, 0.05, False),
                "ankle": end_center(tibia, 0.04, False), "toe": toe,
                "shoulder": end_center(humerus, 0.11, True), "elbow": end_center(humerus, 0.07, False),
                "wrist": wrist, "knuckle": knuckle,
                "clav": clavicle[np.abs(clavicle[:, 0]) < np.abs(clavicle[:, 0]).min() + 0.015].mean(axis=0),
            }
            self.joints[side] = {k: V(v.tolist()) for k, v in j.items()}
        one = lambda n: V(np.vstack([load_obj(e)[0] for e in sorted(self.by_name[n])]).mean(axis=0).tolist())
        self.pelvis_head = (self.joints["L"]["hip"] + self.joints["R"]["hip"]) / 2
        self.torso = [
            ("pelvis", None, self.pelvis_head, one("fifth lumbar vertebra")),
            ("spine", "pelvis", one("fifth lumbar vertebra"), one("tenth thoracic vertebra")),
            ("chest", "spine", one("tenth thoracic vertebra"), one("seventh cervical vertebra")),
            ("neck", "chest", one("seventh cervical vertebra"), one("atlas")),
            ("head", "neck", one("atlas"), one("atlas") + V((0, -0.005, 0.16))),
        ]
        # 손: 방향 d, 손바닥 법선 p(해부학 자세 = 앞)
        for side, _ in SIDES:
            j = self.joints[side]
            d = (j["knuckle"] - j["wrist"]).normalized()
            p = V((0, -1, 0))
            p = (p - d * p.dot(d)).normalized()
            j["dir"], j["palm"] = d, p
            j["hand_len"] = (j["knuckle"] - j["wrist"]).length
            j["grip"] = j["knuckle"] + p * CURL_R
        lengths = lambda a, b: (self.joints["L"][b] - self.joints["L"][a]).length
        self.thigh, self.shin = lengths("hip", "knee"), lengths("knee", "ankle")

    def bone_table(self):
        bones = list(self.torso)
        for side, _ in SIDES:
            j = self.joints[side]
            bones += [
                (f"clavicle.{side}", "chest", j["clav"], j["shoulder"]),
                (f"upper_arm.{side}", f"clavicle.{side}", j["shoulder"], j["elbow"]),
                (f"forearm.{side}", f"upper_arm.{side}", j["elbow"], j["wrist"]),
                (f"hand.{side}", f"forearm.{side}", j["wrist"], j["knuckle"]),
                (f"thigh.{side}", "pelvis", j["hip"], j["knee"]),
                (f"shin.{side}", f"thigh.{side}", j["knee"], j["ankle"]),
                (f"foot.{side}", f"shin.{side}", j["ankle"], j["toe"]),
            ]
        return bones

    def curl(self, verts):
        """손허리손가락관절 너머의 정점을 그립 둘레로 감는다(피부와 손가락뼈에 동일 적용)."""
        out = verts.copy()
        for side, s in SIDES:
            j = self.joints[side]
            d, p = np.array(j["dir"]), np.array(j["palm"])
            lat = np.cross(d, p)
            wrist, knuckle = np.array(j["wrist"]), np.array(j["knuckle"])
            rel = verts - knuckle
            along, depth, side_off = rel @ d, rel @ p, rel @ lat
            mask = (along > 0) & (along < 0.12) & (np.abs(depth) < 0.035) & (np.abs(side_off) < 0.05) & (verts[:, 2] < wrist[2])
            phi = np.minimum(along[mask] / CURL_R, 3.9)
            radius = CURL_R - depth[mask]
            out[mask] = (knuckle + p * CURL_R + np.outer(-np.cos(phi) * radius, p) + np.outer(np.sin(phi) * radius, d)
                         + np.outer(side_off[mask], lat))
        return out


# ---------------------------------------------------------------- 리그
def build_armature(body):
    data = bpy.data.armatures.new("HumanRig")
    arm = bpy.data.objects.new("HumanRig", data)
    collection("Rig").objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for name, parent, head, tail in body.bone_table():
        eb = data.edit_bones.new(name)
        eb.head, eb.tail = head, tail
        eb.align_roll(aim(head, tail).col[2].to_3d())
        if parent:
            eb.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    arm.hide_render = True
    data.display_type = "STICK"
    return arm


def torso_weights(body, z):
    """높이에 따라 pelvis/spine/chest/neck/head 를 부드럽게 섞는다."""
    names = [t[0] for t in body.torso]
    centers = [(t[2].z + t[3].z) / 2 for t in body.torso]
    if z <= centers[0]:
        return {names[0]: 1.0}
    for i in range(len(centers) - 1):
        if z <= centers[i + 1]:
            t = (z - centers[i]) / (centers[i + 1] - centers[i])
            t = t * t * (3 - 2 * t)
            return {names[i]: 1 - t, names[i + 1]: t}
    return {names[-1]: 1.0}


# ---------------------------------------------------------------- 골격
def bone_target(name, z):
    side_bones = [
        (r"clavicle|scapula", "clavicle"), (r"humerus", "upper_arm"), (r"radius|ulna", "forearm"),
        (r"metacarpal|finger|thumb|scaphoid|lunate|triquetral|pisiform|trapezium|trapezoid|capitate|hamate", "hand"),
        (r"femur|patella", "thigh"), (r"tibia|fibula", "shin"),
        (r"calcaneus|talus|navicular|cuboid|cuneiform|metatarsal|toe|sesamoid bone of .*foot", "foot"),
    ]
    for pattern, bone in side_bones:
        if re.search(pattern, name):
            return bone, True
    if name == "body of organ":  # 원본에서 흉골 몸통이 이 이름으로만 분류된다
        return "chest", False
    if name == "intervertebral disk":
        return ("spine" if z < 1.25 else "chest"), False
    if re.search(r"hip bone|sacrum|coccyx", name):
        return "pelvis", False
    if re.search(r"lumbar|(tenth|eleventh|twelfth) thoracic", name):
        return "spine", False
    if re.search(r"thoracic|rib|stern|manubrium|xiphoid|costal cartilage", name):
        return "chest", False
    if re.search(r"cervical|atlas|axis|hyoid", name):
        return "neck", False
    return "head", False


def tinted_material(name, color, rough, noise_scale, strength):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rough
    coord = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = noise_scale
    noise.inputs["Detail"].default_value = 6
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*[x * (1 - strength) for x in color], 1)
    ramp.color_ramp.elements[1].color = (*color, 1)
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.38, 0.66
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def new_object(name, verts, faces, col, mat):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.validate()
    for poly in mesh.polygons:
        poly.use_smooth = True
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    collection(col).objects.link(obj)
    return obj


def build_skeleton(body, arm):
    ivory = tinted_material("bone_real", (0.78, 0.69, 0.50), 0.55, 90, 0.28)
    elements = set(body.by_name["bone organ"])
    for name, ids in body.by_name.items():
        if re.search(r"sternum|manubrium|xiphoid|costal cartilage|intervertebral disk|^coccyx", name):
            elements |= ids
    groups = defaultdict(lambda: [[], [], []])  # key -> verts, faces, weights
    for element in sorted(elements):
        verts, faces = load_obj(element)
        name = specific_name(element, body.by_name, body.names)
        bone, sided = bone_target(name, verts[:, 2].mean())
        if sided:
            side = "L" if verts[:, 0].mean() > 0 else "R"
            bone = f"{bone}.{side}"
        if bone.startswith("hand"):
            verts = body.curl(verts)
        weights = {bone: 1.0}
        if "patella" in name:
            weights = {bone: 0.5, bone.replace("thigh", "shin"): 0.5}
        key = bone if not bone.startswith("hand") else f"hand_bones.{bone[-1]}"
        g = groups[f"{key}{'_patella' if 'patella' in name else ''}"]
        offset = len(g[0])
        g[0].extend(verts)
        g[1].extend([[i + offset for i in f] for f in faces])
        g[2].extend([weights] * len(verts))
    for key, (verts, faces, weights) in groups.items():
        c.bind(new_object(f"skeleton_{key}", verts, faces, "Skeleton", ivory), arm, weights)


# ---------------------------------------------------------------- 외피
def skin_material():
    mat = bpy.data.materials.new("skin_translucent")
    mat.use_nodes = True
    mat.surface_render_method = "BLENDED"
    mat.use_transparency_overlap = False
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.42
    bsdf.inputs["Specular IOR Level"].default_value = 0.35
    coord = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 28
    noise.inputs["Detail"].default_value = 8
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.50, 0.25, 0.17, 1)
    ramp.color_ramp.elements[1].color = (0.68, 0.38, 0.26, 1)
    weight = nt.nodes.new("ShaderNodeLayerWeight")
    weight.inputs["Blend"].default_value = 0.32
    alpha = nt.nodes.new("ShaderNodeMapRange")
    alpha.inputs["To Min"].default_value = 0.13
    alpha.inputs["To Max"].default_value = 0.80
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.2
    bump.inputs["Distance"].default_value = 0.0015
    nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(weight.outputs["Facing"], alpha.inputs["Value"])
    # 대상 근육 위는 더 투명하게(veil), 머리는 덜 투명하게(head)
    veil = nt.nodes.new("ShaderNodeAttribute")
    veil.attribute_name = "veil"
    thin = nt.nodes.new("ShaderNodeMapRange")
    thin.inputs["To Min"].default_value, thin.inputs["To Max"].default_value = 1.0, 0.22
    faded = nt.nodes.new("ShaderNodeMath")
    faded.operation = "MULTIPLY"
    head = nt.nodes.new("ShaderNodeAttribute")
    head.attribute_name = "head"
    solid = nt.nodes.new("ShaderNodeMapRange")
    solid.inputs["To Max"].default_value = 0.78
    both = nt.nodes.new("ShaderNodeMath")
    both.operation = "MAXIMUM"
    nt.links.new(veil.outputs["Fac"], thin.inputs["Value"])
    nt.links.new(alpha.outputs["Result"], faded.inputs[0])
    nt.links.new(thin.outputs["Result"], faded.inputs[1])
    nt.links.new(head.outputs["Fac"], solid.inputs["Value"])
    nt.links.new(faded.outputs[0], both.inputs[0])
    nt.links.new(solid.outputs["Result"], both.inputs[1])
    nt.links.new(both.outputs[0], bsdf.inputs["Alpha"])
    return mat


def build_skin(body, arm):
    verts, faces = load_obj(next(iter(body.by_name["skin"])))
    verts = body.curl(verts)
    # 성기 부위는 평탄화(비식별·가림 원칙)
    hip = body.pelvis_head.z
    crotch = (np.abs(verts[:, 0]) < 0.065) & (verts[:, 2] > hip - 0.13) & (verts[:, 2] < hip + 0.03) & (verts[:, 1] < -0.075)
    verts[crotch, 1] = -0.075 + (verts[crotch, 1] + 0.075) * 0.08
    skin = new_object("Skin", verts, faces, "Skin", skin_material())
    remesh = skin.modifiers.new("remesh", "REMESH")
    remesh.mode, remesh.voxel_size = "VOXEL", 0.0065
    smooth = skin.modifiers.new("smooth", "SMOOTH")
    smooth.iterations, smooth.factor = 4, 0.5
    deps = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(skin.evaluated_get(deps))
    skin.modifiers.clear()
    skin.data = mesh
    # 가장 큰 연결 덩어리만 남긴다(remesh 가 만든 내부 조각 제거)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    seen, islands = set(), []
    for start in bm.verts:
        if start in seen:
            continue
        stack, island = [start], []
        seen.add(start)
        while stack:
            v = stack.pop()
            island.append(v)
            for e in v.link_edges:
                o = e.other_vert(v)
                if o not in seen:
                    seen.add(o)
                    stack.append(o)
        islands.append(island)
    islands.sort(key=len, reverse=True)
    bmesh.ops.delete(bm, geom=[v for isl in islands[1:] for v in isl], context="VERTS")
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True
    # Blender heat weighting
    bpy.ops.object.select_all(action="DESELECT")
    skin.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    unweighted = [v.index for v in mesh.vertices if not v.groups]
    if len(unweighted) > len(mesh.vertices) * 0.02:
        raise SystemExit(f"heat weighting 실패: {len(unweighted)}/{len(mesh.vertices)}")
    if unweighted:
        kd = KDTree(len(mesh.vertices) - len(unweighted))
        for v in mesh.vertices:
            if v.groups:
                kd.insert(v.co, v.index)
        kd.balance()
        for i in unweighted:
            source = mesh.vertices[kd.find(mesh.vertices[i].co)[1]]
            for g in source.groups:
                skin.vertex_groups[g.group].add([i], g.weight, "REPLACE")
    modifier = next(m for m in skin.modifiers if m.type == "ARMATURE")
    modifier.use_deform_preserve_volume = False
    relax = skin.modifiers.new("relax", "CORRECTIVE_SMOOTH")
    relax.iterations, relax.factor, relax.use_only_smooth = 8, 0.6, False
    build_shorts(body, arm, skin)
    return skin


def build_shorts(body, arm, skin):
    hip = body.pelvis_head.z
    names = {g.index: g.name for g in skin.vertex_groups}
    weights = [{names[g.group]: g.weight for g in v.groups} for v in skin.data.vertices]
    bm = bmesh.new()
    bm.from_mesh(skin.data)
    bm.verts.ensure_lookup_table()
    bm.normal_update()
    keep = [hip - 0.115 < v.co.z < hip + 0.09 and abs(v.co.x) < 0.215 and
            not any(n.startswith(("hand", "forearm")) and w > 0.2 for n, w in weights[v.index].items()) for v in bm.verts]
    index = [i for i, k in enumerate(keep) if k]
    bmesh.ops.delete(bm, geom=[v for v, k in zip(list(bm.verts), keep) if not k], context="VERTS")
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * 0.004
    fabric = tinted_material("shorts_fabric", (0.018, 0.10, 0.13), 0.85, 420, 0.3)
    shorts = mesh_object("Shorts", bm, "Clothing", fabric)
    c.bind(shorts, arm, [weights[i] for i in index])
    wrap = shorts.modifiers.new("fit", "SHRINKWRAP")
    wrap.target, wrap.wrap_method, wrap.wrap_mode, wrap.offset = skin, "NEAREST_SURFACEPOINT", "ABOVE_SURFACE", 0.005


# ---------------------------------------------------------------- 근육
DOWN, OUT, BACK = "down", "out", "back"
# (정규식, 축, [(bone, t)...])  t: 축 방향 0(기시)~1(정지)
MUSCLE_RIG = [
    (r"rectus femoris", DOWN, [("pelvis", .05), ("thigh", .22), ("thigh", .84), ("shin", .98)]),
    (r"vastus", DOWN, [("thigh", .82), ("shin", .98)]),
    (r"sartorius|gracilis", DOWN, [("pelvis", .05), ("thigh", .3), ("thigh", .82), ("shin", .97)]),
    (r"tensor fasciae", DOWN, [("pelvis", .2), ("thigh", .75)]),
    (r"adductor (brevis|longus|magnus|minimus)|pectineus", DOWN, [("pelvis", .1), ("thigh", .6)]),
    (r"semimembranosus|semitendinosus|long head of .*biceps femoris", DOWN, [("pelvis", .08), ("thigh", .32), ("thigh", .7), ("shin", .93)]),
    (r"short head of .*biceps femoris", DOWN, [("thigh", .55), ("shin", .95)]),
    (r"gluteus|piriformis", DOWN, [("pelvis", .35), ("thigh", .92)]),
    (r"gastrocnemius", DOWN, [("thigh", .03), ("shin", .22), ("shin", .88), ("foot", 1.0)]),
    (r"soleus|tibialis anterior|fibularis (longus|brevis)|(extensor|flexor) (digitorum|hallucis) longus", DOWN, [("shin", .85), ("foot", 1.0)]),
    (r"(flexor|extensor) (digitorum|hallucis) brevis|flexor accessorius", DOWN, [("foot", 1.0)]),
    (r"biceps brachii", DOWN, [("clavicle", .03), ("upper_arm", .2), ("upper_arm", .76), ("forearm", .97)]),
    (r"triceps brachii.*long|long head of .*triceps", DOWN, [("clavicle", .04), ("upper_arm", .26), ("upper_arm", .82), ("forearm", .98)]),
    (r"triceps|anconeus", DOWN, [("upper_arm", .78), ("forearm", .98)]),
    (r"(?<!coraco)brachialis$", DOWN, [("upper_arm", .6), ("forearm", .95)]),
    (r"coracobrachialis", DOWN, [("clavicle", .1), ("upper_arm", .7)]),
    (r"brachioradialis|extensor carpi radialis", DOWN, [("upper_arm", .02), ("forearm", .24)]),
    (r"(extensor|flexor|abductor) (carpi|digitorum|pollicis|indicis|digiti minimi)(?!.*(foot|brevis of hand))|palmaris longus|supinator|pronator", DOWN, [("forearm", .78), ("hand", .98)]),
    (r"deltoid", DOWN, [("clavicle", .14), ("upper_arm", .72)]),
    (r"pectoralis major", OUT, [("chest", .42), ("upper_arm", .96)]),
    (r"pectoralis minor|subclavius", OUT, [("chest", .25), ("clavicle", .9)]),
    (r"descending part of .*trapezius|levator scapulae", OUT, [("neck", .2), ("clavicle", .85)]),
    (r"trapezius|rhomboid", OUT, [("chest", .25), ("clavicle", .92)]),
    (r"teres|infraspinatus|supraspinatus|subscapularis", OUT, [("clavicle", .55), ("upper_arm", .97)]),
    (r"serratus anterior", BACK, [("chest", .4), ("clavicle", .97)]),
    (r"external oblique", DOWN, [("chest", .2), ("spine", .55), ("pelvis", .9)]),
    (r"sternocleidomastoid", DOWN, [("head", .05), ("neck", .45), ("chest", .95)]),
    (r"iliocostalis|longissimus|spinalis|splenius|semispinalis|scalenus", DOWN, []),  # 높이 기반
]
GROUPS = [
    ("quadriceps", r"rectus femoris|vastus"), ("pectoralis_major", r"pectoralis major"),
    ("anterior_deltoid", r"clavicular part of .*deltoid"), ("triceps", r"triceps"), ("biceps", r"biceps brachii"),
    ("upper_back", r"trapezius|rhomboid"), ("latissimus_dorsi", r"latissimus"), ("hamstrings", r"semitendinosus|semimembranosus|biceps femoris"),
    ("gluteus", r"gluteus"), ("calves", r"gastrocnemius|soleus"), ("abs", r"rectus_abdominis"),
]
EXTRA_ELEMENTS = r"biceps brachii|triceps brachii|deltoid|pectoralis major|trapezius|biceps femoris|gastrocnemius|rectus femoris|vastus"

NEUTRAL = (0.23, 0.135, 0.125)
LIGHT = (0.88, 0.37, 0.22)
DARK = (0.20, 0.0008, 0.002)
TENDON = (0.74, 0.66, 0.54)


def smooth01(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def chain_weights(chain, t, bone_of):
    """정지 위치 t 에 따라 이웃한 bone 사이를 보간."""
    out = []
    for value in t:
        if value <= chain[0][1]:
            out.append({bone_of(chain[0][0]): 1.0})
            continue
        for (b0, t0), (b1, t1) in zip(chain, chain[1:]):
            if value <= t1:
                k = float(smooth01((value - t0) / (t1 - t0)))
                w = defaultdict(float)
                w[bone_of(b0)] += 1 - k
                w[bone_of(b1)] += k
                out.append(dict(w))
                break
        else:
            out.append({bone_of(chain[-1][0]): 1.0})
    return out


def muscle_material(name, color):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.38
    bsdf.inputs["Specular IOR Level"].default_value = 0.4
    rgb = nt.nodes.new("ShaderNodeRGB")
    rgb.name = "muscle_color"
    rgb.outputs[0].default_value = (*color, 1)
    fiber = nt.nodes.new("ShaderNodeAttribute")
    fiber.attribute_name = "fiber"
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1.0
    noise.inputs["Detail"].default_value = 3
    stripes = nt.nodes.new("ShaderNodeMapRange")
    stripes.inputs["From Min"].default_value, stripes.inputs["From Max"].default_value = 0.36, 0.64
    stripes.inputs["To Min"].default_value, stripes.inputs["To Max"].default_value = 0.62, 1.22
    shade = nt.nodes.new("ShaderNodeVectorMath")
    shade.operation = "SCALE"
    tendon = nt.nodes.new("ShaderNodeAttribute")
    tendon.attribute_name = "tendon"
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["B"].default_value = (*TENDON, 1)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.5
    bump.inputs["Distance"].default_value = 0.0025
    nt.links.new(fiber.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], stripes.inputs["Value"])
    nt.links.new(rgb.outputs[0], shade.inputs[0])
    nt.links.new(stripes.outputs["Result"], shade.inputs["Scale"])
    nt.links.new(shade.outputs[0], mix.inputs["A"])
    nt.links.new(tendon.outputs["Fac"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def fiber_coords(verts, axis, t):
    """축 둘레 각도는 촘촘하게, 축 방향은 길게 늘여 근섬유 줄무늬를 만든다."""
    u = np.cross(axis, (0.31, 0.83, 0.46))
    u /= np.linalg.norm(u)
    w = np.cross(axis, u)
    centers = np.zeros_like(verts)
    bins = np.minimum((t * 12).astype(int), 11)
    for b in range(12):
        if (bins == b).any():
            centers[bins == b] = verts[bins == b].mean(axis=0)
    rel = verts - centers
    angle = np.arctan2(rel @ w, rel @ u)
    return np.c_[np.cos(angle) * 9, np.sin(angle) * 9, t * 2.2]


def set_attributes(mesh, fiber, tendon):
    a = mesh.attributes.new("fiber", "FLOAT_VECTOR", "POINT")
    a.data.foreach_set("vector", fiber.astype(np.float32).ravel())
    b = mesh.attributes.new("tendon", "FLOAT", "POINT")
    b.data.foreach_set("value", tendon.astype(np.float32))


def inward(tree, point, depth):
    hit, normal, _, _ = tree.find_nearest(point)
    return hit - normal * depth


def custom_sheet(body, tree, deep, side, s, kind):
    """원본에 없는 광배근/복직근: 외피 안쪽에 맞춘 얇은 근육판."""
    z = {t[0]: (t[2], t[3]) for t in body.torso}
    l5, t10, c7 = z["spine"][0], z["chest"][0], z["chest"][1]
    j = body.joints[side]
    paths, tvals = [], []
    cols, rows = 26, 11
    for r in range(rows):
        v = r / (rows - 1)  # 0 위(T7 부근) → 1 아래(장골능)
        if kind == "latissimus":
            sh, el = j["shoulder"], j["elbow"]
            t7 = t10.lerp(c7, 0.33)
            a_top = V((0.018 * s, t7.y + 0.07, t7.z))
            a_low = V((0.105 * s, l5.y + 0.06, l5.z - 0.01))
            top = c.catmull([a_top, V((0.095 * s, t10.y + 0.11, sh.z - 0.15)),
                             sh + V((-0.035 * s, 0.045, -0.085)), sh.lerp(el, 0.16) + V((-0.012 * s, -0.012, 0.01))], cols)
            low = c.catmull([a_low, V((0.15 * s, t10.y + 0.055, t10.z - 0.04)),
                             sh + V((-0.025 * s, 0.025, -0.15)), sh.lerp(el, 0.2) + V((-0.012 * s, -0.012, -0.008))], cols)
            # 안쪽 기시: T7 → L5 가시돌기 → 장골능
            m = V((0.02 * s, l5.y + 0.06, l5.z - 0.02))
            origin = a_top.lerp(m, v / 0.75) if v < 0.75 else m.lerp(a_low, (v - 0.75) * 4)
            line = [top[i].lerp(low[i], v) + (origin - a_top.lerp(a_low, v)) * (1 - i / (cols - 1)) ** 2
                    for i in range(cols)]
            depth = 0.011
        else:
            x = (0.012 + 0.062 * v) * s
            control = [V((x, -0.2, l5.z + 0.0 + (t10.z + 0.06 - l5.z) * 1.0)), V((x, -0.2, (l5.z + t10.z) / 2)),
                       V((x, -0.2, l5.z - 0.02)), V((x * 0.45, -0.2, body.pelvis_head.z - 0.03))]
            depth = 0.004 if kind == "rectus_front" else 0.009
            line = c.catmull(control, cols)
        for i in range(cols):
            t = i / (cols - 1)
            if kind != "latissimus":
                line[i] = inward(tree, line[i], depth)
        paths.append(line)
    grid = np.array([[tuple(p) for p in line] for line in paths])
    normals = np.zeros_like(grid)
    for r in range(rows):
        for i in range(cols):
            point = V(grid[r, i].tolist())
            # 몸통 중심축에서 바깥으로 쏜다(가장 가까운 점을 쓰면 옆에 늘어뜨린 팔에 붙는다)
            center = V((0, t10.y - 0.07, point.z))
            normal = (point - center).normalized()
            hit = tree.ray_cast(center, normal, 0.4)[0]
            if hit is None:
                hit, normal = point, V((0, 1, 0))
            normals[r, i] = normal
            if kind == "latissimus":  # 깊은 근육 바로 위, 피부 아래에 얹는다
                under = deep.ray_cast(hit + normal * 0.001, -normal, 0.03)[0]
                depth = min(max((hit - under).dot(normal) - 0.004, 0.003), 0.009) if under else 0.007
                weight = float(1 - smooth01((i / (cols - 1) - 0.6) / 0.25))
                grid[r, i] = grid[r, i] * (1 - weight) + np.array(hit - normal * depth) * weight
    for _ in range(6):  # 격자 안쪽만 평활화
        grid[1:-1, 1:-1] = grid[1:-1, 1:-1] * 0.4 + 0.15 * (grid[:-2, 1:-1] + grid[2:, 1:-1] + grid[1:-1, :-2] + grid[1:-1, 2:])
    verts = np.concatenate([(grid - normals * layer).reshape(-1, 3) for layer in (0.0, 0.004)])
    t_all = np.tile(np.linspace(0, 1, cols), rows * 2)
    faces = []
    for layer in range(2):
        base = layer * rows * cols
        for r in range(rows - 1):
            for i in range(cols - 1):
                a = base + r * cols + i
                quad = (a, a + 1, a + cols + 1, a + cols)
                faces.append(quad if (layer == 0) == (s > 0) else quad[::-1])
    edge = [(0, i) for i in range(cols)] + [(r, cols - 1) for r in range(1, rows)] + \
           [(rows - 1, i) for i in range(cols - 2, -1, -1)] + [(r, 0) for r in range(rows - 2, 0, -1)]
    for (r0, i0), (r1, i1) in zip(edge, edge[1:] + edge[:1]):
        a, b = r0 * cols + i0, r1 * cols + i1
        faces.append((a, b, b + rows * cols, a + rows * cols))
    row = np.tile(np.repeat(np.arange(rows), cols), 2)
    fiber = np.c_[row * 1.9, np.zeros(len(row)), t_all * 2.2]
    tendon = 1 - smooth01((t_all - 0.02) / 0.14) if kind == "latissimus" else np.zeros(len(t_all))
    if kind != "latissimus":
        tendon = (np.abs(((t_all * 4) % 1) - 0.5) > 0.44).astype(float)  # 힘줄 나눔선
    weights = []
    for p, t in zip(verts, t_all):
        w = defaultdict(float)
        k = float(smooth01((t - 0.45) / 0.55)) if kind == "latissimus" else 0.0
        for bone, value in torso_weights(body, p[2]).items():
            w[bone] += value * (1 - k)
        if k:
            w[f"upper_arm.{side}"] += k
        weights.append(dict(w))
    return verts, faces, fiber, tendon, weights, t_all


def mark_skin(body, skin, target_records):
    tree = KDTree(sum(len(r[3]) for r in target_records))
    i = 0
    for r in target_records:
        for v in r[3]:
            tree.insert(v, i)
            i += 1
    tree.balance()
    co = np.array([v.co for v in skin.data.vertices])
    veil = 1 - smooth01((np.array([tree.find(p)[2] for p in co]) - 0.018) / 0.03)
    atlas = body.torso[-1][2].z
    head = smooth01((co[:, 2] - (atlas - 0.06)) / 0.05)
    for name, values in (("veil", veil), ("head", head)):
        skin.data.attributes.new(name, "FLOAT", "POINT").data.foreach_set("value", values.astype(np.float32))


def open_back_of_shorts():
    """둔근이 대상인 장면: 반바지 뒤쪽만 반투명하게(앞쪽 가림은 유지)."""
    shorts = bpy.data.objects["Shorts"]
    co = np.array([v.co for v in shorts.data.vertices])
    window = smooth01((co[:, 1] - 0.01) / 0.05)
    shorts.data.attributes.new("window", "FLOAT", "POINT").data.foreach_set("value", window.astype(np.float32))
    mat = shorts.data.materials[0]
    mat.surface_render_method = "BLENDED"
    mat.use_transparency_overlap = False
    nt = mat.node_tree
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "window"
    alpha = nt.nodes.new("ShaderNodeMapRange")
    alpha.inputs["To Min"].default_value, alpha.inputs["To Max"].default_value = 1.0, 0.3
    nt.links.new(attr.outputs["Fac"], alpha.inputs["Value"])
    nt.links.new(alpha.outputs["Result"], nt.nodes["Principled BSDF"].inputs["Alpha"])


def planted_leg(hip, lean, side, ankle, pole):
    """발목을 고정한 다리: 골반 위치에서 2-bone IK 로 무릎을 구한다."""
    joint = V(hip) + c.rotate_x(-lean) @ (BODY.joints[side]["hip"] - BODY.pelvis_head)
    return two_bone_ik(joint, V(ankle), BODY.thigh, BODY.shin, V(pole))


def torso_point(hip, lean, rest_point):
    return V(hip) + c.rotate_x(-lean) @ (V(rest_point) - BODY.pelvis_head)


def bake_sheet(body, obj, verts, side, rest, poses, start=0.4):
    """근육판(격자 2겹)의 바깥쪽을 몸통 위 점과 위팔 부착점을 잇는 선으로 만든다."""
    cols, rows = 26, 11
    grid = verts.reshape(2, rows, cols, 3)
    hom = np.c_[verts, np.ones(len(verts))]
    tw = [torso_weights(body, z) for z in verts[:, 2]]
    bones = sorted({b for w in tw for b in w})
    w = np.array([[x.get(b, 0.0) for b in bones] for x in tw])
    arm_bone = f"upper_arm.{side}"
    i0 = int(start * (cols - 1))
    u = smooth01((np.arange(cols) - i0) / (cols - 1 - i0)) * 0.35 + np.clip((np.arange(cols) - i0) / (cols - 1 - i0), 0, 1) * 0.65
    mask = (np.arange(cols) > i0)[None, None, :, None]
    obj.shape_key_add(name="Basis")
    for f, pose in enumerate(poses, 1):
        torso = sum(w[:, k:k + 1] * (hom @ np.array(pose[b] @ rest[b].inverted()).T)[:, :3] for k, b in enumerate(bones))
        torso = torso.reshape(grid.shape)
        arm = (hom @ np.array(pose[arm_bone] @ rest[arm_bone].inverted()).T)[:, :3].reshape(grid.shape)
        a, b = torso[:, :, i0:i0 + 1, :], arm[:, :, -1:, :]
        line = a + (b - a) * u[None, None, :, None]
        # 안쪽 형태의 굴곡을 끝으로 갈수록 줄여 섞는다
        a0, b0 = torso[:, :, i0:i0 + 1, :], torso[:, :, -1:, :]
        bend = (torso - (a0 + (b0 - a0) * u[None, None, :, None])) * ((1 - u) ** 2)[None, None, :, None]
        final = np.where(mask, line + bend, torso)
        key = obj.shape_key_add(name=f"f{f:03d}", from_mix=False)
        key.data.foreach_set("co", final.astype(np.float32).ravel())
        for frame, value in ((f - 1, 0.0), (f, 1.0), (f + 1, 0.0)):
            key.value = value
            key.keyframe_insert("value", frame=frame)


def landmarks(body, group, s):
    """왼쪽 관절 기준 부착점. s=-1 이면 좌우 반전."""
    j = body.joints["L"]
    hip, knee, ankle = j["hip"], j["knee"], j["ankle"]
    sh, el, wr = j["shoulder"], j["elbow"], j["wrist"]
    t = {n: (h, tl) for n, _, h, tl in body.torso}
    l5, t10, c7 = t["spine"][0], t["chest"][0], t["chest"][1]
    add = lambda p, x, y, z: p + V((x, y, z))
    table = {
        "quadriceps": [("pelvis", add(hip, 0, -0.05, 0.04)), ("thigh", add(hip.lerp(knee, 0.5), 0, -0.065, 0)),
                       ("thigh", add(knee, 0, -0.052, 0.02)), ("shin", add(knee.lerp(ankle, 0.17), 0, -0.042, 0))],
        "pectoralis_major": [("chest", V((0.02, sh.y - 0.09, sh.z - 0.1))), ("chest", V((sh.x * 0.65, sh.y - 0.085, sh.z - 0.1))),
                             ("upper_arm", add(sh.lerp(el, 0.22), 0, -0.02, 0))],
        "anterior_deltoid": [("clavicle", add(sh, -0.035, -0.035, 0.03)), ("upper_arm", add(sh, 0.01, -0.05, -0.03)),
                             ("upper_arm", add(sh.lerp(el, 0.45), 0, -0.022, 0))],
        "triceps": [("clavicle", add(sh, -0.025, 0.028, -0.035)), ("upper_arm", add(sh.lerp(el, 0.5), 0, 0.045, 0)),
                    ("upper_arm", add(el, 0, 0.032, 0.03)), ("forearm", add(el, 0, 0.026, -0.022))],
        "biceps": [("clavicle", add(sh, -0.012, -0.028, 0.012)), ("upper_arm", add(sh.lerp(el, 0.55), 0, -0.048, 0)),
                   ("forearm", add(el.lerp(wr, 0.16), 0, -0.016, 0))],
        "latissimus_dorsi": [("spine", V((0.02, l5.y + 0.07, t10.z - 0.05))), ("chest", V((sh.x * 0.7, t10.y + 0.09, sh.z - 0.17))),
                             ("upper_arm", sh.lerp(el, 0.17))],
        "upper_back": [("chest", V((0.02, c7.y + 0.05, sh.z - 0.08))), ("clavicle", add(sh, -0.045, 0.045, 0.01))],
    }
    table["gluteus"] = [("pelvis", add(hip, -0.04, 0.09, 0.08)), ("pelvis", add(hip, 0.0, 0.11, -0.01)),
                        ("thigh", add(hip, 0.02, 0.05, -0.13))]
    table["hamstrings"] = [("pelvis", add(hip, -0.02, 0.07, -0.05)), ("thigh", add(hip.lerp(knee, 0.5), 0, 0.06, 0)),
                           ("thigh", add(knee, 0, 0.05, 0.05)), ("shin", add(knee.lerp(ankle, 0.14), 0, 0.035, 0))]
    table["calves"] = [("thigh", add(knee, 0, 0.045, 0.04)), ("shin", add(knee.lerp(ankle, 0.3), 0, 0.06, 0)),
                       ("foot", add(ankle, 0, 0.05, -0.02))]
    table["abs"] = [("chest", V((0.05, -0.11, t10.z + 0.05))), ("spine", V((0.045, -0.115, (l5.z + t10.z) / 2))),
                    ("pelvis", V((0.02, -0.1, body.pelvis_head.z - 0.02)))]
    return [(bone, c.mirrored(p, s)) for bone, p in table[group]]


def build_muscles(body, arm, skin, rest, poses, targets):
    records = []  # (obj, group, verts, t, weights)
    elements = set(body.by_name["muscle organ"])
    for name, ids in body.by_name.items():
        if re.search(EXTRA_ELEMENTS, name) and not re.search(r"artery|vein|nerve|branch", name):
            elements |= ids
    specific = {e: specific_name(e, body.by_name, body.names) for e in elements}
    seen = set()
    for element in sorted(elements):
        name = specific[element]
        rule = next((r for r in MUSCLE_RIG if re.search(r[0], name)), None)
        if not rule:
            continue
        verts, faces = load_obj(element)
        side, s = ("L", 1) if verts[:, 0].mean() > 0 else ("R", -1)
        if (name, side) in seen:
            continue
        seen.add((name, side))
        _, axis_kind, chain = rule
        axis = np.array({DOWN: (0, 0, -1.0), OUT: (float(s), 0, 0), BACK: (0, 1.0, 0)}[axis_kind])
        proj = verts @ axis
        t = (proj - proj.min()) / max(proj.max() - proj.min(), 1e-6)
        if chain:
            bone_of = lambda b, side=side: b if b in ("pelvis", "spine", "chest", "neck", "head") else f"{b}.{side}"
            weights = chain_weights(chain, t, bone_of)
        else:
            weights = [torso_weights(body, z) for z in verts[:, 2]]
        if re.search(r"brachioradialis|extensor|flexor|palmaris|supinator|pronator", name):
            elbow = body.joints[side]["elbow"].z
            for i, z in enumerate(verts[:, 2]):
                k = float(smooth01((z - (elbow - 0.045)) / 0.06))
                share = weights[i].get(f"forearm.{side}", 0.0)
                if k and share:
                    weights[i] = {**weights[i], f"forearm.{side}": share * (1 - k),
                                  f"upper_arm.{side}": weights[i].get(f"upper_arm.{side}", 0.0) + share * k}
        fiber = fiber_coords(verts, axis, t)
        ends = np.minimum(t, 1 - t)
        tendon = (1 - smooth01((ends - 0.015) / 0.085)) * 0.9
        short = re.sub(r"\b(left|right) ", "", name).replace(" ", "_")[:50]
        group = next((g for g, pat in GROUPS if re.search(pat, name)), None)
        records.append((f"muscle_{short}.{side}", group, side, verts, faces, t, fiber, tendon, weights))

    tree = BVHTree.FromPolygons([v.co.copy() for v in skin.data.vertices], [tuple(p.vertices) for p in skin.data.polygons])
    under = [r for r in records if not re.search(r"trapezius|deltoid|serratus_posterior", r[0])]
    offsets = np.cumsum([0] + [len(r[3]) for r in under])
    deep = BVHTree.FromPolygons([V(v.tolist()) for r in under for v in r[3]],
                                [[i + int(o) for i in f] for r, o in zip(under, offsets) for f in r[4]])
    for side, s in SIDES:
        for kind, group in (("latissimus", "latissimus_dorsi"), ("rectus_abdominis", "abs" if "abs" in targets else None)):
            sheet = "rectus_front" if kind == "rectus_abdominis" and "abs" in targets else kind  # 대상일 때만 바깥쪽에
            verts, faces, fiber, tendon, weights, t = custom_sheet(body, tree, deep, side, s, sheet)
            full = "latissimus_dorsi" if kind == "latissimus" else kind
            records.append((f"muscle_{full}.{side}", group, side, verts, faces, t, fiber, tendon, weights))

    mark_skin(body, skin, [r for r in records if r[1] in targets])
    if "gluteus" in targets:
        open_back_of_shorts()

    # 색 계산용 길이: 부착점 landmark 경로(원본 근육 메시는 힘줄 부착부가 없어 메시로 재지 않는다)
    lengths = {}
    for group in targets:
        for side, s in SIDES:
            local = []
            for bone, point in landmarks(body, group, s):
                bone = bone if bone in ("pelvis", "spine", "chest") else f"{bone}.{side}"
                local.append((bone, rest[bone].inverted() @ point))
            lengths[(group, side)] = np.array([c.poly_length(c.catmull([pose[b] @ p for b, p in local], 24)) for pose in poses])

    report, shortening = {}, {}
    for key, values in lengths.items():
        lmin, lmax = values.min(), values.max()
        moving = (lmax - lmin) / lmax >= 0.03
        shortening[key] = np.clip((lmax - values) / (lmax - lmin), 0, 1) if moving else np.full(len(values), 0.5)
        report[f"{key[0]}.{key[1]}"] = {
            "target": True, "lengthMinM": round(float(lmin), 4), "lengthMaxM": round(float(lmax), 4),
            "relativeChange": round(float((lmax - lmin) / lmax), 4), "colorAnimated": bool(moving),
            "shortening": {str(f): round(float(shortening[key][f - 1]), 3) for f in (1, 31, 61, 91, 120)},
        }

    materials = {}
    for name, group, side, verts, faces, t, fiber, tendon, weights in records:
        key = (group, side)
        animated = key in shortening and report[f"{group}.{side}"]["colorAnimated"]
        mat_key = key if animated else "neutral"
        if mat_key not in materials:
            color = c.mix(LIGHT, DARK, float(shortening[key][0])) if animated else NEUTRAL
            mat = muscle_material(f"muscle_{group}_{side}" if animated else "muscle_neutral", color)
            if animated:
                socket = mat.node_tree.nodes["muscle_color"].outputs[0]
                for f, value in enumerate(shortening[key], 1):
                    socket.default_value = (*c.mix(LIGHT, DARK, float(value)), 1)
                    socket.keyframe_insert("default_value", frame=f)
            materials[mat_key] = mat
        obj = new_object(name, verts, faces, "Muscles", materials[mat_key])
        set_attributes(obj.data, fiber, tendon)
        if group:
            obj["muscle_group"] = f"{group}.{side}"
        if "latissimus" in name:
            bake_sheet(body, obj, verts, side, rest, poses)
        else:
            c.bind(obj, arm, weights)
            next(m for m in obj.modifiers if m.type == "ARMATURE").use_deform_preserve_volume = not re.search(
                r"pectoralis|serratus|coracobrachialis", name)
        if animated and "latissimus" not in name:  # 짧아지면 가운데가 굵어진다
            normals = np.array([v.normal for v in obj.data.vertices])
            swell = normals * (np.sin(np.pi * t) * 0.006)[:, None]
            obj.shape_key_add(name="Basis")
            keyblock = obj.shape_key_add(name="contract")
            keyblock.slider_min, keyblock.slider_max = -1, 1
            keyblock.data.foreach_set("co", (verts + swell).astype(np.float32).ravel())
            for f, value in enumerate(shortening[key], 1):
                keyblock.value = float(value) - 0.35
                keyblock.keyframe_insert("value", frame=f)
    return report


# ---------------------------------------------------------------- 포즈
def spine_matrices(body, hip, lean, bend=0.0, twist=0.0, nod=0.0):
    """몸통 뼈별 변환. bend: 척추 굽힘(+ 앞으로), twist: 척추 비틀기(+ 왼어깨가 뒤로), nod: 목 굽힘."""
    root = Matrix.Translation(V(hip)) @ c.rotate_x(-lean) @ Matrix.Translation(-body.pelvis_head)
    heads = {name: head for name, _, head, _ in body.torso}

    def around(point, b, t):
        return Matrix.Translation(point) @ Matrix.Rotation(t, 4, "Z") @ c.rotate_x(b) @ Matrix.Translation(-point)

    spine = root @ around(heads["spine"], bend * 0.45, twist * 0.35)
    chest = spine @ around(heads["chest"], bend * 0.55, twist * 0.65)
    neck = chest @ around(heads["neck"], nod, 0.0)
    return {"pelvis": root, "spine": spine, "chest": chest, "neck": neck, "head": neck}


def solve_pose(body, rest, spec):
    """common.solve_pose 와 같은 spec. 다리는 방향만 사용하고 실제 뼈 길이를 지킨다."""
    parts = spine_matrices(body, spec["hip"], spec["lean"], spec.get("bend", 0.0), spec.get("twist", 0.0), spec.get("nod", 0.0))
    torso, chest = parts["pelvis"], parts["chest"]
    pose = {name: parts[name] @ rest[name] for name, *_ in body.torso}
    info = {}
    for side, s in SIDES:
        j = body.joints[side]
        a = (j["elbow"] - j["shoulder"]).length
        b = (j["wrist"] - j["elbow"]).length
        shoulder = chest @ j["shoulder"] + c.mirrored(spec.get("scap", V((0, 0, 0))), s)
        if spec.get("twist"):  # 쇄골은 X 축과 거의 나란해 기본 roll 기준이 불안정하다 → 가슴 회전을 따르게 한다
            xref = chest.to_3x3() @ rest[f"clavicle.{side}"].to_3x3().col[0]
            pose[f"clavicle.{side}"] = aim(chest @ j["clav"], shoulder, xref)
        else:
            pose[f"clavicle.{side}"] = aim(chest @ j["clav"], shoulder)
        grip, pole = spec["hand"](side, s)
        palm_goal = V(spec["palm"](side, s))
        reach, hand_dir = j["hand_len"], (grip - shoulder).normalized()
        for _ in range(12):
            palm = (palm_goal - hand_dir * palm_goal.dot(hand_dir)).normalized()
            elbow, wrist = two_bone_ik(shoulder, grip - hand_dir * reach - palm * CURL_R, a, b, pole)
            forearm = (wrist - elbow).normalized()
            hand_dir = (hand_dir + forearm).normalized()
        upper = (elbow - shoulder).normalized()
        hinge = -upper.cross(forearm)
        hinge = hinge.normalized() if hinge.length > 0.02 else V((1, 0, 0))
        # rest 에서 손바닥(-Y)은 aim(..., X) 의 고정된 local 방향이다. 그 방향이 palm 이 되도록 roll 결정.
        local = rest[f"hand.{side}"].to_3x3().inverted() @ j["palm"]
        base = aim(V((0, 0, 0)), hand_dir, hinge).to_3x3()
        current = base @ local
        current = (current - hand_dir * current.dot(hand_dir)).normalized()
        twist = math.atan2(hand_dir.dot(current.cross(palm)), current.dot(palm))
        hand_x = Matrix.Rotation(twist, 3, hand_dir) @ (base @ V((1, 0, 0)))
        half_x = Matrix.Rotation(twist * 0.55, 3, forearm) @ hinge
        pose[f"upper_arm.{side}"] = aim(shoulder, elbow, hinge)
        pose[f"forearm.{side}"] = aim(elbow, wrist, half_x)
        pose[f"hand.{side}"] = aim(wrist, wrist + hand_dir * reach, hand_x)

        knee_goal, ankle_goal, foot_dir = spec["leg"](side, s)
        hip_joint = torso @ j["hip"]
        knee = hip_joint + (V(knee_goal) - hip_joint).normalized() * body.thigh
        ankle = knee + (V(ankle_goal) - V(knee_goal)).normalized() * body.shin
        axis = (knee - hip_joint).cross(ankle - knee)
        axis = axis.normalized() if axis.length > 1e-3 else V((1, 0, 0))
        pose[f"thigh.{side}"] = aim(hip_joint, knee, axis)
        pose[f"shin.{side}"] = aim(knee, ankle, axis)
        pose[f"foot.{side}"] = aim(ankle, ankle + V(foot_dir).normalized() * (j["toe"] - j["ankle"]).length)
        got = wrist + hand_dir * reach + palm * CURL_R
        info[side] = {
            "gripErrorM": (got - grip).length,
            "elbowFlexDeg": math.degrees(upper.angle(forearm)),
            "kneeFlexDeg": math.degrees((knee - hip_joint).angle(ankle - knee)),
            "forearmTwistDeg": abs(math.degrees(twist)),
        }
    return pose, info


def animate(body, arm, poses):
    bones = body.bone_table()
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


def setup_stage(camera_pos, target, lens):
    c.setup_stage(camera_pos, target, lens)
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.eevee.taa_render_samples = 48
    scene.eevee.use_raytracing = True
    scene.eevee.use_shadows = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.12


def make_avatar(body):
    c.reset_scene()
    arm = build_armature(body)
    rest = {n: arm.data.bones[n].matrix_local.copy() for n, *_ in body.bone_table()}
    skin = build_skin(body, arm)
    build_skeleton(body, arm)
    return arm, rest, skin


def build_exercise(exercise_id, targets, pose_spec, equipment, camera, clear_of, out, timing=phase):
    body = BODY
    arm, rest, skin = make_avatar(body)
    widened = None
    if timing is phase:  # 왕복 동작: 올리기·유지·내리기 박자에 가동 범위를 넓힌다
        low, high = widen.limits(sys.modules[__name__], body, rest, pose_spec, exercise_id)
        widened = [low, high]
        timing = lambda i: -low + style_timing.progress(i) * (1 + low + high)
    params = [timing(i) for i in range(FRAMES)]
    solved = [solve_pose(body, rest, pose_spec(p)) for p in params]
    poses = [s[0] for s in solved]
    animate(body, arm, poses)
    for side, _ in SIDES:
        for label in ("hand", "foot"):
            empty = bpy.data.objects.new(f"IK_{label}.{side}", None)
            empty.empty_display_size = 0.04
            collection("Guides").objects.link(empty)
            for f, pose in enumerate(poses, 1):
                empty.location = pose[f"{label}.{side}"].translation
                empty.keyframe_insert("location", frame=f)
    muscles = build_muscles(body, arm, skin, rest, poses, targets)
    equipment(params, poses)
    setup_stage(*camera)
    infos = [s[1] for s in solved]
    stat = lambda key: [round(min(i[s][key] for i in infos for s in "LR"), 3), round(max(i[s][key] for i in infos for s in "LR"), 3)]
    seam = max((poses[0][b].translation - poses[-1][b].translation).length for b in poses[0])
    qa = {
        "exercise": exercise_id, "model": "BodyParts3D 4.0 (CC BY 4.0) + project rig",
        "blenderVersion": bpy.app.version_string, "frames": FRAMES, "fps": FPS,
        "handToGripErrorM": stat("gripErrorM"), "elbowFlexDeg": stat("elbowFlexDeg"), "kneeFlexDeg": stat("kneeFlexDeg"),
        "handTwistDeg": stat("forearmTwistDeg"), "loopSeamMaxJointStepM": round(seam, 4),
        "unintendedIntersections": c.collisions(skin, clear_of), "rangeExtension": widened, "muscles": muscles,
    }
    path = ROOT / "blender" / "qa" / f"{exercise_id}.json"
    path.write_text(json.dumps(qa, ensure_ascii=False, indent=2), encoding="utf-8")
    scene = bpy.context.scene
    scene["exercise_id"] = exercise_id
    scene["muscle_note"] = "relative path length illustration; not activation/EMG/force"
    scene["attribution"] = "BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International"
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
    print("SAVED", out)
    print("QA", json.dumps({k: v for k, v in qa.items() if k != "muscles"}, ensure_ascii=False))
    print("MUSCLES", {k: v["relativeChange"] for k, v in muscles.items()})


BODY = Body()
