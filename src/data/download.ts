import type { ExerciseInfo } from '../types';

/**
 * 썸네일·영상 저장소. 앱 셸 캐시와 따로 두어 앱이 업데이트돼도 지우지 않는다.
 * public/sw.js 의 MEDIA 와 같아야 한다(단위 테스트가 확인).
 */
export const CACHE_NAME = 'exercise-timer-media';

/** 기본 동작의 썸네일과 모든 영상. 직접 등록한 영상(Blob)은 이미 기기에 있다. */
export function offlineUrls(exercises: ExerciseInfo[]): string[] {
  return exercises.flatMap((e) => [e.poster, e.video, ...(e.views ?? [])].filter((u): u is string => typeof u === 'string'));
}

export interface DownloadState {
  update: boolean; // 이미 받은 자료가 있으면 업데이트, 없으면 최초 다운로드
  done: number;
  total: number;
  failed: number;
}

type Store = Pick<Cache, 'match' | 'put' | 'keys' | 'delete'>;

/** 저장소에 없는 파일만 받는다. 받을 것이 없으면 report 를 부르지 않는다. */
export async function downloadMissing(
  urls: string[],
  cache: Store,
  report: (state: DownloadState) => void,
  fetcher: (url: string) => Promise<Response> = (url) => fetch(url),
): Promise<void> {
  // 목록을 읽지 못해 비어 있을 때는 아무것도 지우지 않는다.
  if (urls.length === 0) return;
  // 다시 렌더해 주소(?v=)가 바뀐 옛 파일은 지운다.
  const wanted = new Set(urls);
  for (const request of await cache.keys()) {
    const { pathname, search } = new URL(request.url, 'http://local');
    if (!wanted.has(pathname + search)) await cache.delete(request);
  }
  const missing: string[] = [];
  for (const url of urls) if (!(await cache.match(url, { ignoreVary: true }))) missing.push(url);
  if (missing.length === 0) return;
  const update = (await cache.keys()).some((r) => r.url.includes('/poster.webp'));
  const state: DownloadState = { update, done: 0, total: missing.length, failed: 0 };
  report({ ...state });
  const queue = [...missing];
  const worker = async () => {
    for (let url = queue.shift(); url !== undefined; url = queue.shift()) {
      try {
        const response = await fetcher(url);
        if (!response.ok) throw new Error(String(response.status));
        await cache.put(url, response);
      } catch {
        state.failed += 1;
      }
      state.done += 1;
      report({ ...state });
    }
  };
  await Promise.all([worker(), worker(), worker(), worker()]);
}
