# Blender 에셋 파이프라인

확인 환경: Blender 5.3.1 (EEVEE), AMD RX 6600, Windows 11.

## 스크립트
| 파일 | 역할 |
|---|---|
| `real.py` | BodyParts3D 메시 읽기·리깅·근육·외피(운동 3종이 사용). 입력: `blender/external/bodyparts3d/` |
| `common.py` | 리그, 골격, 반투명 피부, 반바지, 근육, IK 계산, 기구 도구, 카메라/조명, QA |
| `build_avatar.py` | `avatar_base.blend` (neutral pose) |
| `build_leg_extension.py`, `build_chest_press.py`, `build_lat_pulldown.py` | 운동별 포즈·기구·카메라 → `.blend` + `qa/*.json` |
| `render_exercise.py` | preview(640×360, 3프레임) / final(1920×1080, 120프레임) PNG |
| `validate_scene.py` | collection·bone·근육·weight·driver 검사 |

`.blend`가 이미 있으면 build 스크립트는 `-- --force` 없이는 덮어쓰지 않습니다.

`render_exercise.py --view 1~7` 은 45도씩 돌린 720p 프레임을 `frames_v<n>/` 에 만듭니다. 패키징에는 6종 모두의 7개 시점이 필요합니다.

## 구조와 방식
> 운동 3종은 `real.py`(BodyParts3D 기반)를 씁니다. 아래의 리그·피부·근육 설명 중 캡슐 피부와 튜브 근육은 `avatar_base.blend`(이전 방식)에만 해당합니다.
> 원본 데이터는 저장소에 넣지 않습니다. `ASSET_LICENSES.md` 의 주소에서 `isa_BP3D_4.0_obj_99.zip` 과 `isa_element_parts.txt` 를 받아 위 폴더에 두고 zip 을 풉니다.
- Collection: Skeleton, Muscles, Skin, Clothing, Rig, Equipment, Camera, Lighting, Guides.
- **공통 아바타 전파**: 운동 장면은 `avatar_base.blend`를 링크하지 않고 `common.py`의 같은 함수로 생성합니다. 아바타를 고치려면 `common.py`를 수정하고 전체를 다시 만듭니다. `.blend`에서 손으로 고친 내용은 재생성 때 사라집니다.
- **리그**: 손·발 목표점에서 2-bone IK를 Python으로 계산해 프레임마다 bake 합니다. 장면의 `IK_hand/IK_foot` empty는 위치 확인용 guide이며, 움직여도 팔다리를 끌고 가는 live IK constraint는 아닙니다.
- **피부**: 캡슐 합성 → voxel remesh → 거리 기반 weight. 정면 alpha 약 0.27, 윤곽 약 0.92.
- **근육**: 부착점 경로를 따라 만든 튜브. 프레임별 shape key와 색 keyframe. driver·handler·내장 스크립트 없음.
- 단축값 = (Lmax−Lcur)/(Lmax−Lmin). 길이 변화가 3% 미만이면 중립. 색은 목표·보조 근육만 변합니다.

## QA 수치 읽는 법
- `handToGripErrorM`: 손 중심과 그립 목표의 거리. 손을 목표에 맞춰 계산하므로 0은 "도달 범위 안"이라는 뜻이며 손가락 접촉 검증이 아닙니다.
- `unintendedIntersections`: 지정한 기구 일부와 피부(손 제외)의 교차를 1·16·31·46·61 프레임에서 검사. 좌석·패드 같은 의도된 접촉의 관통 깊이는 재지 않습니다.
- `muscles.*.relativeChange`: 경로 길이 변화율(근사).
