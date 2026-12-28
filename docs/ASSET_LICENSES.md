# 에셋 출처·라이선스

| 에셋 | 출처 | 제작 방법 | 비고 |
|---|---|---|---|
| 인체 메시(골격·근육·외피) | **BodyParts3D 4.0 (DBCLS)** | `blender/scripts/real.py` 가 변환·리깅 | CC BY 4.0, 아래 표기 필수 |
| 광배근·복직근, 반바지, 재질, 동작 | 자체 제작 | `real.py`, `build_*.py` | 광배근·복직근은 원본에 없어 근사 형상으로 추가. 모션캡처 미사용 |
| 기구 3종 | 자체 제작 | `build_*.py` | 상표·특정 제품 형상 복제 없음(일반형) |
| 영상·poster 3종 | 자체 렌더 | Blender 5.3.1 → ffmpeg(libx264) | 해시는 `manifest.json` |
| 효과음 | 브라우저 WebAudio 단음 생성 | `features/workout-player/audio.ts` | 음원 파일 없음 |
| 아이콘 | 자체 SVG | `public/icon.svg` | |
| 글꼴 | 시스템 글꼴 | - | 배포 글꼴 없음 |

## BodyParts3D 표기
> BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International

- 원본: https://dbarchive.biosciencedbc.jp/en/bodyparts3d/download.html (`isa_BP3D_4.0_obj_99.zip`, sha256 `ac7d9ab0b3d75b4c75445f0f39e3782f309bbb321d2191f449773107ae504793`)
- 라이선스: https://creativecommons.org/licenses/by/4.0/ — 공식 라이선스 안내 페이지(2025-02-27 갱신)를 확인함. Terms of Service PDF는 읽지 않았음.
- 변경 내용: 좌표·단위 변환, 리깅, 손가락 굽힘, 외피 remesh, 사타구니 평탄화와 가림복, 재질, 근육 색 변화, 애니메이션, 광배근·복직근 추가.
- 표시 위치: 앱의 운동 상세·재생 창, `manifest.json`/`metadata.json` 의 `source`.
- 이전 절차 생성 버전은 `backup/v1-procedural/` 에 보관.

- `화면구성.pptx`의 예시 캐릭터 이미지와 참고 사이트(MUSQ, MuscleWiki)의 이미지·영상·모델은 사용하지 않았습니다.
- 자체 제작 에셋의 배포 라이선스는 정해지지 않았습니다. 공개 배포 전에 프로젝트 소유자가 정해야 합니다.
- npm 의존성은 각 패키지의 라이선스를 따릅니다(`package-lock.json` 참고). 배포 전 라이선스 목록 점검은 하지 않았습니다.
- 사용자가 업로드한 영상의 권리는 업로드한 사람에게 책임이 있습니다.
