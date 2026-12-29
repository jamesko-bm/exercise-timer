/*
 * 운영 빌드 전용 오프라인 캐시. 설치 시에는 앱 셸과 운동 목록만 받는다.
 * 썸네일과 모든 영상은 화면(src/data/download.ts)이 진행 막대를 보여 주며 MEDIA 캐시에 받는다.
 * MEDIA 는 버전이 바뀌어도 지우지 않는다.
 */
const VERSION = 'exercise-timer-v6';
const MEDIA = 'exercise-timer-media';

self.addEventListener('install', (event) => {
  event.waitUntil(
    (async () => {
      const cache = await caches.open(VERSION);
      const html = await (await fetch('/', { cache: 'reload' })).text();
      const shell = [...html.matchAll(/(?:src|href)="(\/[^"]+)"/g)].map((m) => m[1]);
      await cache.addAll(['/', '/assets/exercises/manifest.json', ...shell]);
      await self.skipWaiting();
    })(),
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      const media = await caches.open(MEDIA);
      for (const key of await caches.keys()) {
        if (key === VERSION || key === MEDIA) continue;
        const old = await caches.open(key);
        for (const request of await old.keys())
          if (/\/assets\/exercises\/[^/]+\//.test(new URL(request.url).pathname))
            await media.put(request, await old.match(request));
      }
      for (const key of await caches.keys()) if (key !== VERSION && key !== MEDIA) await caches.delete(key);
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
      const hit = await caches.match(request, { ignoreVary: true });
      if (hit) return hit;
      const fresh = await fetch(request);
      const store = url.pathname.startsWith('/assets/exercises/') ? await caches.open(MEDIA) : cache;
      if (fresh.ok) await store.put(request, fresh.clone());
      return fresh;
    })(),
  );
});
