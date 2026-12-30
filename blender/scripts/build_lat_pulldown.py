"""랫 풀다운: 몸 앞쪽(쇄골 높이)으로 당긴다. 바·케이블·스택 동기."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real as c  # noqa: E402
from common import V  # noqa: E402

HIP = V((0, 0.0, 0.60))
LEAN = math.radians(13)
TOP = V((0.41, -0.06, 1.69))
BOTTOM = V((0.36, -0.11, 1.015))
PULLEY_Z = 2.12


def grip_point(p, s):
    g = TOP.lerp(BOTTOM, p)
    return V((g.x * s, g.y - 0.045 * math.sin(math.pi * p), g.z))


def pose(p):
    def hand(side, s):
        return grip_point(p, s), V((0.9 * s, 0.45, -0.2))

    def leg(side, s):
        knee = V((0.12 * s, -0.43, 0.585))
        ankle = V((0.125 * s, -0.45, 0.155))
        return knee, ankle, V((0.06 * s, -1, -0.38))

    return {"hip": HIP, "lean": LEAN + math.radians(5 * p), "hand": hand, "leg": leg,
            "scap": V((0, -0.025 + 0.06 * p, 0.055 - 0.095 * p)),
            "palm": lambda side, s: (0, -1, 0)}


def equipment(params, poses):
    c.box("seat", (0, -0.12, 0.475), (0.40, 0.40, 0.07), "pad")
    c.tube("seat_post", (0, -0.1, 0.04), (0, -0.1, 0.44), 0.035)
    for s in (-1, 1):
        c.tube(f"thigh_pad{s}", (0.05 * s, -0.33, 0.715), (0.21 * s, -0.33, 0.715), 0.055, "pad")
    c.tube("thigh_axle", (-0.23, -0.33, 0.715), (0.23, -0.33, 0.715), 0.015, "chrome")
    c.tube("thigh_post", (0, -0.62, 0.04), (0, -0.33, 0.715), 0.024)
    for s in (-1, 1):
        c.tube(f"column{s}", (0.17 * s, 0.55, 0.04), (0.17 * s, 0.55, PULLEY_Z + 0.06), 0.032)
        c.tube(f"base_rail{s}", (0.17 * s, -0.64, 0.04), (0.17 * s, 0.72, 0.04), 0.03)
    c.tube("base_cross", (-0.17, -0.62, 0.04), (0.17, -0.62, 0.04), 0.028)
    c.tube("top_cross", (-0.17, 0.55, PULLEY_Z + 0.06), (0.17, 0.55, PULLEY_Z + 0.06), 0.03)
    c.tube("boom", (0, 0.55, PULLEY_Z + 0.06), (0, TOP.y, PULLEY_Z + 0.06), 0.028)
    for name, y in (("pulley_front", TOP.y), ("pulley_rear", 0.47)):
        c.tube(name, (-0.015, y, PULLEY_Z), (0.015, y, PULLEY_Z), 0.042, "chrome")
    grips = [grip_point(p, 1) for p in params]
    center = [V((0, g.y, g.z)) for g in grips]
    c.stretch_tube("bar", [((-0.5, g.y, g.z), (0.5, g.y, g.z)) for g in grips], 0.015, "chrome")
    for s in (-1, 1):
        c.stretch_tube(f"bar_grip{s}", [((s * (g.x - 0.065), g.y, g.z), (s * (g.x + 0.065), g.y, g.z)) for g in grips], 0.019, "pad")
    c.stretch_tube("cable_bar", [(V((0, TOP.y, PULLEY_Z - 0.035)), m) for m in center], 0.006)
    c.tube("cable_top", (0, TOP.y, PULLEY_Z + 0.042), (0, 0.47, PULLEY_Z + 0.042), 0.006, "cable")
    travel = lambda m: (V((0, TOP.y, PULLEY_Z)) - m).length
    lifts = [travel(m) - min(travel(n) for n in center) for m in center]
    c.weight_stack(0.0, 0.47, lifts)
    c.stretch_tube("cable_stack", [((0, 0.47, PULLEY_Z - 0.035), (0, 0.47, 0.47 + h)) for h in lifts], 0.006)


def main():
    out = c.parse_args("blender/scenes/lat-pulldown.blend")
    c.build_exercise(
        "lat-pulldown", {"latissimus_dorsi", "biceps", "upper_back"}, pose, equipment,
        camera=((3.2, 2.45, 1.75), (0.0, -0.02, 0.96), 40),
        clear_of=["bar", "boom", "cable_bar", "column1", "column-1"],
        out=out,
    )


main()
