import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { CACHE_NAME, downloadMissing, type DownloadState } from '../../src/data/download';

function fakeCache(initial: string[]) {
  const keys = new Set(initial);
  return {
    keys: async () => [...keys].map((url) => ({ url })) as unknown as Request[],
    match: async (url: RequestInfo | URL) => (keys.has(String(url)) ? new Response() : undefined),
    put: async (url: RequestInfo | URL) => void keys.add(String(url)),
    delete: async (r: RequestInfo | URL) => keys.delete((r as Request).url),
  };
}

const run = async (initial: string[], urls: string[], broken: string[] = []) => {
  const states: DownloadState[] = [];
  await downloadMissing(urls, fakeCache(initial), (s) => states.push(s), async (url) =>
    new Response('', { status: broken.includes(url) ? 404 : 200 }),
  );
  return states;
};

describe('오프라인 다운로드', () => {
  it('캐시 이름이 서비스 워커와 같다', () => {
    expect(readFileSync('public/sw.js', 'utf8')).toContain(`const MEDIA = '${CACHE_NAME}';`);
  });

  it('최초에는 전부, 업데이트에는 없는 것만 받고 실패를 센다', async () => {
    const first = await run([], ['/a/poster.webp', '/b/poster.webp']);
    expect(first.at(-1)).toEqual({ update: false, done: 2, total: 2, failed: 0 });
    const update = await run(['/a/poster.webp'], ['/a/poster.webp', '/b/poster.webp', '/c/poster.webp'], ['/c/poster.webp']);
    expect(update.at(-1)).toEqual({ update: true, done: 2, total: 2, failed: 1 });
  });

  it('주소가 바뀐 옛 파일은 지우고, 목록이 비면 지우지 않는다', async () => {
    const cache = fakeCache(['/a/poster.webp?v=1']);
    await downloadMissing([], cache, () => {});
    expect(await cache.keys()).toHaveLength(1);
    await downloadMissing(['/a/poster.webp?v=2'], cache, () => {}, async () => new Response(''));
    expect((await cache.keys()).map((r) => r.url)).toEqual(['/a/poster.webp?v=2']);
  });

  it('받을 것이 없으면 아무것도 알리지 않는다', async () => {
    expect(await run(['/a/poster.webp'], ['/a/poster.webp'])).toEqual([]);
  });
});
