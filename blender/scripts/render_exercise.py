"""열려 있는 장면을 PNG 로 렌더.

blender -b blender/scenes/<id>.blend --python blender/scripts/render_exercise.py -- --exercise <id> --quality preview|final
preview: blender/renders/<id>/preview/ 에 대표 3프레임(640x360)
final:   blender/renders/<id>/frames/ 에 1~120 프레임(1280x720). 이미 있는 프레임은 건너뜀(--force 로 다시).
"""
import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
parser = argparse.ArgumentParser()
parser.add_argument("--exercise", required=True)
parser.add_argument("--quality", choices=["preview", "final"], default="preview")
parser.add_argument("--frames", default="1,31,61")
parser.add_argument("--force", action="store_true")
parser.add_argument("--view", type=int, default=0, choices=range(8), help="45도 단위 회전 각도. 0 은 기본 시점")
args = parser.parse_args(argv)

scene = bpy.context.scene
if scene.get("exercise_id") != args.exercise:
    raise SystemExit(f"장면의 운동 id({scene.get('exercise_id')})가 인수({args.exercise})와 다릅니다")

preview = args.quality == "preview"
suffix = f"_v{args.view}" if args.view else ""
out = ROOT / "blender" / "renders" / args.exercise / (("preview" if preview else "frames") + suffix)
out.mkdir(parents=True, exist_ok=True)
scene.render.resolution_percentage = 50 if preview else 100
scene.render.image_settings.file_format = "PNG"
lite = bool(scene.get("lite"))  # 2026-12 추가 동작: 기본 720p, 회전 540p
if lite:
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.eevee.taa_render_samples = 24
if args.view:
    # 카메라와 조명을 시선 중심(x=0)의 수직축 둘레로 함께 돌린다. 회전 시점은 720p.
    camera = scene.camera
    forward = camera.matrix_world.to_3x3() @ Vector((0, 0, -1))
    center = camera.matrix_world.translation + forward * (-camera.matrix_world.translation.x / forward.x)
    pivot = Vector((0, center.y, 0))
    turn = Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(45 * args.view), 4, "Z") @ Matrix.Translation(-pivot)
    for obj in [camera, *(o for o in bpy.data.collections["Lighting"].objects if o.type == "LIGHT")]:
        obj.matrix_world = turn @ obj.matrix_world
    scene.render.resolution_x, scene.render.resolution_y = (960, 540) if lite else (1280, 720)
    scene.eevee.taa_render_samples = 24 if lite else 32
frames = [int(f) for f in args.frames.split(",")] if preview else range(scene.frame_start, scene.frame_end + 1)
for frame in frames:
    path = out / f"{frame:04d}.png"
    if path.exists() and not (preview or args.force):
        continue
    scene.frame_set(frame)
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
print("RENDERED", out)
