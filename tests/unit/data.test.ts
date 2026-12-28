import { applyOrder } from '../../src/core/order';
import 'fake-indexeddb/auto';
import { readFileSync } from 'node:fs';
import { beforeEach, describe, expect, it } from 'vitest';
import { formatClock, move, totals, validateRoutine } from '../../src/core/routine';
import { exportBackup, findConflicts, importBackup, parseBackup } from '../../src/data/backup';
import { parseManifest, removeCustomExercise } from '../../src/data/catalog';
import { AppDb } from '../../src/data/db';
import { blankRoutine, deleteRoutine, duplicateRoutine, listRoutines, SAMPLE_STEPS, saveRoutine, saveSession, seedOnce } from '../../src/data/repository';
import { DEFAULT_SETTINGS } from '../../src/data/settings';
import { initialState } from '../../src/core/timer/machine';

let db: AppDb;
let counter = 0;
beforeEach(() => {
  db = new AppDb(`test-${++counter}`);
});

const valid = () => ({ ...blankRoutine(), name: '하체', steps: [{ id: 'x', exerciseId: 'leg-extension', workSec: 30, restSec: 0 }] });
const known = new Set(['leg-extension', 'chest-press', 'lat-pulldown']);

describe('루틴 계산·검증', () => {
  it('샘플 합계 90/20/110', () => expect(totals(SAMPLE_STEPS)).toEqual({ work: 90, rest: 20, total: 110 }));
  it('분:초 표시', () => expect([formatClock(18), formatClock(3600)]).toEqual(['00:18', '60:00']));
  it('순서를 바꾸면 운동과 준비이 함께 이동', () => {
    expect(move(SAMPLE_STEPS, 2, 0).map((s) => [s.exerciseId, s.restSec])).toEqual([
      ['lat-pulldown', 0],
      ['leg-extension', 10],
      ['chest-press', 10],
    ]);
  });
  it('유효한 루틴은 오류 없음', () => expect(validateRoutine(valid(), known, [])).toEqual([]));
  it.each([
    ['빈 이름', { name: '   ' }],
    ['81자', { name: 'a'.repeat(81) }],
    ['운동 없음', { steps: [] }],
    ['운동 0초', { steps: [{ id: 'x', exerciseId: 'leg-extension', workSec: 0, restSec: 0 }] }],
    ['운동 3601초', { steps: [{ id: 'x', exerciseId: 'leg-extension', workSec: 3601, restSec: 0 }] }],
    ['소수 초', { steps: [{ id: 'x', exerciseId: 'leg-extension', workSec: 1.5, restSec: 0 }] }],
    ['음수 준비', { steps: [{ id: 'x', exerciseId: 'leg-extension', workSec: 1, restSec: -1 }] }],
    ['빈 입력', { steps: [{ id: 'x', exerciseId: 'leg-extension', workSec: NaN, restSec: 0 }] }],
    ['없는 종목', { steps: [{ id: 'x', exerciseId: 'nope', workSec: 1, restSec: 0 }] }],
  ])('%s 거부', (_, change) => expect(validateRoutine({ ...valid(), ...change }, known, []).length).toBeGreaterThan(0));
  it('중복 이름 거부', () => expect(validateRoutine(valid(), known, [valid()])).toHaveLength(1));
});

