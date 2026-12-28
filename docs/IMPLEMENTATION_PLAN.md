# 구현 계획

작성 2026-12-28. 상세 기준은 `EXERCISE_TIMER_SPEC.md`, 화면 기준은 `화면구성.pptx`(4장).
진행 상태는 `PROGRESS.md`, 검증 결과는 `QA_REPORT.md`에 기록한다.

## 환경 점검 결과

| 항목 | 확인 값 |
|---|---|
| OS | Windows 11 Pro 26300 |
| 기존 코드 / Git | 없음 / Git 저장소 아님 |
| Node / npm | 26.13.1 / 11.20.0 |
| Python | 3.12.10 |
| Blender | 5.3.1 (`C:\Program Files\Blender Foundation\Blender 5.3\blender.exe`, PATH 미등록) |
| ffmpeg / ffprobe | 9.1 full build |
| GPU / RAM | AMD Radeon RX 6600 / 64GB |
| 브라우저 | Chrome, Edge 설치됨 |
| 디스크 여유(D:) | 2.0TB |

## Phase

| Phase | 작업 | 결과물 | 인수 테스트 | 위험 |
|---|---|---|---|---|
| 0 | 환경·문서 | 본 문서, DECISIONS, PROGRESS | 도구 버전 실측 | - |
| 1 | 앱 shell, 데이터, 설계/등록 화면 | `src/` | CRUD, 새로고침 유지, 합계 90/20/110, 순서+휴식 이동 | IndexedDB 마이그레이션 |
| 2 | 타이머 상태 기계, 실행 화면 | `src/core/timer`, `features/workout-player` | 단위+e2e(pause, skip, 0초, 마무리 휴식, 숨김) | 영상 이벤트 경합, 자동재생 |
| 3 | 공통 아바타 + 레그 익스텐션 | `blender/`, `loop.mp4` | preview 프레임 육안 검수, ffprobe, 브라우저 재생 | 절차 생성 모델의 해부학 품질 한계 |
| 4 | 체스트 프레스, 랫 풀다운 | 동일 | 동일 + 손/바 접촉 수치 | IK 팔꿈치 방향, 케이블 클리핑 |
| 5 | 통합 QA, PWA, START.bat, README | 실행 패키지 | lint/typecheck/test/build/e2e/asset 검증, 3개 화면 크기, 오프라인 | 서비스 워커의 영상 Range 요청 |

## 테스트 계획
- 단위(Vitest): 타이머 상태 기계(주입 시각), 루틴 검증/합계, 저장소(fake-indexeddb), 백업.
- E2E(Playwright, 설치된 Chrome 사용): 실제 MP4 재생 포함.
- 에셋: `scripts/validate-assets.mjs`(해시·ffprobe), Blender 접촉/근육값 QA JSON, 대표 프레임 육안 확인.
