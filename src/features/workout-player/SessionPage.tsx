import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useApp } from '../../app/context';
import { OrbitFrame, useOrbit } from '../../components/Orbit';
import { Modal } from '../../components/ui';
import { formatClock, totals } from '../../core/routine';
import { isFinished, type TimerState } from '../../core/timer/machine';
import type { RoutineSnapshot, TimerStyle } from '../../types';
import { beep, unlockAudio } from './audio';
import { Ring } from './Ring';
import { createSession } from './session';
import { clock, useSession } from './useSession';

const PAUSE_TEXT: Record<string, string> = {
  user: '일시정지',
  hidden: '화면이 가려져 자동 일시정지했습니다',
  buffering: '영상 버퍼링 중',
  autoplay: '브라우저가 자동 재생을 막았습니다. 재개를 눌러 주세요',
  confirm: '일시정지',
  restored: '이전 운동을 복구했습니다. 최대 1초 정도 오차가 있을 수 있습니다',
};

/** +/- 한 번에 바뀌는 시간 */
const ADJUST_SEC = 10;

export function SessionPage() {
  const { sessionId = '' } = useParams();
  return <Session key={sessionId} sessionId={sessionId} />;
}

function Session({ sessionId }: { sessionId: string }) {
  const { byId, settings, updateSettings } = useApp();
  const { ownership, record, state, media, dispatch, loadOne, saveFailed } = useSession(sessionId, byId);

  if (ownership === 'blocked')
    return <Notice text="다른 탭에서 운동이 실행 중입니다. 그 탭을 닫으면 이 화면에서 이어집니다." />;
  if (record === null) return <Notice text="운동 기록을 찾을 수 없습니다." />;
  if (!record || !state) return <Notice text="운동 준비 중…" />;
  if (isFinished(state)) return <Summary plan={record.plan} state={state} endedAt={record.endedAt} />;
  if (state.status === 'idle') return <Notice text="영상을 준비하는 중입니다. 준비가 끝나면 시작합니다." />;
  return (
    <Player
      plan={record.plan}
      state={state}
      media={media}
      dispatch={dispatch}
      loadOne={loadOne}
      saveFailed={saveFailed}
      sound={settings.sound}
      toggleSound={() => updateSettings({ sound: !settings.sound })}
      wakeLock={settings.wakeLock}
      timeFormat={settings.timeFormat}
      timerStyle={settings.timerStyle}
      viewsOf={(id) => byId.get(id)?.views}
    />
  );
}

function Notice({ text }: { text: string }) {
  return (
    <main className="page">
      <p role="status">{text}</p>
      <Link to="/">홈으로</Link>
    </main>
  );
}

type SessionApi = ReturnType<typeof useSession>;
interface PlayerProps {
  plan: RoutineSnapshot;
  state: TimerState;
  media: SessionApi['media'];
  dispatch: SessionApi['dispatch'];
  loadOne: SessionApi['loadOne'];
  saveFailed: boolean;
  sound: boolean;
  toggleSound: () => void;
  wakeLock: boolean;
  timeFormat: 'seconds' | 'mmss';
  timerStyle: TimerStyle;
  viewsOf: (exerciseId: string) => string[] | undefined;
}

