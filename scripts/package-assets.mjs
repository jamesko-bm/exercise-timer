// PNG 프레임 → loop.mp4, poster.webp, metadata.json, manifest.json
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const outRoot = join(root, 'public', 'assets', 'exercises');
const source = JSON.parse(readFileSync(join(root, 'scripts', 'exercises.source.json'), 'utf8'));
const sha256 = (path) => createHash('sha256').update(readFileSync(path)).digest('hex');
const run = (cmd, args) => execFileSync(cmd, args, { encoding: 'utf8' });

const manifest = { schemaVersion: 1, exercises: [] };
for (const exercise of source) {
  const { id } = exercise;
  const frames = join(root, 'blender', 'renders', id, 'frames');
  const count = existsSync(frames) ? readdirSync(frames).filter((f) => f.endsWith('.png')).length : 0;
  // 추가 동작은 묶음별로 렌더하므로, 8개 시점이 다 끝나지 않은 것은 건너뛴다
  if (exercise.lite) {
    const done = ['frames', ...[1, 2, 3, 4, 5, 6, 7].map((k) => `frames_v${k}`)].every((name) => {
      const path = join(root, 'blender', 'renders', id, name);
      return existsSync(path) && readdirSync(path).filter((f) => f.endsWith('.png')).length === 120;
    });
    if (!done) {
      console.log(id, '렌더 미완료 - 건너뜀');
      continue;
    }
  }
  if (count !== 120) throw new Error(`${id}: 프레임 120개가 필요합니다(현재 ${count})`);
  const qa = JSON.parse(readFileSync(join(root, 'blender', 'qa', `${id}.json`), 'utf8'));
  const dir = join(outRoot, id);
  mkdirSync(dir, { recursive: true });
  // 배포 용량 한도(100MB) 때문에 나중에 추가한 동작은 더 압축한다
  const [mainCrf, viewCrf] = exercise.lite ? ['25', '27'] : ['20', '22'];
  const video = join(dir, 'loop.mp4');
  const poster = join(dir, 'poster.webp');
  run('ffmpeg', ['-loglevel', 'error', '-y', '-framerate', '30', '-start_number', '1', '-i', join(frames, '%04d.png'),
    '-c:v', 'libx264', '-crf', mainCrf, '-preset', 'slow', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-an', video]);
  run('ffmpeg', ['-loglevel', 'error', '-y', '-i', join(frames, '0046.png'), '-c:v', 'libwebp', '-quality', '85', poster]);
  // 45도 간격 회전 시점 7개
  const views = [1, 2, 3, 4, 5, 6, 7].map((k) => {
    const source = join(root, 'blender', 'renders', id, `frames_v${k}`);
    const found = existsSync(source) ? readdirSync(source).filter((f) => f.endsWith('.png')).length : 0;
    if (found !== 120) throw new Error(`${id}: 시점 ${k} 프레임 120개가 필요합니다(현재 ${found})`);
    const out = join(dir, `view-${k}.mp4`);
    run('ffmpeg', ['-loglevel', 'error', '-y', '-framerate', '30', '-start_number', '1', '-i', join(source, '%04d.png'),
      '-c:v', 'libx264', '-crf', viewCrf, '-preset', 'slow', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-an', out]);
    return { path: `${id}/view-${k}.mp4`, checksum: sha256(out), bytes: statSync(out).size };
  });
  const stream = JSON.parse(run('ffprobe', ['-v', 'error', '-select_streams', 'v:0', '-count_frames', '-show_entries',
    'stream=codec_name,pix_fmt,width,height,nb_read_frames:format=duration', '-of', 'json', video]));
  const info = stream.streams[0];
  const metadata = {
    ...exercise,
    lite: undefined,
    status: 'ready',
    media: {
      videoPath: `${id}/loop.mp4`,
      posterPath: `${id}/poster.webp`,
      durationSec: Number(stream.format.duration),
      fps: 30,
      frameCount: Number(info.nb_read_frames),
      width: info.width,
      height: info.height,
      codec: info.codec_name,
      pixelFormat: info.pix_fmt,
      bytes: statSync(video).size,
      checksum: sha256(video),
      posterChecksum: sha256(poster),
      assetVersion: sha256(video).slice(0, 12),
      views,
    },
    animation: {
      loopDurationSec: 4,
      phaseDefinitions: [{ name: 'shorten', frames: [1, 61] }, { name: 'return', frames: [61, 120] }],
      muscleVisualizationVersion: 1,
      visualization: 'relative-muscle-shortening-illustration',
      accuracyNoteKo: '관절과 목표 근육의 상대 길이 변화를 표현한 교육용 근사 모델입니다. 실제 근활성·힘·EMG 측정이 아닙니다.',
    },
    source: {
      type: 'licensed',
      creator: 'BodyParts3D, © The Database Center for Life Science',
      license: 'CC BY 4.0',
      licenseUrl: 'https://creativecommons.org/licenses/by/4.0/',
      sourceUrl: 'https://dbarchive.biosciencedbc.jp/en/bodyparts3d/download.html',
      notes: `인체 메시를 리깅·변형하고 광배근·복직근 근사 형상, 피부 재질, 기구, 애니메이션을 project 가 추가. Blender ${qa.blenderVersion}. 원본 blender/scenes/${id}.blend`,
    },
    renderedAt: statSync(join(frames, '0120.png')).mtime.toISOString(),
  };
  writeFileSync(join(dir, 'metadata.json'), `${JSON.stringify(metadata, null, 2)}\n`);
  manifest.exercises.push(metadata);
  console.log(id, `${metadata.media.bytes} bytes`, `${metadata.media.durationSec}s`, `${metadata.media.frameCount}f`);
}
writeFileSync(join(outRoot, 'manifest.json'), `${JSON.stringify(manifest, null, 2)}\n`);
