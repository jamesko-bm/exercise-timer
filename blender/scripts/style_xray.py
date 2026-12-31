"""X-ray 스타일 렌더(한 시점). 저장된 장면은 바꾸지 않는다.

blender -b blender/scenes/<id>.blend --python blender/scripts/style_xray.py -- <id> [--frames 1,61] [--zoom]
결과: blender/renders/<id>/frames/NNNN.png
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import style_load  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument("exercise")
parser.add_argument("--frames")
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])

manifest = json.loads((ROOT / "public/assets/exercises/manifest.json").read_text(encoding="utf-8"))
info = next(e for e in manifest["exercises"] if e["id"] == args.exercise)
scene = bpy.context.scene


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    return m, m.node_tree.nodes, m.node_tree.links


def solid(name, color, rough, metal=0.0, emit=0.0):
    m, nodes, links = material(name)
    out, p = nodes.new("ShaderNodeOutputMaterial"), nodes.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Emission Color"].default_value = (*color, 1)
    p.inputs["Emission Strength"].default_value = emit
    links.new(p.outputs[0], out.inputs[0])
    return m


def glass(name, color, face, edge, emit, method="BLENDED"):
    """정면은 거의 비치고 윤곽은 진한 유리."""
    m, nodes, links = material(name)
    out, facing = nodes.new("ShaderNodeOutputMaterial"), nodes.new("ShaderNodeLayerWeight")
    facing.inputs["Blend"].default_value = 0.35
    alpha = nodes.new("ShaderNodeMapRange")
    alpha.inputs["To Min"].default_value, alpha.inputs["To Max"].default_value = face, edge
    links.new(facing.outputs["Facing"], alpha.inputs["Value"])
    clear, p = nodes.new("ShaderNodeBsdfTransparent"), nodes.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = 0.22
    p.inputs["Emission Color"].default_value = (*color, 1)
    p.inputs["Emission Strength"].default_value = emit
    mix = nodes.new("ShaderNodeMixShader")
    links.new(alpha.outputs[0], mix.inputs[0])
    links.new(clear.outputs[0], mix.inputs[1])
    links.new(p.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], out.inputs[0])
    m.surface_render_method = method  # 강조 근육은 DITHERED 라야 유리층에 가려 사라지지 않는다
    m.use_transparency_overlap = False
    return m


BONE = solid("x_bone", (0.82, 0.81, 0.76), 0.40, emit=0.045)
SHELL = glass("x_shell", (0.52, 0.58, 0.66), 0.045, 0.55, 0.14)
FLOOR = solid("x_floor", (0.035, 0.038, 0.048), 0.7, emit=0.25)
HEAD = solid("x_head", (0.012, 0.012, 0.015), 0.20)
METAL = solid("x_metal", (0.035, 0.035, 0.040), 0.34, 0.65)
PAD = solid("x_pad", (0.022, 0.022, 0.026), 0.60)
CHROME = solid("x_chrome", (0.30, 0.31, 0.33), 0.25, 0.9)


def effort_material(name, levels, strength):
    """힘이 많이 들어갈 때 진한 빨강, 빠질 때 엷은 주황. levels: 프레임별 0~1, strength: 보조 근육은 약하게."""
    pale, deep = Vector((1.0, 0.43, 0.13)), Vector((0.42, 0.0, 0.0))
    m = glass(name, tuple(pale), 0.45, 0.9, 0.3, "DITHERED")
    nodes = m.node_tree.nodes
    rgb = nodes.new("ShaderNodeRGB")
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    alpha = next(n for n in nodes if n.type == "MAP_RANGE")
    for socket in ("Base Color", "Emission Color"):
        m.node_tree.links.new(rgb.outputs[0], bsdf.inputs[socket])
    for frame, level in enumerate(levels, scene.frame_start):
        e = level * strength
        rgb.outputs[0].default_value = (*pale.lerp(deep, e), 1)
        rgb.outputs[0].keyframe_insert("default_value", frame=frame)
        for socket, low, high in (("To Min", 0.42, 0.86), ("To Max", 0.82, 1.0)):
            alpha.inputs[socket].default_value = low + (high - low) * e
            alpha.inputs[socket].keyframe_insert("default_value", frame=frame)
    return m


def assign(obj, mat):
    if not obj.data.materials:
        obj.data.materials.append(mat)
    for i in range(len(obj.data.materials)):
        obj.data.materials[i] = mat


def cylinder_mesh(obj, radius):
    """10각 막대를 매끈한 64각으로 바꾼다. 애니메이션(위치·크기)은 그대로."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=64, radius1=radius, radius2=radius, depth=1.0)
    for face in bm.faces:
        face.smooth = len(face.verts) == 4
    mesh = bpy.data.meshes.new(obj.name + "_x")
    bm.to_mesh(mesh)
    bm.free()
    for mat in obj.data.materials:
        mesh.materials.append(mat)
    obj.data = mesh


