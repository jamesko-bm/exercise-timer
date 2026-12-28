import { type PointerEvent, type ReactNode, type RefObject, useCallback, useEffect, useRef, useState } from 'react';

/** 이 거리(px)만큼 끌 때마다 45도 회전 */
const STEP_PX = 50;

/**
 * 미리 렌더한 8방향 영상을 끌어서 바꾼다. video 요소는 하나를 유지하고 src 만 교체하며,
 * 교체 중에는 직전 화면을 canvas 로 덮어 깜박임을 막는다.
 */
export function useOrbit(videoRef: RefObject<HTMLVideoElement | null>, base: string | undefined, views: string[] | undefined) {
  const [view, setView] = useState(0);
  const [loaded, setLoaded] = useState<{ view: number; url: string } | null>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const cache = useRef(new Map<string, string>());
  const resume = useRef<{ time: number; playing: boolean } | null>(null);
  const drag = useRef<{ x: number; view: number; moved: boolean } | null>(null);
  const count = views ? views.length + 1 : 1;
  const enabled = count > 1;

  // 다른 운동으로 바뀌면 기본 시점부터
  useEffect(() => {
    setView(0);
    setLoaded(null);
    resume.current = null;
  }, [base]);

  useEffect(() => {
    const urls = cache.current;
    return () => urls.forEach((url) => URL.revokeObjectURL(url));
  }, []);

  const src = view === 0 ? base : loaded?.view === view ? loaded.url : undefined;
  const lastSrc = useRef(src);
  // 새 각도를 받는 동안에는 직전 영상을 계속 보여준다
  if (src) lastSrc.current = src;

  useEffect(() => {
    const remote = view === 0 ? undefined : views?.[view - 1];
    if (!remote) return;
    const cached = cache.current.get(remote);
    if (cached) return setLoaded({ view, url: cached });
    let cancelled = false;
    // 전체를 받아 둔다(Range 요청을 피해야 오프라인 캐시가 동작한다)
    fetch(remote)
      .then((response) => (response.ok ? response.blob() : Promise.reject(new Error(String(response.status)))))
      .then((blob) => {
        const url = cache.current.get(remote) ?? URL.createObjectURL(blob);
        cache.current.set(remote, url);
        if (!cancelled) setLoaded({ view, url });
      })
      .catch(() => {
        if (!cancelled) setView(0);
      });
    return () => {
      cancelled = true;
    };
  }, [view, views]);

  const shown = src ?? lastSrc.current;

  // src 가 바뀐 뒤 같은 재생 위치와 상태를 이어간다
  useEffect(() => {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    const state = resume.current;
    if (!video || !state) return;
    const hide = () => canvas && (canvas.hidden = true);
    const restore = () => {
      video.addEventListener('seeked', hide, { once: true });
      video.currentTime = Math.max(state.time, 0.001);
      if (state.playing) void video.play().catch(() => undefined);
    };
    video.addEventListener('loadedmetadata', restore, { once: true });
    return () => video.removeEventListener('loadedmetadata', restore);
  }, [shown, videoRef]);

  const show = useCallback(
    (next: number) => {
      const target = ((next % count) + count) % count;
      setView((current) => {
        if (target === current) return current;
        const video = videoRef.current;
        const canvas = canvasRef.current;
        if (video && video.readyState >= 2) {
          resume.current = { time: video.currentTime, playing: !video.paused };
          if (canvas) {
            canvas.width = video.videoWidth;
            canvas.height = video.videoHeight;
            canvas.getContext('2d')?.drawImage(video, 0, 0);
            canvas.hidden = false;
          }
        }
        return target;
      });
    },
    [count, videoRef],
  );

  const handlers = enabled
    ? {
        onPointerDown: (e: PointerEvent<HTMLElement>) => {
          const target = e.target as HTMLElement;
          // 기본 컨트롤(아래쪽 탐색 막대)은 끌기 대상에서 뺀다
          if (target instanceof HTMLVideoElement && target.controls && e.clientY > target.getBoundingClientRect().bottom - 70) return;
          if (target.closest('button')) return;
          drag.current = { x: e.clientX, view, moved: false };
          e.currentTarget.setPointerCapture(e.pointerId);
        },
        onPointerMove: (e: PointerEvent<HTMLElement>) => {
          const start = drag.current;
          if (!start) return;
          const steps = Math.round((e.clientX - start.x) / STEP_PX);
          if (steps !== 0) start.moved = true;
          // 오른쪽으로 끌면 몸의 앞면이 손을 따라 오른쪽으로 돈다
          if (start.moved) show(start.view - steps);
        },
        onPointerUp: () => {
          // click 이벤트가 끝난 뒤에 지운다
          setTimeout(() => (drag.current = null), 0);
        },
        onPointerCancel: () => (drag.current = null),
        onClickCapture: (e: { preventDefault: () => void }) => {
          if (drag.current?.moved) e.preventDefault();
        },
      }
    : {};

  return { src: shown, view, enabled, canvasRef, handlers, rotate: (delta: number) => show(view + delta) };
}

export function OrbitFrame({ orbit, hidden, children }: { orbit: ReturnType<typeof useOrbit>; hidden?: boolean; children: ReactNode }) {
  return (
    <div className="orbit" hidden={hidden}>
      <div className={orbit.enabled ? 'orbit-area draggable' : 'orbit-area'} data-testid="orbit-area" data-view={orbit.view} {...orbit.handlers}>
        {children}
        <canvas ref={orbit.canvasRef} className="orbit-hold" aria-hidden="true" hidden />
      </div>
      {orbit.enabled && (
        <p className="orbit-bar">
          <button type="button" aria-label="왼쪽으로 회전" onClick={() => orbit.rotate(-1)}>
            ⟲
          </button>
          <span>
            끌어서 회전 · {orbit.view * 45}°
          </span>
          <button type="button" aria-label="오른쪽으로 회전" onClick={() => orbit.rotate(1)}>
            ⟳
          </button>
        </p>
      )}
    </div>
  );
}