describe('저장소', () => {
  it('seed 는 한 번만, 삭제한 샘플은 되살리지 않는다', async () => {
    await Promise.all([seedOnce(db), seedOnce(db)]);
    const [sample] = (await listRoutines(db)).routines;
    expect(sample!.steps).toHaveLength(3);
    await deleteRoutine(sample!.id, db);
    await seedOnce(db);
    expect((await listRoutines(db)).routines).toHaveLength(0);
  });
  it('저장·수정·복제', async () => {
    const saved = await saveRoutine(valid(), db);
    await saveRoutine({ ...saved, name: '수정됨' }, db);
    const copy = await duplicateRoutine({ ...saved, name: '수정됨' }, db);
    expect(copy.name).toBe('수정됨 복사본');
    expect(copy.steps[0]!.id).not.toBe('x');
    expect((await listRoutines(db)).routines).toHaveLength(2);
  });
  it('손상된 데이터는 지우지 않고 제외', async () => {
    await db.routines.add({ ...valid(), steps: [] });
    expect(await listRoutines(db)).toMatchObject({ routines: [], invalid: 1 });
    expect(await db.routines.count()).toBe(1);
  });
  it('오래된 revision 은 세션을 덮어쓰지 않는다', async () => {
    const base = { id: 's', plan: { routineId: 'r', name: 'n', steps: [] }, state: initialState, startedAt: '', updatedAt: '', endedAt: null };
    await saveSession({ ...base, revision: 5, updatedAt: 'new' }, db);
    await saveSession({ ...base, revision: 4, updatedAt: 'old' }, db);
    expect((await db.sessions.get('s'))!.updatedAt).toBe('new');
  });
  it('사용 중인 업로드 운동은 삭제하지 않는다', async () => {
    await db.exercises.add({ id: 'custom-1', nameKo: 'x', durationSec: 1, createdAt: '', updatedAt: '' });
    await saveRoutine({ ...valid(), steps: [{ id: 'x', exerciseId: 'custom-1', workSec: 1, restSec: 0 }] }, db);
    expect(await removeCustomExercise('custom-1', db)).toEqual(['하체']);
    expect(await db.exercises.count()).toBe(1);
  });
});

describe('백업', () => {
  it('내보내고 다시 가져오기, 충돌 감지', async () => {
    await saveRoutine(valid(), db);
    const backup = parseBackup(JSON.stringify(await exportBackup(DEFAULT_SETTINGS, db)));
    expect(await findConflicts(backup, db)).toEqual(['하체']);
    const other = new AppDb('other');
    await importBackup(backup, other);
    expect((await listRoutines(other)).routines).toHaveLength(1);
  });
  it('중간에 실패하면 전부 되돌린다', async () => {
    const backup = {
      app: 'exercise-timer' as const,
      schemaVersion: 1 as const,
      exportedAt: '',
      routines: [valid()],
      exercises: [{ id: undefined as unknown as string, nameKo: 'x', durationSec: null, createdAt: '', updatedAt: '' }],
      settings: DEFAULT_SETTINGS,
    };
    await expect(importBackup(backup, db)).rejects.toThrow();
    expect(await db.routines.count()).toBe(0);
  });
  it.each([
    ['JSON 아님', '{'],
    ['다른 형식', '{"a":1}'],
    ['미지원 버전', '{"app":"exercise-timer","schemaVersion":2,"exportedAt":"","routines":[],"exercises":[],"settings":{}}'],
    ['허용되지 않는 필드(URL)', JSON.stringify({ app: 'exercise-timer', schemaVersion: 1, exportedAt: '', routines: [], exercises: [{ id: 'custom-1', nameKo: 'a', durationSec: null, createdAt: '', updatedAt: '', videoUrl: 'http://x' }], settings: DEFAULT_SETTINGS })],
  ])('%s 거부', (_, text) => expect(() => parseBackup(text)).toThrow());
});

describe('manifest', () => {
  const manifest = () => JSON.parse(readFileSync('public/assets/exercises/manifest.json', 'utf8'));
  it('실제 manifest 를 읽는다(처음 7종의 순서는 고정, id 는 중복 없음)', () => {
    const ids = parseManifest(manifest()).map((e) => e.id);
    expect(ids.slice(0, 7)).toEqual(['leg-extension', 'chest-press', 'lat-pulldown', 'squat', 'bench-press', 'pull-up', 'running']);
    expect(new Set(ids).size).toBe(ids.length);
  });
  it('경로 순회·외부 URL 거부', () => {
    for (const path of ['../secret.mp4', 'http://x/a.mp4', '/etc/a.mp4']) {
      const data = manifest();
      data.exercises[0].media.videoPath = path;
      expect(() => parseManifest(data)).toThrow();
    }
  });
});

describe('표시 순서', () => {
  const items = [{ id: 'a' }, { id: 'b' }, { id: 'c' }];
  it('저장한 순서를 적용하고 새 항목은 지정한 쪽에 둔다', () => {
    expect(applyOrder(items, ['c', 'a'], 'last').map((i) => i.id)).toEqual(['c', 'a', 'b']);
    expect(applyOrder(items, ['c', 'a'], 'first').map((i) => i.id)).toEqual(['b', 'c', 'a']);
    expect(applyOrder(items, [], 'first').map((i) => i.id)).toEqual(['a', 'b', 'c']);
  });
});
