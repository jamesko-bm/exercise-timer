"""풀업: 오버핸드로 매달린 자세(시작)에서 턱이 바 근처까지 당긴다."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real as c  # noqa: E402
from common import V  # noqa: E402

BAR = V((0, 0.0, 2.25))
GRIP_X = 0.37


def pose(p):
    hip = V((0, -0.04, 1.215)).lerp(V((0, -0.005, 1.63)), p)
    lean = math.radians(5 + 17 * p)

    def hand(side, s):
        return BAR + V((GRIP_X * s, 0, 0)), V((1.0 * s, -0.25, -0.45))

    def leg(side, s):
        joint = c.torso_point(hip, lean, c.BODY.joints[side]["hip"])
        knee = joint + V((0.0, -0.10, -1)).normalized() * c.BODY.thigh
        ankle = knee + V((-0.05 * s, 0.82, -0.57)).normalized() * c.BODY.shin
        return knee, ankle, V((0, 0.35, -1))

    return {"hip": hip, "lean": lean, "hand": hand, "leg": leg,
            "scap": V((0, -0.015 + 0.035 * p, 0.04 - 0.065 * p)), "palm": lambda side, s: (0, -1, 0)}


def equipment(params, poses):
    c.tube("bar", (-0.66, BAR.y, BAR.z), (0.66, BAR.y, BAR.z), 0.016, "chrome")
    for s in (-1, 1):
        c.tube(f"post{s}", (0.66 * s, 0.0, 0.03), (0.66 * s, 0.0, BAR.z + 0.06), 0.038)
        c.tube(f"foot{s}", (0.66 * s, -0.55, 0.03), (0.66 * s, 0.55, 0.03), 0.035)
    c.tube("rear_cross", (-0.66, 0.0, 0.10), (0.66, 0.0, 0.10), 0.025)


def main():
    out = c.parse_args("blender/scenes/pull-up.blend")
    c.build_exercise(
        "pull-up", {"latissimus_dorsi", "biceps", "upper_back"}, pose, equipment,
        camera=((2.3, 3.1, 1.75), (0.0, 0.0, 1.33), 35),
        clear_of=["bar", "post1", "post-1", "rear_cross"],
        out=out,
    )


main()
