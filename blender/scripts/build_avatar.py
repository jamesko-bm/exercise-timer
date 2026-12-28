"""공통 아바타만 담은 blender/scenes/avatar_base.blend (neutral pose).

운동 장면은 이 파일을 링크하지 않고 common.py 의 같은 함수로 다시 생성한다.
따라서 아바타 수정의 전파 = common.py 수정 후 전체 장면 재생성.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy  # noqa: E402

import common as c  # noqa: E402

out = c.parse_args("blender/scenes/avatar_base.blend")
c.reset_scene()
arm = c.build_armature()
rest = {n: arm.data.bones[n].matrix_local.copy() for n, *_ in c.bone_table()}
c.build_skin_and_clothing(arm)
c.build_skeleton(arm)
c.build_muscles(rest, [rest] * c.FRAMES, set())
c.collection("Equipment")
c.collection("Guides")
c.setup_stage((2.4, -3.4, 1.4), (0, 0, 0.92), 50)
bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
print("SAVED", out)