rig = next(o for o in scene.objects if o.type == "ARMATURE")
levels = style_load.loads(scene, rig, args.exercise)
PRIMARY = {side: effort_material(f"x_primary_{side}", levels[side], 1.0) for side in "LR"}
SECONDARY = {side: effort_material(f"x_secondary_{side}", levels[side], 0.6) for side in "LR"}
primary, secondary = set(info["primaryMuscles"]), set(info.get("secondaryMuscles", []))
for obj in list(scene.collection.all_objects):
    if obj.type != "MESH":
        continue
    groups = [c.name for c in obj.users_collection]
    if "Skeleton" in groups:
        assign(obj, BONE)
    elif "Muscles" in groups:
        group, _, side = str(obj.get("muscle_group", "")).partition(".")
        side = side or "L"
        assign(obj, PRIMARY[side] if group in primary else SECONDARY[side] if group in secondary else SHELL)
        bulk = obj.modifiers.new("x_bulk", "DISPLACE")  # 근육 부피감
        bulk.direction, bulk.mid_level, bulk.strength = "NORMAL", 0.0, 0.0035
    elif "Equipment" in groups:
        if obj.name == "mat":
            assign(obj, FLOOR)  # 바닥 동작은 매트를 그대로 쓴다
            continue
        if len(obj.data.vertices) == 20 and obj.animation_data:
            radius = max(Vector((v.co.x, v.co.y)).length for v in obj.data.vertices)
            cylinder_mesh(obj, radius)
            assign(obj, CHROME if radius < 0.03 else METAL)
        else:
            assign(obj, PAD if "pad" in obj.name or obj.name in ("seat", "bench") else METAL)
        edge = obj.modifiers.new("x_edge", "BEVEL")
        edge.width, edge.segments, edge.limit_method = 0.006, 3, "ANGLE"
    elif "Clothing" in groups or obj.name == "floor":
        obj.hide_render = True

# 검은 머리: 피부 메시에서 머리 부분만 남긴다
skin = scene.objects["Skin"]
assign(skin, HEAD)
head_group = skin.vertex_groups["head"].index
keep = skin.vertex_groups.new(name="x_keep")
keep.add([v.index for v in skin.data.vertices if any(g.group == head_group and g.weight > 0.55 for g in v.groups)],
         1.0, "REPLACE")
skin.modifiers.new("x_mask", "MASK").vertex_group = "x_keep"

has_mat = "mat" in scene.objects
feet = []
for frame in range(scene.frame_start, scene.frame_end + 1, 12):
    scene.frame_set(frame)
    feet += [rig.matrix_world @ rig.pose.bones[f"foot.{side}"].head for side in "LR"]
    feet += [rig.matrix_world @ rig.pose.bones["pelvis"].head] * 2  # 벤치·의자 동작은 몸통 쪽으로
