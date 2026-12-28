/*
 * 운영 빌드 전용 오프라인 캐시. 설치 시에는 앱 셸, 모든 썸네일, 샘플 프로그램의 영상만 받고
 * 나머지 영상은 처음 볼 때 저장한다(동작이 늘어 전부 받으면 100MB 가까이 된다).
 */
const VERSION = 'exercise-timer-v4';
const SAMPLE_IDS = ['leg-extension', 'chest-press', 'lat-pulldown'];

self.addEventListener('install', (event) => {
  event.waitUntil(
    (async () => {
      const cache = await caches.open(VERSION);
      const html = await (await fetch('/', { cache: 'reload' })).text();
      const shell = [...html.matchAll(/(?:src|href)="(\/[^"]+)"/g)].map((m) => m[1]);
      const manifest = await (await fetch('/assets/exercises/manifest.json', { cache: 'reload' })).json();
      const media = manifest.exercises.flatMap((e) => [
        `/assets/exercises/${e.media.posterPath}?v=${e.media.assetVersion}`,
        ...(SAMPLE_IDS.includes(e.id)
          ? [
              `/assets/exercises/${e.media.videoPath}?v=${e.media.assetVersion}`,
              ...(e.media.views ?? []).map((v) => `/assets/exercises/${v.path}?v=${v.checksum.slice(0, 12)}`),
            ]
          : []),
      ]);
      await cache.addAll(['/', '/assets/exercises/manifest.json', ...shell, ...media]);
      await self.skipWaiting();
    })(),
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      for (const key of await caches.keys()) if (key !== VERSION) await caches.delete(key);
      await self.clients.claim();
    })(),
  );
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);
  // Range 요청(<video> 직접 재생)은 네트워크에 맡긴다. 실행 화면은 fetch 로 전체를 받는다.
  if (request.method !== 'GET' || url.origin !== location.origin || request.headers.has('range')) return;
  event.respondWith(
    (async () => {
      const cache = await caches.open(VERSION);
      const fallback = () => cache.match(request.mode === 'navigate' ? '/' : request, { ignoreVary: true });
      if (request.mode === 'navigate' || url.pathname.endsWith('manifest.json')) {
        try {
          const fresh = await fetch(request);
          if (fresh.ok) await cache.put(request.mode === 'navigate' ? '/' : request, fresh.clone());
          return fresh;
        } catch {
          return (await fallback()) ?? Response.error();
        }
      }
      const hit = await cache.match(request, { ignoreVary: true });
      if (hit) return hit;
      const fresh = await fetch(request);
      if (fresh.ok) await cache.put(request, fresh.clone());
      return fresh;
    })(),
  );
});
