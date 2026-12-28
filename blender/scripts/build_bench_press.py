"""바벨 벤치프레스: 벤치에 누워 가슴 위(시작)에서 팔을 편다."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real as c  # noqa: E402
from common import V  # noqa: E402

HIP = V((0, 0.0, 0.578))
LEAN = math.radians(90)  # 머리가 +Y, 가슴이 위
BOTTOM = V((0, 0.36, 0.752))
TOP = V((0, 0.47, 1.115))
GRIP_X = 0.35


def bar_point(p):
    return BOTTOM.lerp(TOP, p)


def pose(p):
    def hand(side, s):
        return bar_point(p) + V((GRIP_X * s, 0, 0)), V((1.0 * s, -0.45, -0.35))

    def leg(side, s):
        knee, ankle = c.planted_leg(HIP, LEAN, side, (0.25 * s, -0.43, 0.081), (0.25 * s, -0.2, 1))
        return knee, ankle, V((0.3 * s, -1, -0.45))

    return {"hip": HIP, "lean": LEAN, "hand": hand, "leg": leg, "scap": V((0, 0, -0.015)),
            "palm": lambda side, s: (0, -1, 0)}


def equipment(params, poses):
    c.box("bench", (0, 0.40, 0.425), (0.30, 1.18, 0.07), "pad")
    for y in (-0.05, 0.85):
        c.tube(f"bench_leg{y}", (0, y, 0.04), (0, y, 0.39), 0.035)
        c.tube(f"bench_foot{y}", (-0.22, y, 0.035), (0.22, y, 0.035), 0.03)
    bars = [bar_point(p) for p in params]
    c.stretch_tube("bar", [((-1.0, b.y, b.z), (1.0, b.y, b.z)) for b in bars], 0.014, "chrome")
    for s in (-1, 1):
        for i, (x, r) in enumerate(((0.80, 0.17), (0.855, 0.14))):
            c.stretch_tube(f"plate{s}_{i}", [((s * x, b.y, b.z), (s * (x + 0.05), b.y, b.z)) for b in bars], r, "plate")
        c.tube(f"upright{s}", (0.56 * s, 0.70, 0.03), (0.56 * s, 0.70, 1.12), 0.032)
        c.tube(f"hook{s}", (0.56 * s, 0.70, 1.02), (0.56 * s, 0.62, 1.04), 0.018, "chrome")
        c.tube(f"rack_base{s}", (0.56 * s, 0.30, 0.03), (0.56 * s, 0.98, 0.03), 0.03)
    c.tube("rack_cross", (-0.56, 0.90, 0.03), (0.56, 0.90, 0.03), 0.028)


def main():
    out = c.parse_args("blender/scenes/bench-press.blend")
    c.build_exercise(
        "bench-press", {"pectoralis_major", "triceps", "anterior_deltoid"}, pose, equipment,
        camera=((2.1, -1.75, 2.05), (0.0, 0.30, 0.62), 45),
        clear_of=["bar", "upright1", "upright-1"],
        out=out,
    )


main()
