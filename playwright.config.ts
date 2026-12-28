import { defineConfig } from '@playwright/test';

// 설치된 Chrome 사용(H.264 재생 필요, 브라우저 추가 다운로드 없음). 운영 빌드를 대상으로 한다.
export default defineConfig({
  testDir: 'tests/e2e',
  timeout: 180_000,
  workers: 1,
  reporter: 'list',
  use: { channel: 'chrome', baseURL: 'http://127.0.0.1:4174', viewport: { width: 1440, height: 900 }, serviceWorkers: 'block', actionTimeout: 20_000 },
  webServer: {
    command: 'npm run build && npx vite preview --port 4174 --strictPort',
    url: 'http://127.0.0.1:4174',
    reuseExistingServer: false,
    timeout: 120_000,
  },
});
