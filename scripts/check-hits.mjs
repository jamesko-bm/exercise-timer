// 새 장면의 몸-기구 겹침이 이전(git HEAD)보다 늘었으면 종료 코드 1
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';

const id = process.argv[2];
const count = (qa) => Object.fromEntries(Object.entries(qa.unintendedIntersections).map(([k, v]) => [k, Math.max(0, ...Object.values(v))]));
const now = count(JSON.parse(readFileSync(`blender/qa/${id}.json`, 'utf8')));
let before = {};
try {
  before = count(JSON.parse(execFileSync('git', ['show', `HEAD:blender/qa/${id}.json`], { encoding: 'utf8' })));
} catch {
  // HEAD 에 없는 새 동작은 겹침 0 을 기준으로 한다
}
const worse = Object.entries(now).filter(([k, v]) => v > (before[k] ?? 0) * 1.2 + 10);
if (worse.length) {
  console.log(id, 'new intersections', JSON.stringify(worse), 'before', JSON.stringify(before));
  process.exit(1);
}
