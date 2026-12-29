import { useEffect, useState } from 'react';
import { CACHE_NAME, downloadMissing, offlineUrls, type DownloadState } from '../data/download';
import type { ExerciseInfo } from '../types';

/** 운영 빌드에서 오프라인용 파일을 받으며 진행 막대를 보여 준다. */
export function DownloadStatus({ exercises }: { exercises: ExerciseInfo[] }) {
  const [state, setState] = useState<DownloadState | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!import.meta.env.PROD || !('serviceWorker' in navigator) || !('caches' in window)) return;
    let live = true;
    let hide: number | undefined;
    void (async () => {
      await navigator.serviceWorker.ready;
      // 저장 공간이 부족해도 브라우저가 영상을 임의로 지우지 않도록 요청한다(거절돼도 그대로 동작).
      void navigator.storage?.persist?.().catch(() => false);
      const cache = await caches.open(CACHE_NAME);
      await downloadMissing(
        offlineUrls(exercises),
        cache,
        (next) => {
          if (!live) return;
          setState(next);
          if (next.done === next.total && next.failed === 0) hide = window.setTimeout(() => setState(null), 2500);
        },
        // 이전 버전이 다른 캐시에 받아 둔 파일은 다시 받지 않고 옮긴다.
        async (url) => (await caches.match(url, { ignoreVary: true })) ?? fetch(url),
      );
    })();
    return () => {
      live = false;
      window.clearTimeout(hide);
    };
  }, [exercises, attempt]);

  if (!state) return null;
  const finished = state.done === state.total;
  const percent = Math.floor((state.done / state.total) * 100);
  const what = state.update ? '운동 목록 업데이트' : '운동 자료';
  const text = !finished ? `${what} 받는 중…` : state.failed ? `${what} ${state.failed}개를 받지 못했습니다` : `${what} 받기 완료`;
  return (
    <div className="download" role="status">
      <span>
        {text} {state.done}/{state.total} ({percent}%)
      </span>
      <progress aria-label={`${what} 다운로드`} max={state.total} value={state.done} />
      {finished && state.failed > 0 && (
        <button type="button" onClick={() => setAttempt((n) => n + 1)}>
          다시 시도
        </button>
      )}
    </div>
  );
}
