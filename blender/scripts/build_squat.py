"""맨몸 스쿼트: 발을 고정하고 앉은 자세(시작)에서 일어선다."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real as c  # noqa: E402
from common import V  # noqa: E402
from motions_arms import swing  # noqa: E402

ANKLE_X = 0.21  # 어깨보다 약간 넓게


def body_line(p):
    """p=0 깊이 앉은 자세(허벅지가 수평 아래), p=1 완전히 선 자세."""
    hip = V((0, 0.235, 0.355)).lerp(V((0, 0.0, 0.878)), p)
    lean = math.radians(-44 + 44 * p)
    return hip, lean


def pose(p):
    hip, lean = body_line(p)

    def hand(side, s):
        shoulder = c.torso_point(hip, lean, c.BODY.joints[side]["shoulder"])
        reach = swing(93 - 87 * p) * 0.598 + V((0.04 * s * p, 0, 0))  # 팔은 편 채로 내린다
        return shoulder + reach + V((0.02 * s, 0, 0)), V((0.5 * s, 0.4, -1))

    def leg(side, s):
        knee, ankle = c.planted_leg(hip, lean, side, (ANKLE_X * s, 0.004, 0.081), (0.45 * s, -1, 0.1))
        return knee, ankle, V((0.34 * s, -1, -0.45))

    return {"hip": hip, "lean": lean, "hand": hand, "leg": leg, "palm": lambda side, s: (-s * p, 0, p - 1)}


def equipment(params, poses):
    c.box("mat", (0, -0.02, -0.006), (1.0, 0.8, 0.014), "pad")


def main():
    out = c.parse_args("blender/scenes/squat.blend")
    c.build_exercise(
        "squat", {"quadriceps", "gluteus", "hamstrings"}, pose, equipment,
        camera=((3.3, -2.0, 1.35), (0.0, -0.05, 0.84), 43),
        clear_of=[],
        out=out,
    )


main()
