"""저장된 .blend 의 구조를 검사한다. 실패 시 종료 코드 1.

blender -b blender/scenes/<id>.blend --python-exit-code 1 --python blender/scripts/validate_scene.py
"""
import bpy

errors = []
for name in ("Skeleton", "Muscles", "Skin", "Clothing", "Rig", "Equipment", "Camera", "Lighting", "Guides"):
    if name not in bpy.data.collections:
        errors.append(f"collection 없음: {name}")
rig = bpy.data.objects.get("HumanRig")
for bone in ("pelvis", "spine", "upper_arm.L", "upper_arm.R", "forearm.L", "thigh.L", "shin.R"):
    if not rig or bone not in rig.data.bones:
        errors.append(f"bone 없음: {bone}")
groups = {o.get("muscle_group") for o in bpy.data.objects}
for muscle in ("quadriceps", "hamstrings", "gluteus", "pectoralis_major", "triceps", "anterior_deltoid", "latissimus_dorsi", "biceps", "upper_back"):
    for side in "LR":
        if f"muscle_{muscle}.{side}" not in bpy.data.objects and f"{muscle}.{side}" not in groups:
            errors.append(f"근육 없음: {muscle}.{side}")
skin = bpy.data.objects.get("Skin")
if not skin or not any(m.type == "ARMATURE" for m in skin.modifiers):
    errors.append("Skin armature modifier 없음")
else:
    loose = sum(1 for v in skin.data.vertices if not v.groups)
    if loose:
        errors.append(f"weight 없는 skin 정점 {loose}개")
exercise = bpy.context.scene.get("exercise_id")
if exercise and not bpy.context.scene.camera:
    errors.append("카메라 없음")
if bpy.data.texts:
    errors.append(".blend 에 스크립트(text)가 포함됨")
drivers = [o.name for o in bpy.data.objects if o.animation_data and o.animation_data.drivers]
if drivers:
    errors.append(f"driver 존재: {drivers}")

counts = {c.name: len(c.objects) for c in bpy.data.collections}
print("VALIDATE", exercise or "avatar_base", counts)
if errors:
    raise SystemExit("VALIDATE FAILED: " + "; ".join(errors))
print("VALIDATE OK")