center = sum(feet, Vector()) / len(feet)
disc_radius = max(0.62, max(Vector((p.x - center.x, p.y - center.y)).length for p in feet) + 0.25)
disc_center = Vector((center.x, center.y, 0)) if Vector((center.x, center.y)).length > 0.25 else Vector()
if not has_mat:
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=disc_radius, depth=0.008,
                                        location=(disc_center.x, disc_center.y, -0.004))
    bpy.context.object.data.materials.append(FLOOR)

world = scene.world or bpy.data.worlds.new("world")
scene.world = world
world.use_nodes = True
background = world.node_tree.nodes.get("Background")
background.inputs[0].default_value = (0.0045, 0.0048, 0.0052, 1)
background.inputs[1].default_value = 1.0
# 화면에 보이는 배경만 청회색 #34404F(선형값). 조명은 위의 어두운 값을 그대로 써서 인체·기구 색은 바뀌지 않는다
tree = world.node_tree
backdrop = tree.nodes.new("ShaderNodeBackground")
backdrop.inputs[0].default_value = (0.0343, 0.0513, 0.0782, 1)
ray, mix = tree.nodes.new("ShaderNodeLightPath"), tree.nodes.new("ShaderNodeMixShader")
tree.links.new(ray.outputs["Is Camera Ray"], mix.inputs[0])
tree.links.new(background.outputs[0], mix.inputs[1])
tree.links.new(backdrop.outputs[0], mix.inputs[2])
output = next(n for n in tree.nodes if n.type == "OUTPUT_WORLD")
tree.links.new(mix.outputs[0], output.inputs["Surface"])
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.view_settings.exposure = 0
scene.eevee.taa_render_samples = 64
# 처음 7종은 1080p, 나머지(lite 장면)는 720p: 기존 영상의 해상도를 유지한다
scene.render.resolution_x, scene.render.resolution_y = (1280, 720) if scene.get("lite") else (1920, 1080)
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"


def fit_camera(samples=12, fill=0.87):
    """동작 전체(몸·기구·바닥 원판)가 화면을 채우도록 렌즈와 시프트를 맞춘다."""
    camera = scene.camera
    camera.data.shift_x = camera.data.shift_y = 0.0
    rig = next(o for o in scene.objects if o.type == "ARMATURE")
    xs, ys = [], []
    for i in range(samples):
        scene.frame_set(scene.frame_start + i * (scene.frame_end - scene.frame_start) // (samples - 1))
        points = [rig.matrix_world @ p for b in rig.pose.bones for p in (b.head, b.tail)]
        points += [rig.matrix_world @ rig.pose.bones["head"].tail + Vector((0, 0, 0.06))]
        for o in getattr(bpy.data.collections.get("Equipment"), "objects", []):
            if o.type == "MESH" and not o.hide_render and o.animation_data:  # 큰 기둥은 잘려도 된다
                points += [o.matrix_world @ Vector(c) for c in o.bound_box]
        if not has_mat:
            points += [disc_center + Vector((0.42 * math.cos(a), 0.42 * math.sin(a), 0)) for a in (0, 1.57, 3.14, 4.71)]
        for p in points:
            v = world_to_camera_view(scene, camera, p)
            xs.append(v.x - 0.5)
            ys.append(v.y - 0.5)
    zoom = fill / max(max(xs) - min(xs), max(ys) - min(ys))
    aspect = scene.render.resolution_x / scene.render.resolution_y
    camera.data.lens *= zoom
    camera.data.shift_x = zoom * (max(xs) + min(xs)) / 2
    camera.data.shift_y = zoom * (max(ys) + min(ys)) / 2 / aspect


fit_camera()
out = ROOT / "blender/renders" / args.exercise / "frames"
out.mkdir(parents=True, exist_ok=True)
frames = [int(f) for f in args.frames.split(",")] if args.frames else range(scene.frame_start, scene.frame_end + 1)
for frame in frames:
    scene.frame_set(frame)
    scene.render.filepath = str(out / f"{frame:04d}.png")
    bpy.ops.render.render(write_still=True)
print("RENDERED", out)