function Player({ plan, state, media, dispatch, loadOne, saveFailed, sound, toggleSound, wakeLock, timeFormat, timerStyle, viewsOf }: PlayerProps) {
  const video = useRef<HTMLVideoElement>(null);
  const stall = useRef<ReturnType<typeof setTimeout>>(undefined);
  const [confirming, setConfirming] = useState(false);
  const [previewNext, setPreviewNext] = useState(false);
  const resumeAfterConfirm = useRef(false);
  // 전체화면 보기: 영상·시간·다음 안내만 남긴다. 전체화면 API 가 없는 기기에서도 배치는 적용한다.
  const [focus, setFocus] = useState(() => !!document.fullscreenElement);
  const [menu, setMenu] = useState(false);
  const [timeOnly, setTimeOnly] = useState(false);

  useEffect(() => {
    const sync = () => {
      setFocus(!!document.fullscreenElement);
      setMenu(false);
    };
    document.addEventListener('fullscreenchange', sync);
    return () => document.removeEventListener('fullscreenchange', sync);
  }, []);

  const step = plan.steps[state.stepIndex]!;
  const next = plan.steps[state.stepIndex + 1];
  const rest = state.phase === 'rest';
  const playing = state.status === 'running' && !rest;
  const src = media.get(step.exerciseId)?.videoUrl;
  // 운동 중에는 지금 동작의 메모, 준비 중에는 준비 메모(없으면 곧 할 동작의 메모)
  const memo = rest ? step.restMemo?.trim() || next?.memo?.trim() : step.memo?.trim();
  const orbit = useOrbit(video, src, viewsOf(step.exerciseId));
  const seconds = Math.ceil(state.remainingMs / 1000);
  const timeText = timeFormat === 'mmss' || seconds >= 60 ? formatClock(seconds) : String(seconds);
  const stateLabel = state.status === 'paused' ? '일시정지' : state.status === 'preparing' ? '불러오는 중' : state.status === 'media-error' ? '영상 오류' : rest ? '준비' : '남은 시간';
  const elapsed = Math.floor((state.actualWorkMs + state.actualRestMs) / 1000);
  const nextPoster = next ? media.get(next.exerciseId)?.posterUrl : null;
  const nextVideo = next ? media.get(next.exerciseId)?.videoUrl : undefined;

  // +/- 로 조정한 시간도 전체 시간과 진행률에 반영한다
  const adjusted = state.adjustedMs ?? 0;
  const total = totals(plan.steps).total * 1000 + adjusted;
  const earlier = adjusted - (state.durationMs - (rest ? step.restSec : step.workSec) * 1000);
  const before = totals(plan.steps.slice(0, state.stepIndex)).total * 1000 + (rest ? step.workSec * 1000 : 0) + earlier;
  const progress = total ? (before + state.durationMs - state.remainingMs) / total : 0;

  // 단계가 바뀌면 첫 프레임부터
  useEffect(() => {
    setPreviewNext(false);
    if (video.current) video.current.currentTime = 0;
  }, [state.token, src]);

  useEffect(() => {
    const element = video.current;
    if (!element || !src) return;
    // buffering 중에는 canplay 를 받기 위해 재생 요청을 유지
    if (playing) {
      element.play().catch((error: DOMException) => {
        if (error.name === 'NotAllowedError') dispatch({ type: 'PAUSE', reason: 'autoplay', now: clock() });
      });
    } else if (state.pauseReason !== 'buffering') element.pause();
  }, [playing, src, orbit.src, state.token, state.pauseReason, dispatch]);

  useEffect(() => () => clearTimeout(stall.current), [state.token]);

  const cue = useRef('');
  useEffect(() => {
    if (!sound || state.status !== 'running') return;
    const fresh = state.durationMs - state.remainingMs < 600;
    const key = fresh ? `${state.token}:start` : seconds <= 3 ? `${state.token}:${seconds}` : '';
    if (key && cue.current !== key) {
      cue.current = key;
      beep(fresh ? 880 : 520);
    }
  }, [sound, state.status, state.token, state.durationMs, state.remainingMs, seconds]);

  useEffect(() => {
    if (!wakeLock || state.status !== 'running' || !navigator.wakeLock) return;
    let lock: WakeLockSentinel | null = null;
    let cancelled = false;
    navigator.wakeLock
      .request('screen')
      .then((l) => (cancelled ? void l.release() : void (lock = l)))
      .catch(() => undefined);
    return () => {
      cancelled = true;
      void lock?.release();
    };
  }, [wakeLock, state.status]);

  const askStop = () => {
    resumeAfterConfirm.current = state.status === 'running' || state.status === 'preparing';
    dispatch({ type: 'PAUSE', reason: 'confirm', now: clock() });
    setConfirming(true);
  };
  const keepGoing = () => {
    setConfirming(false);
    if (resumeAfterConfirm.current) dispatch({ type: 'RESUME', now: clock() });
  };

  const toggleFocus = () => {
    setFocus(!focus);
    setMenu(false);
    if (document.fullscreenElement) void document.exitFullscreen();
    else if (!focus) void document.documentElement.requestFullscreen?.().catch(() => undefined);
  };

  return (
    <div className={`player ${rest ? 'is-rest' : 'is-work'} ${focus ? 'focus' : ''} ${timeOnly ? 'time-only' : ''}`}>
      {focus && (
        <button type="button" className="menu-button" aria-expanded={menu} onClick={() => setMenu(!menu)}>
          메뉴
        </button>
      )}
      <header>
        <h1>{plan.name}</h1>
        <p>
          전체 진행 {state.stepIndex + 1}/{plan.steps.length}
          <progress value={progress} max={1} aria-label="전체 프로그램 진행률" />
        </p>
      </header>

      <div className="stage">
        <section className="screen" aria-label="운동 영상" hidden={timeOnly}>
          <OrbitFrame orbit={orbit} hidden={rest}>
            <video
              ref={video}
              data-testid="work-video"
              src={orbit.src}
              poster={media.get(step.exerciseId)?.posterUrl ?? undefined}
              loop
              muted
              playsInline
              preload="auto"
              aria-label={`${step.name} 동작 영상`}
              onError={() => src && dispatch({ type: 'MEDIA_ERROR', exerciseId: step.exerciseId, token: state.token, now: clock() })}
              onWaiting={() => {
                clearTimeout(stall.current);
                stall.current = setTimeout(() => dispatch({ type: 'PAUSE', reason: 'buffering', now: clock() }), 1500);
              }}
              onPlaying={() => clearTimeout(stall.current)}
              onCanPlay={() => {
                clearTimeout(stall.current);
                if (state.pauseReason === 'buffering') dispatch({ type: 'RESUME', now: clock() });
              }}
            />
          </OrbitFrame>
          {rest &&
            (next ? (
              <div className="next-preview">
                {previewNext && nextVideo ? (
                  <video src={nextVideo} autoPlay loop muted playsInline aria-label={`${next.name} 미리보기 영상`} />
                ) : (
                  nextPoster && <img src={nextPoster} alt={`다음 운동 ${next.name}`} />
                )}
                <p>
                  다음 운동 미리보기
                  <button type="button" onClick={() => setPreviewNext(!previewNext)}>
                    {previewNext ? '미리보기 정지' : '미리보기 재생'}
                  </button>
                </p>
              </div>
            ) : (
              <p className="screen-message">마무리 준비</p>
            ))}
        </section>

        <aside className="info">
          <p className="elapsed" data-testid="elapsed">
            총 소요시간 <b>{formatClock(elapsed)}</b> / 전체 시간 <b>{formatClock(total / 1000)}</b>
          </p>
          <Ring variant={timerStyle} label={stateLabel} tone={rest ? 'rest' : 'work'} text={timeText} total={state.durationMs / 1000} left={seconds} />
          <div className="adjust" role="group" aria-label="남은 시간 조정">
            {[-ADJUST_SEC, ADJUST_SEC].map((sec) => (
              <button
                key={sec}
                type="button"
                aria-label={`남은 시간 ${Math.abs(sec)}초 ${sec < 0 ? '줄이기' : '늘리기'}`}
                onClick={() => dispatch({ type: 'ADJUST', deltaMs: sec * 1000, now: clock() })}
              >
                {sec < 0 ? '−' : '＋'} {Math.abs(sec)}초
              </button>
            ))}
          </div>
          <div className="info-card" data-testid="info-card">
            {memo && (
              <p className="card-memo" data-testid="memo">
                <b>메모:</b> {memo}
              </p>
            )}
            <p className="title">
              <small>다음: </small>
              {!rest && step.restSec > 0 ? `준비 ${step.restSec}초` : (next?.name ?? '운동 완료')}
            </p>
          </div>
          <p role="status" aria-live="polite" className="status-line">
            {state.status === 'paused' && PAUSE_TEXT[state.pauseReason ?? 'user']}
            {state.status === 'preparing' && '영상을 준비하는 중입니다'}
          </p>
          {state.status === 'media-error' && (
            <div role="alert" className="banner warn">
              영상을 불러오거나 재생할 수 없습니다. 타이머를 멈췄습니다.
              <button
                type="button"
                onClick={() => {
                  dispatch({ type: 'RETRY', now: clock() });
                  void loadOne(step.exerciseId);
                }}
              >
                다시 시도
              </button>
              <button type="button" onClick={() => dispatch({ type: 'SKIP', now: clock() })}>
                이 운동 건너뛰기
              </button>
            </div>
          )}
          {saveFailed && <p role="alert" className="banner warn">진행 상태를 저장하지 못하고 있습니다.</p>}
          <span className="visually-hidden" aria-live="assertive">
            {rest ? '준비' : `${step.name} 운동`}
          </span>
        </aside>
      </div>

      <nav className="controls" aria-label="운동 조작" hidden={focus && !menu}>
        {state.status === 'paused' ? (
          <button
            type="button"
            className="primary"
            onClick={() => {
              unlockAudio();
              setMenu(false);
              dispatch({ type: 'RESUME', now: clock() });
            }}
          >
            재개
          </button>
        ) : (
          <button type="button" className="primary" onClick={() => dispatch({ type: 'PAUSE', reason: 'user', now: clock() })}>
            일시정지
          </button>
        )}
        <button type="button" title="준비 중에는 직전 운동, 운동 중에는 현재 운동을 처음부터" onClick={() => dispatch({ type: 'PREVIOUS', now: clock() })}>
          이전
        </button>
        <button type="button" title="운동 중에는 준비(있으면)로, 준비 중에는 다음 운동으로" onClick={() => dispatch({ type: 'SKIP', now: clock() })}>
          {rest ? '준비 건너뛰기' : '다음'}
        </button>
        <button type="button" aria-pressed={!sound} onClick={() => (unlockAudio(), toggleSound())}>
          {sound ? '음소거' : '소리 켜기'}
        </button>
        <button type="button" onClick={() => (setTimeOnly(!timeOnly), setMenu(false))}>
          {timeOnly ? '동작 보기' : '시간만 보기'}
        </button>
        <button type="button" onClick={toggleFocus}>
          {focus ? '전체화면 나가기' : '전체화면'}
        </button>
        <button type="button" className="danger" onClick={askStop}>
          종료
        </button>
      </nav>

      {confirming && (
        <Modal title="운동을 종료할까요?" onClose={keepGoing}>
          <div className="actions">
            <button type="button" className="primary" onClick={keepGoing}>
              계속
            </button>
            <button
              type="button"
              className="danger"
              onClick={() => {
                setConfirming(false);
                dispatch({ type: 'STOP', now: clock() });
              }}
            >
              종료 확인
            </button>
          </div>
        </Modal>
      )}
    </div>
  );
}

