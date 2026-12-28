/* 운영 빌드 전용 오프라인 캐시. 설치 시 앱 셸과 manifest 의 영상 전부를 받는다. */
const VERSION = 'exercise-timer-v3';

self.addEventListener('install', (event) => {
  event.waitUntil(
    (async () => {
      const cache = await caches.open(VERSION);
      const html = await (await fetch('/', { cache: 'reload' })).text();
      const shell = [...html.matchAll(/(?:src|href)="(\/[^"]+)"/g)].map((m) => m[1]);
      const manifest = await (await fetch('/assets/exercises/manifest.json', { cache: 'reload' })).json();
      const media = manifest.exercises.flatMap((e) => [
        `/assets/exercises/${e.media.videoPath}?v=${e.media.assetVersion}`,
        `/assets/exercises/${e.media.posterPath}?v=${e.media.assetVersion}`,
        ...(e.media.views ?? []).map((v) => `/assets/exercises/${v.path}?v=${v.checksum.slice(0, 12)}`),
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
