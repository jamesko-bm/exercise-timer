// START.bat 이 호출: 빌드 후 http://127.0.0.1:4173 에서 실행하고 브라우저를 연다.
// 저장 데이터(IndexedDB)는 주소(포트 포함)별로 분리되므로 포트를 자동으로 바꾸지 않는다.
import { spawn, spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const url = 'http://127.0.0.1:4173';
const vite = join(root, 'node_modules', 'vite', 'bin', 'vite.js');
const open = () => spawn('cmd', ['/c', 'start', '', url], { detached: true, stdio: 'ignore' }).unref();

if (!existsSync(vite)) {
  console.error('의존성이 없습니다. 인터넷 연결 상태에서 이 폴더에서 "npm ci" 를 한 번 실행해 주세요.');
  process.exit(1);
}

const running = await fetch(url).then((r) => r.text(), () => null);
if (running !== null) {
  if (running.includes('<title>AI 운동 타이머</title>')) {
    console.log(`이미 실행 중입니다: ${url}`);
    open();
    process.exit(0);
  }
  console.error('4173 포트를 다른 프로그램이 사용 중입니다. 그 프로그램을 종료한 뒤 다시 실행해 주세요.');
  process.exit(1);
}

if (spawnSync(process.execPath, [vite, 'build'], { cwd: root, stdio: 'inherit' }).status !== 0) process.exit(1);
const server = spawn(process.execPath, [vite, 'preview', '--port', '4173', '--strictPort'], { cwd: root, stdio: 'inherit' });
server.on('exit', (code) => process.exit(code ?? 0));

for (let i = 0; i < 50; i++) {
  await new Promise((resolve) => setTimeout(resolve, 200));
  if (await fetch(url).then((r) => r.ok, () => false)) {
    console.log(`\n실행 주소: ${url}\n종료: 이 창에서 Ctrl+C 를 누르거나 창을 닫으세요.\n`);
    if (!process.argv.includes('--no-open')) open();
    break;
  }
}
