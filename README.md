# AI 운동 타이머

운동 프로그램을 설계하고, 운동→휴식→다음 운동을 순서대로 실행하는 로컬 웹앱입니다. 데이터는 이 PC의 브라우저(IndexedDB)에만 저장합니다.

## 실행

| 동작 | 방법 |
|---|---|
| 시작 | `START.bat` 더블클릭. 빌드 후 브라우저가 열립니다. |
| 주소 | http://127.0.0.1:4173 (이 PC에서만 접속 가능) |
| 종료 | 실행 창에서 `Ctrl+C` 또는 창 닫기 |
| 재시작 | `START.bat` 다시 실행. 이미 실행 중이면 브라우저만 엽니다. |
| 처음 설치(다른 PC) | Node.js 설치 후 이 폴더에서 `npm ci` 한 번(인터넷 필요) |
| 개발 서버 | `npm run dev` → http://127.0.0.1:5173 |

저장 데이터는 주소(포트 포함)와 브라우저별로 따로 보관됩니다. 4173(실행)과 5173(개발)의 데이터는 서로 보이지 않습니다. 옮기려면 설정의 백업/가져오기를 사용하세요.

## 사용 순서
1. **운동 설계**: 라이브러리에서 운동 추가 → 운동/휴식 초 입력 → ↑↓ 또는 ⠿ 끌기로 순서 변경 → 저장.
2. **운동 시작**: 프로그램 선택 → 시작. 좌측 영상, 우측 원형 카운트다운(운동=주황, 휴식=초록).
3. **운동 등록**: 운동명과 MP4/WebM(200MB 이하)을 올리면 라이브러리에 추가됩니다. 브라우저에만 저장되고 백업 파일에는 영상이 들어가지 않습니다.
4. **운동 목록 순서**: 운동 목록과 설계 화면 왼쪽 목록에서 ⠿를 마우스나 손가락으로 끌어 순서를 바꿉니다(운동 목록은 ↑↓도 가능).

탭을 숨기거나 화면을 잠그면 자동으로 일시정지합니다. 새로고침 후에는 일시정지 상태로 복구됩니다(최대 1초 정도 오차).

오프라인 실행은 온라인에서 실행 주소를 한 번 연 뒤에 가능합니다. 샘플 프로그램의 영상은 그때 저장되고, **다른 동작의 영상은 온라인에서 한 번 재생하거나 운동을 실행해야 저장됩니다.** 단, 주소가 로컬 서버이므로 서버 없이 여는 것은 캐시가 남아 있는 같은 브라우저에서만 됩니다.

## 파일 위치

| 내용 | 경로 |
|---|---|
| 앱 소스 | `src/` |
| Blender 원본 | `blender/scenes/avatar_base.blend`, `leg-extension.blend`, `chest-press.blend`, `lat-pulldown.blend` |
| 생성 스크립트 | `blender/scripts/`, `scripts/` |
| 영상·poster·metadata | `public/assets/exercises/<id>/`, 목록 `manifest.json` |
| 검수 수치 | `blender/qa/*.json` |
| 문서 | `docs/` |

## 검증

```
npm run typecheck
npm run lint
npm test
npm run e2e              # 설치된 Chrome 필요, 110초 실시간 완주 포함 약 3분
npm run validate:assets  # ffmpeg/ffprobe 필요
```

## 영상 다시 만들기
Blender 5.3.1, ffmpeg 9.1, Windows에서 확인했습니다. 생성물을 덮어씁니다.

```
powershell -ExecutionPolicy Bypass -File scripts\build-assets.ps1
```
`-Preview`를 붙이면 운동별 대표 3프레임만 렌더합니다. Blender 경로가 다르면 `-Blender "<blender.exe>"`. 자세한 내용은 `blender/README.md`.

## 꼭 알아 둘 한계
- 운동 영상의 인체는 **BodyParts3D, © The Database Center for Life Science (CC BY 4.0)** 메시를 리깅한 교육용 모델입니다. 광배근·복직근은 근사 형상이며, 해부학·운동 동작 전문가 검수를 받지 않았습니다.
- 근육 색은 **근육별 상대 길이**(각자의 최소~최대)를 나타냅니다. 실제 활성도·힘·EMG가 아니며, 길이 변화가 작은 근육(예: 삼두 약 6%)도 색은 전체 범위로 변합니다.
- 운동 처방이나 의료 정보가 아닙니다.
- 운동 설계 "관리자 모드"는 로그인 없는 편집 화면이며 보안 기능이 아닙니다.
- Chrome(Windows)에서만 확인했습니다. 미검증 항목은 `docs/QA_REPORT.md`에 있습니다.

## 문제 해결
- **4173 포트 사용 중**: 해당 프로그램을 종료한 뒤 다시 실행합니다. 데이터 분리를 막기 위해 포트를 자동 변경하지 않습니다.
- **다른 탭에서 실행 중**: 운동 화면은 한 탭만 소유합니다. 다른 탭을 닫으세요.
- **영상 누락**: `npm run validate:assets`로 확인하고 필요하면 영상을 다시 만듭니다.

## 저장소에 없는 파일
운동 6종의 `.blend`(각 약 50MB), 렌더 프레임, BodyParts3D 원본은 저장소에 넣지 않았습니다. `.blend` 는 `blender/README.md` 의 원본 데이터를 받은 뒤 `build_*.py` 로 다시 만듭니다. 앱 실행에 필요한 영상은 `public/assets/exercises/` 에 포함되어 있습니다.

## 배포
https://exercise-timer-psi.vercel.app (Vercel 팀 jkc5, 프로젝트 exercise-timer)
재배포: `npx vercel deploy --prod --scope jkc5` — `.vercelignore` 에 적힌 빌드 파일만 올라갑니다.
