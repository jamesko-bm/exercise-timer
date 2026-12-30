"""근육 색의 진하기(0~1)를 장면의 관절 각도에서 구한다. 좌우를 따로 계산한다.

힘이 많이 들어가는 자세를 동작마다 정한 교육용 근사다. 실제 근활성도(EMG)나 힘을 잰 값이 아니다.
"""
import math

# 동작: (재는 값, +1 이면 값이 클수록 / -1 이면 작을수록 힘이 큼)
TABLE = {}
for names, rule in (
    ("squat split-squat front-lunge reverse-lunge bulgarian-split-squat leg-press walking-lunge side-lunge "
     "lunge-knee-kick jumping-lunge seated-leg-curl", ("knee", 1)),
    ("leg-extension", ("knee", -1)),
    ("deadlift stiff-leg-deadlift leg-raise hanging-leg-raise reverse-crunch", ("hip", 1)),
    ("hip-thrust glute-bridge back-extension", ("hip", -1)),
    ("lat-pulldown pull-up chin-up assisted-pull-up barbell-curl dumbbell-curl hammer-curl incline-dumbbell-curl "
     "preacher-curl concentration-curl cable-curl push-up incline-push-up pike-push-up bench-dips parallel-bar-dips "
     "bench-press close-grip-bench-press incline-barbell-press incline-dumbbell-press incline-machine-press "
     "chest-press barbell-shoulder-press dumbbell-shoulder-press machine-shoulder-press "
     "lying-triceps-extension overhead-triceps-extension", ("elbow", 1)),
    ("cable-pushdown dumbbell-kickback", ("elbow", -1)),
    ("lateral-raise", ("shoulder", 1)),
    ("pec-deck-fly cable-fly", ("gap", -1)),
    ("reverse-pec-deck", ("gap", 1)),
    ("standing-calf-raise seated-calf-raise", ("heel", 1)),
    ("crunch cat-cow", ("trunk", 1)),
    ("russian-twist", ("twist", 1)),
    ("bicycle-crunch", ("cross_knee", 1)),
    ("running spin-bike upright-bike recumbent-bike", ("drive", 1)),
    ("plank high-plank air-bike reverse-crunch-cycling world-greatest-stretch", ("hold", 1)),
):
    for name in names.split():
        TABLE[name] = rule

MINIMUM = {"gap": 0.05, "heel": 0.02, "trunk": 6.0, "twist": 6.0}  # 이보다 덜 변하면 버티는 동작


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _values(rig, kind, side):
    b = rig.pose.bones
    vec = lambda name: b[name].tail - b[name].head
    angle = lambda u, v: math.degrees(u.angle(v))
    torso = b["neck"].head - b["pelvis"].head
    if kind == "knee":
        return angle(vec(f"thigh.{side}"), vec(f"shin.{side}"))
    if kind == "cross_knee":
        other = "R" if side == "L" else "L"
        return angle(vec(f"thigh.{other}"), vec(f"shin.{other}"))
    if kind == "elbow":
        return angle(vec(f"upper_arm.{side}"), vec(f"forearm.{side}"))
    if kind == "hip":
        return 180.0 - angle(torso, vec(f"thigh.{side}"))
    if kind == "shoulder":
        return angle(-torso, vec(f"upper_arm.{side}"))
    if kind == "gap":
        return (b["hand.L"].head - b["hand.R"].head).length
    if kind == "heel":
        return b[f"foot.{side}"].head.z
    if kind == "trunk":
        return angle(vec("pelvis"), vec("chest"))
    if kind == "twist":
        shoulders = b["upper_arm.L"].head - b["upper_arm.R"].head
        hips = b["thigh.L"].head - b["thigh.R"].head
        turned = math.degrees(math.atan2(hips.cross(shoulders).dot(torso.normalized()), hips.dot(shoulders)))
        return turned if side == "L" else -turned
    raise KeyError(kind)


def loads(scene, rig, exercise):
    """{"L": [프레임별 0~1], "R": [...]}"""
    kind, sign = TABLE[exercise]
    frames = range(scene.frame_start, scene.frame_end + 1)
    count = len(frames)
    hold = [0.8 + 0.12 * math.sin(2 * math.pi * i / count) for i in range(count)]
    if kind == "hold":
        return {"L": hold, "R": hold}
    raw = {"L": [], "R": []}
    for frame in frames:
        scene.frame_set(frame)
        for side in "LR":
            raw[side].append(_values(rig, "knee" if kind == "drive" else kind, side))
    if kind == "drive":  # 페달을 밟거나 땅을 미는 동안(무릎이 펴지는 동안) 진하게
        for side in "LR":
            v = raw[side]
            speed = [max(0.0, v[i - 1] - v[(i + 1) % count]) for i in range(count)]
            raw[side] = [sum(speed[(i + k) % count] for k in range(-4, 5)) / 9 for i in range(count)]
    everything = raw["L"] + raw["R"]
    low, high = min(everything), max(everything)
    if high - low < MINIMUM.get(kind, 8.0 if kind != "drive" else 0.3):
        return {"L": hold, "R": hold}
    result = {}
    for side in "LR":
        x = [(v - low) / (high - low) for v in raw[side]]
        other = raw["R" if side == "L" else "L"]
        if max(raw[side]) - min(raw[side]) < 0.25 * (max(other) - min(other)):  # 쉬는 팔·다리
            result[side] = [0.08] * count
            continue
        result[side] = [smooth((v if sign > 0 else 1.0 - v) / 0.8) for v in x]
    return result