function Summary({ plan, state, endedAt }: { plan: RoutineSnapshot; state: TimerState; endedAt: string | null }) {
  const navigate = useNavigate();
  const sum = totals(plan.steps);
  const planned = sum.total + (state.adjustedMs ?? 0) / 1000;
  return (
    <main className="page">
      <section className="card">
        <h1>{state.status === 'completed' ? '운동 완료' : '운동 종료'}</h1>
        <h2>{plan.name}</h2>
        <ul>
          {plan.steps.map((s) => (
            <li key={s.id}>
              {s.name}: {state.outcomes[s.id] === 'completed' ? '완료' : state.outcomes[s.id] === 'skipped' ? '건너뜀' : '진행 안 함'}
            </li>
          ))}
        </ul>
        <p className="totals">
          총 소요시간 {formatClock((state.actualWorkMs + state.actualRestMs) / 1000)} / 전체 시간 {formatClock(planned)}
        </p>
        <p>
          실제 운동 {formatClock(state.actualWorkMs / 1000)} · 실제 준비 {formatClock(state.actualRestMs / 1000)}
          <br />
          계획 {formatClock(sum.total)} (운동 {formatClock(sum.work)} · 준비 {formatClock(sum.rest)})
          <br />
          {endedAt && `종료 시각 ${new Date(endedAt).toLocaleString('ko-KR')}`}
        </p>
        <div className="actions">
          <button type="button" className="primary" onClick={async () => (unlockAudio(), navigate(`/session/${await createSession(plan)}`))}>
            다시 시작
          </button>
          <Link className="btn" to="/">
            홈
          </Link>
        </div>
      </section>
    </main>
  );
}
