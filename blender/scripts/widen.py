"""가동 범위 넓히기: 동작의 p(0→1)를 양끝으로 조금 더 늘린다.

손이 기구에서 떨어지거나, 관절이 한계를 넘거나 거꾸로 접히거나, 몸이 뒤로 젖혀지면 그 앞에서 멈춘다.
몸과 기구의 겹침은 장면 검수(QA)로 따로 확인하고, 걸리면 CAPS 에 (0, 0) 을 넣는다.
"""
import os

DEFAULT = (0.25, 0.25)  # (p=0 쪽, p=1 쪽) 최대 연장
CAPS = {
    # 이미 손으로 맞춘 동작
    "squat": (0, 0), "lat-pulldown": (0, 0), "barbell-curl": (0, 0), "dumbbell-curl": (0, 0),
    "hammer-curl": (0, 0), "cable-curl": (0, 0),
    # 더 늘리면 허리·어깨에 무리한 자세가 되는 동작
    "hip-thrust": (0, 0), "glute-bridge": (0, 0), "back-extension": (0, 0), "lateral-raise": (0, 0),
    "crunch": (0, 0.1), "reverse-crunch": (0, 0.1), "leg-raise": (0.04, 0), "hanging-leg-raise": (0.02, 0.1),
    # 아래로 더 내리면 머리·가슴이 바닥이나 벤치에 닿는 동작
    "push-up": (0, 0.1), "incline-push-up": (0, 0.2), "pike-push-up": (0, 0.2),
}


def _measure(c, body, rest, pose_spec, p):
    pose, info = c.solve_pose(body, rest, pose_spec(p))
    torso = pose["neck"].translation - pose["pelvis"].translation
    return {
        side: (info[side]["gripErrorM"], info[side]["elbowFlexDeg"], info[side]["kneeFlexDeg"],
               pose[f"hand.{side}"].translation.z, pose[f"foot.{side}"].translation.z, torso.y / torso.length)
        for side in "LR"
    }


def _ok(ref, near, prev, now):
    for side in "LR":
        grip, elbow, knee, hand_z, foot_z, lean = now[side]
        r = ref[side]
        if grip > max(r[0] + 0.006, 0.012):
            return False
        for k, low, high in ((1, 7.0, 148.0), (2, 5.0, 140.0)):
            value, trend, step = now[side][k], r[k] - near[side][k], now[side][k] - prev[side][k]
            if not min(low, r[k]) - 0.5 <= value <= max(high, r[k]) + 0.5:
                return False
            if step * trend < 0 and abs(step) > 1.0:  # 거꾸로 접히기 시작
                return False
        if hand_z < min(r[3], 0.035) - 0.015 or foot_z < r[4] - 0.02:
            return False
        if lean * r[5] < 0 and abs(lean) > 0.06:  # 바로 선 자세를 지나 반대로 젖혀짐
            return False
    return True


def limits(c, body, rest, pose_spec, exercise_id):
    result = []
    scale = float(os.environ.get("WIDEN_SCALE", "1"))  # 겹침이 생기면 줄여서 다시 만든다
    caps = [cap * scale for cap in CAPS.get(exercise_id, DEFAULT)]
    for end, direction, cap in zip((0.0, 1.0), (-1.0, 1.0), caps):
        ref = _measure(c, body, rest, pose_spec, end)
        near = _measure(c, body, rest, pose_spec, end - direction * 0.05)
        reached, prev = 0.0, ref
        for i in range(1, 13):
            step = min(cap, i * 0.025)
            if step <= reached:
                break
            try:
                now = _measure(c, body, rest, pose_spec, end + direction * step)
            except (ValueError, ZeroDivisionError):
                break
            if not _ok(ref, near, prev, now):
                break
            reached, prev = step, now
        result.append(reached)
    return result
