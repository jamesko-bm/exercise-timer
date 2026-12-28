// manifest 와 실제 파일의 일치(경로, 해시, 디코딩, 코덱, 길이)를 검사
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const assets = join(root, 'public', 'assets', 'exercises');
const { exercises } = JSON.parse(readFileSync(join(assets, 'manifest.json'), 'utf8'));
const errors = [];
const sha256 = (path) => createHash('sha256').update(readFileSync(path)).digest('hex');
const safe = /^[a-z0-9-]+\/[a-z0-9-]+\.(mp4|webp)$/;

if (new Set(exercises.map((e) => e.id)).size !== exercises.length) errors.push('중복 id');
for (const { id, media } of exercises) {
  for (const [path, checksum] of [[media.videoPath, media.checksum], [media.posterPath, media.posterChecksum]]) {
    if (!safe.test(path)) errors.push(`${id}: 허용되지 않는 경로 ${path}`);
    else if (!existsSync(join(assets, path))) errors.push(`${id}: 파일 없음 ${path}`);
    else if (sha256(join(assets, path)) !== checksum) errors.push(`${id}: 해시 불일치 ${path}`);
  }
  if (media.codec !== 'h264' || media.pixelFormat !== 'yuv420p') errors.push(`${id}: 코덱 ${media.codec}/${media.pixelFormat}`);
  if (media.frameCount !== 120 || Math.abs(media.durationSec - 4) > 0.05) errors.push(`${id}: 길이 ${media.frameCount}f ${media.durationSec}s`);
  try {
    execFileSync('ffmpeg', ['-v', 'error', '-xerror', '-i', join(assets, media.videoPath), '-f', 'null', '-']);
  } catch {
    errors.push(`${id}: 디코딩 실패`);
  }
  if (media.views?.length !== 7) errors.push(`${id}: 회전 시점 7개 필요`);
  for (const view of media.views ?? []) {
    const path = join(assets, view.path);
    if (!safe.test(view.path) || !existsSync(path)) errors.push(`${id}: 시점 파일 없음 ${view.path}`);
    else if (sha256(path) !== view.checksum) errors.push(`${id}: 해시 불일치 ${view.path}`);
    else {
      try {
        execFileSync('ffmpeg', ['-v', 'error', '-xerror', '-i', path, '-f', 'null', '-']);
      } catch {
        errors.push(`${id}: 디코딩 실패 ${view.path}`);
      }
    }
  }
  for (const file of [`blender/scenes/${id}.blend`, `blender/qa/${id}.json`]) {
    if (!existsSync(join(root, file))) errors.push(`${id}: 원본/검수 파일 없음 ${file}`);
  }
}
if (errors.length) {
  console.error(errors.join('\n'));
  process.exit(1);
}
console.log(`에셋 검증 통과: ${exercises.length}종`);
