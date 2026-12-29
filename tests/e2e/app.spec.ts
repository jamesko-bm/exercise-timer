import { expect, type Locator, type Page, test } from '@playwright/test';

const errors: string[] = [];
test.beforeEach(({ page }) => {
  errors.length = 0;
  page.on('pageerror', (e) => errors.push(e.message));
});
test.afterEach(() => expect(errors).toEqual([]));

const video = (page: Page) => page.getByTestId('work-video');
const videoState = (page: Page) =>
  video(page).evaluate((v: HTMLVideoElement) => ({ paused: v.paused, time: v.currentTime, width: v.videoWidth, duration: v.duration }));

/** 시·분·초 다이얼을 열어 값을 맞춘다. */
async function setTime(page: Page, label: string, total: number) {
  await page.getByRole('button', { name: label, exact: true }).click();
  const parts: [string, number][] = [['분', Math.floor(total / 60)], ['초', total % 60]];
  for (const [name, value] of parts) {
    const wheel = page.getByRole('spinbutton', { name, exact: true });
    await wheel.press('Home');
    for (const digit of String(value)) await wheel.press(digit);
    await expect(wheel).toHaveAttribute('aria-valuenow', String(value));
  }
  await page.getByRole('button', { name: '확인', exact: true }).click();
}

async function createRoutine(page: Page, name: string, specs: [string, number, number][]) {
  await page.goto('/admin/routines/new');
  await page.getByLabel('프로그램명').fill(name);
  for (const [i, [exercise, work, rest]] of specs.entries()) {
    await page.getByRole('button', { name: `${exercise} 추가`, exact: true }).click();
    await setTime(page, `${i + 1}번 운동 시간`, work);
    if (rest) {
      await page.getByRole('button', { name: `${i + 1}번 준비 삽입` }).click();
      await setTime(page, `${i + 1}번 준비 시간`, rest);
    }
  }
}

async function start(page: Page) {
  await page.getByRole('button', { name: '운동 시작' }).click();
  await page.getByRole('button', { name: '시작', exact: true }).click();
  await expect(page.getByTestId('phase')).toHaveText('남은 시간');
}

test('seed 샘플 합계와 영상 썸네일', async ({ page }) => {
  await page.goto('/');
  const item = page.getByRole('button', { name: /1\. 기구 운동 샘플/ });
  await expect(page.getByText('운동 90초 · 준비 20초 · 전체 110초')).toBeHidden();
  await item.click();
  await expect(page.getByText('운동 90초 · 준비 20초 · 전체 110초')).toBeVisible();
  await expect(page.getByRole('img', { name: '레그 익스텐션 대표 화면' })).toBeVisible();
  await item.click();
  await expect(page.getByText('운동 90초 · 준비 20초 · 전체 110초')).toBeHidden();
  // 운동 시작 화면은 없고 첫 화면이 운동 프로그램 목록이다
  await expect(page).toHaveURL(/\/admin\/routines$/);
  await expect(page.getByRole('navigation', { name: '주 메뉴' }).getByRole('link', { name: '운동 시작' })).toHaveCount(0);
});

test('설계: 추가·시간·순서·저장·새로고침·복제·삭제', async ({ page }) => {
  await createRoutine(page, '내 루틴', [['레그 익스텐션', 40, 15], ['랫 풀다운', 20, 0]]);
  await expect(page.getByTestId('totals')).toContainText('운동 60초 · 준비 15초 · 전체 75초');
  await page.getByRole('button', { name: '2번 위로' }).click();
  await page.getByRole('button', { name: '저장', exact: true }).click();
  await expect(page.getByText('저장했습니다.')).toBeVisible();
  await page.reload();
  const steps = page.getByTestId('step');
  await expect(steps).toHaveCount(2);
  await expect(steps.nth(0)).toContainText('랫 풀다운');
  // 준비은 운동과 함께 이동
  await expect(page.getByLabel('2번 준비 시간', { exact: true })).toHaveText('00:00:15');

  // 미저장 이탈 경고
  await page.getByLabel('프로그램명').fill('바뀐 이름');
  await page.getByRole('link', { name: '운동 목록' }).click();
  await page.getByRole('button', { name: '계속 편집' }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(page.getByLabel('프로그램명')).toHaveValue('바뀐 이름');
  // 운동 시간 0초는 다이얼에서 확인할 수 없다
  await page.getByRole('button', { name: '1번 운동 시간', exact: true }).click();
  await page.getByRole('spinbutton', { name: '분', exact: true }).press('Home');
  await page.getByRole('spinbutton', { name: '초', exact: true }).press('Home');
  await expect(page.getByRole('button', { name: '확인', exact: true })).toBeDisabled();
  await page.getByRole('dialog').getByRole('button', { name: '취소' }).click();
  await page.getByRole('button', { name: '취소' }).click();
  await page.getByRole('button', { name: '저장하지 않고 나가기' }).click();

  const row = page.getByRole('listitem').filter({ hasText: '내 루틴' });
  await row.getByRole('button', { name: '복제' }).click();
  await expect(page.getByText('내 루틴 복사본')).toBeVisible();
  await page.getByRole('listitem').filter({ hasText: '내 루틴 복사본' }).getByRole('button', { name: '삭제' }).click();
  await page.getByRole('button', { name: '삭제 확인' }).click();
  await expect(page.getByText('내 루틴 복사본')).toHaveCount(0);
});

test('시간 다이얼: 밀기·휠·위아래 숫자·취소', async ({ page }) => {
  await createRoutine(page, '다이얼', [['레그 익스텐션', 30, 0]]);
  const time = page.getByRole('button', { name: '1번 운동 시간', exact: true });
  await time.click();
  const seconds = page.getByRole('spinbutton', { name: '초', exact: true });
  const minutes = page.getByRole('spinbutton', { name: '분', exact: true });
  const box = (await seconds.boundingBox())!;
  const x = box.x + box.width / 2;
  // 위로 두 칸 밀면 +2 (손을 멈췄다 떼어 더 돌지 않게 한다)
  await page.mouse.move(x, box.y + 140);
  await page.mouse.down();
  await page.mouse.move(x, box.y + 28, { steps: 8 });
  await page.waitForTimeout(150);
  await page.mouse.up();
  await expect(seconds).toHaveAttribute('aria-valuenow', '32');
  await page.mouse.click(x, box.y + 20); // 위 숫자
  await expect(seconds).toHaveAttribute('aria-valuenow', '31');
  await minutes.hover();
  await page.mouse.wheel(0, 100);
  await expect(minutes).toHaveAttribute('aria-valuenow', '1');
  await page.getByRole('button', { name: '확인', exact: true }).click();
  await expect(time).toHaveText('00:01:31');
  await time.click();
  await seconds.press('ArrowUp');
  await page.getByRole('dialog').getByRole('button', { name: '취소' }).click();
  await expect(time).toHaveText('00:01:31');
});

test('진행 중 +/- 로 운동·준비 시간을 바꾼다', async ({ page }) => {
  await createRoutine(page, '조정', [['레그 익스텐션', 40, 30]]);
  await start(page);
  await page.getByRole('button', { name: '일시정지' }).click();
  const time = page.getByTestId('time');
  const before = Number(await time.textContent());
  await page.getByRole('button', { name: '남은 시간 5초 늘리기' }).click();
  await expect(time).toHaveText(String(before + 5));
  await expect(page.getByTestId('elapsed')).toContainText('전체 시간 01:15');
  await page.getByRole('button', { name: '남은 시간 5초 줄이기' }).click();
  await page.getByRole('button', { name: '남은 시간 5초 줄이기' }).click();
  await expect(time).toHaveText(String(before - 5));
  // 준비 중에도 된다
  await page.getByRole('button', { name: '다음', exact: true }).click();
  await expect(time).toHaveText('30');
  await page.getByRole('button', { name: '남은 시간 5초 줄이기' }).click();
  await expect(time).toHaveText('25');
  // 총 소요시간 / 전체 시간은 화면 맨 위(전체화면 포함)
  const top = async () => (await page.getByTestId('elapsed').boundingBox())!.y;
  expect(await top()).toBeLessThan(80);
  await page.getByRole('button', { name: '전체화면', exact: true }).click();
  await expect(page.getByTestId('elapsed')).toBeVisible();
  expect(await top()).toBeLessThan(4);
});

test('실행: 운동(주황)→준비(초록)→다음 운동→완료, 실제 영상 재생', async ({ page }, info) => {
  await createRoutine(page, '빠른 루틴', [['레그 익스텐션', 6, 4], ['체스트 프레스', 6, 0], ['랫 풀다운', 6, 2]]);
  await start(page);
  await expect.poll(async () => (await videoState(page)).time).toBeGreaterThan(0.5);
  expect(await videoState(page)).toMatchObject({ paused: false, width: 1920, duration: 4 });
  await expect(page.getByText('전체 진행 1/3')).toBeVisible();
  await expect(page.getByTestId('info-card')).toContainText('다음: 준비 4초');
  await expect(page.locator('.ring.work')).toBeVisible();
  await page.screenshot({ path: info.outputPath('work.png') });

  await expect(page.getByTestId('phase')).toHaveText('준비', { timeout: 10_000 });
  await expect(page.locator('.ring.rest')).toBeVisible();
  await expect(page.getByTestId('info-card')).toContainText('다음: 체스트 프레스');
  await expect(page.getByRole('img', { name: '다음 운동 체스트 프레스' })).toBeVisible();
  expect((await videoState(page)).paused).toBe(true);
  await page.screenshot({ path: info.outputPath('rest.png') });

  await expect(page.getByTestId('info-card')).toContainText('다음: 랫 풀다운', { timeout: 10_000 });
  await expect(page.getByTestId('phase')).toHaveText('남은 시간');
  await expect.poll(async () => (await videoState(page)).paused).toBe(false);
  await expect(page.getByTestId('info-card')).toContainText('다음: 준비 2초', { timeout: 10_000 });
  await expect(page.getByTestId('phase')).toHaveText('남은 시간');
  await expect(page.getByText('마무리 준비').first()).toBeVisible({ timeout: 15_000 });
  await expect(page.getByRole('heading', { name: '운동 완료' })).toBeVisible({ timeout: 10_000 });
  await expect(page.getByText('실제 운동 00:18 · 실제 준비 00:06')).toBeVisible();
});

test('일시정지·재개·다음·이전·종료 취소·새로고침 복구·탭 숨김', async ({ page }) => {
  await createRoutine(page, '조작', [['레그 익스텐션', 30, 10], ['체스트 프레스', 30, 0]]);
  await start(page);
  await page.waitForTimeout(1500);
  await page.getByRole('button', { name: '일시정지' }).click();
  const frozen = await page.getByTestId('time').textContent();
  await page.waitForTimeout(2200);
  await expect(page.getByTestId('time')).toHaveText(frozen!);
  expect((await videoState(page)).paused).toBe(true);
  await page.getByRole('button', { name: '재개' }).click();
  await expect.poll(async () => (await videoState(page)).paused).toBe(false);

  await page.getByRole('button', { name: '종료', exact: true }).click();
  await page.getByRole('button', { name: '계속' }).click();
  await expect(page.getByTestId('phase')).toHaveText('남은 시간');

  // 실행 중 음소거 전환은 타이머에 영향이 없어야 한다
  await page.getByRole('button', { name: '음소거' }).click();
  await page.waitForTimeout(1200);
  await expect(page.getByTestId('phase')).toHaveText('남은 시간');
  await expect(page.getByText('이전 운동을 복구했습니다')).toHaveCount(0);
  expect((await videoState(page)).paused).toBe(false);

  await page.getByRole('button', { name: '다음', exact: true }).click();
  await expect(page.getByTestId('phase')).toHaveText('준비');
  await page.getByRole('button', { name: '준비 건너뛰기' }).click();
  await expect(page.getByText('전체 진행 2/2')).toBeVisible();
  await page.waitForTimeout(1200);
  await page.getByRole('button', { name: '이전' }).click();
  await expect(page.getByTestId('time')).toHaveText('30');

  await page.waitForTimeout(2300);
  await page.reload();
  await expect(page.getByText('이전 운동을 복구했습니다')).toBeVisible();
  const restored = Number(await page.getByTestId('time').textContent());
  expect(restored).toBeGreaterThanOrEqual(27);
  expect(restored).toBeLessThanOrEqual(29);
  await page.waitForTimeout(1500);
  await expect(page.getByTestId('time')).toHaveText(String(restored));
  await page.getByRole('button', { name: '재개' }).click();
  await expect(page.getByTestId('phase')).toHaveText('남은 시간');

  await page.evaluate(() => {
    Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
    document.dispatchEvent(new Event('visibilitychange'));
  });
  await expect(page.getByText('자동 일시정지')).toBeVisible();

  await page.getByRole('button', { name: '종료', exact: true }).click();
  await page.getByRole('button', { name: '종료 확인' }).click();
  await expect(page.getByRole('heading', { name: '운동 종료' })).toBeVisible();
  await expect(page.getByText('레그 익스텐션: 건너뜀')).toBeVisible();
});

test('두 번째 탭은 실행을 소유하지 못한다', async ({ page, context }) => {
  await page.goto('/');
  await page.getByRole('button', { name: '시작', exact: true }).click();
  await expect(page.getByTestId('phase')).toHaveText('남은 시간');
  const other = await context.newPage();
  await other.goto(page.url());
  await expect(other.getByText('다른 탭에서 운동이 실행 중입니다')).toBeVisible();
});

test('깨진 영상이면 타이머를 시작하지 않고 알려 준다', async ({ page }) => {
  await page.route('**/leg-extension/loop.mp4*', (route) => route.fulfill({ status: 200, contentType: 'video/mp4', body: 'broken' }));
  await page.goto('/');
  await page.getByRole('button', { name: '시작', exact: true }).click();
  await expect(page.getByTestId('phase')).toHaveText('영상 오류');
  await expect(page.getByRole('alert')).toContainText('영상을 불러오거나 재생할 수 없습니다');
  const frozen = await page.getByTestId('time').textContent();
  await page.waitForTimeout(1500);
  await expect(page.getByTestId('time')).toHaveText(frozen!);
});

test('자동 재생이 거부되면 시간을 멈추고 재개를 안내한다', async ({ page }) => {
  await page.addInitScript(() => {
    const original = HTMLMediaElement.prototype.play;
    let rejected = false;
    HTMLMediaElement.prototype.play = function () {
      if (rejected) return original.call(this);
      rejected = true;
      return Promise.reject(new DOMException('blocked', 'NotAllowedError'));
    };
  });
  await page.goto('/');
  await page.getByRole('button', { name: '시작', exact: true }).click();
  await expect(page.getByText('자동 재생을 막았습니다')).toBeVisible();
  const frozen = await page.getByTestId('time').textContent();
  await page.waitForTimeout(1500);
  await expect(page.getByTestId('time')).toHaveText(frozen!);
  await page.getByRole('button', { name: '재개' }).click();
  await expect.poll(async () => (await videoState(page)).paused).toBe(false);
});

test('실행 중 영상 오류: 시계를 멈추고 다시 시도로 복구', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: '시작', exact: true }).click();
  await expect(page.getByTestId('phase')).toHaveText('남은 시간');
  await video(page).evaluate((v) => v.dispatchEvent(new Event('error')));
  await expect(page.getByTestId('phase')).toHaveText('영상 오류');
  const frozen = await page.getByTestId('time').textContent();
  await page.waitForTimeout(1500);
  await expect(page.getByTestId('time')).toHaveText(frozen!);
  await page.getByRole('button', { name: '다시 시도' }).click();
  await expect(page.getByTestId('phase')).toHaveText('남은 시간');
  await expect.poll(async () => (await videoState(page)).paused).toBe(false);
});

test('느린 영상 로드 시간은 카운트다운에 포함하지 않는다', async ({ page }) => {
  await page.goto('/');
  await page.route('**/loop.mp4*', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 2000));
    await route.continue();
  });
  await page.getByRole('button', { name: '시작', exact: true }).click();
  await expect(page.getByText('영상을 준비하는 중')).toBeVisible();
  await expect(page.getByTestId('phase')).toHaveText('남은 시간', { timeout: 20_000 });
  expect(Number(await page.getByTestId('time').textContent())).toBeGreaterThanOrEqual(29);
});

test('운동 등록: 영상 업로드 후 프로그램에서 재생', async ({ page }) => {
  await page.goto('/admin/exercises/register');
  await page.getByLabel('1번 운동명').fill('업로드 동작');
  await page.getByLabel('1번 동영상 Upload').setInputFiles('public/assets/exercises/chest-press/loop.mp4');
  await page.getByRole('button', { name: '저장', exact: true }).click();
  await expect(page.getByText('1개 운동을 등록했습니다.')).toBeVisible();
  await page.reload();
  await expect(page.getByRole('img', { name: '업로드 동작 대표 화면' })).toBeVisible();
  await createRoutine(page, '업로드 루틴', [['업로드 동작', 5, 0]]);
  await start(page);
  await expect.poll(async () => (await videoState(page)).time).toBeGreaterThan(0.3);
});

test('설정에는 백업과 복원이 보이지 않는다', async ({ page }) => {
  await page.goto('/settings');
  await expect(page.getByRole('heading', { name: '설정' })).toBeVisible();
  await expect(page.getByText('백업', { exact: false })).toHaveCount(0);
});

for (const [name, width, height] of [['desktop', 1440, 900], ['tablet', 768, 1024], ['mobile', 390, 844]] as const) {
  test(`화면 ${name} ${width}x${height}: 잘림·가로 넘침 없음`, async ({ page }, info) => {
    await page.setViewportSize({ width, height });
    const check = async (label: string) => {
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      expect(overflow, `${label} 가로 넘침`).toBeLessThanOrEqual(0);
      await page.screenshot({ path: info.outputPath(`${name}-${label}.png`) });
    };
    await page.goto('/');
    await page.getByRole('button', { name: /1\. 기구 운동 샘플/ }).click();
    await expect(page.getByText('전체 110초')).toBeVisible();
    await check('home');
    await page.getByRole('link', { name: '운동 프로그램 목록' }).click();
    await page.getByRole('link', { name: '편집' }).click();
    await expect(page.getByTestId('step')).toHaveCount(3);
    await check('editor');
    await start(page);
    await page.waitForTimeout(1500);
    for (const locator of [page.getByTestId('time'), page.getByTestId('info-card'), page.getByRole('button', { name: '종료', exact: true })]) {
      await expect(locator).toBeInViewport({ ratio: 1 });
    }
    // 정보 카드가 하단 고정 조작부에 가려지지 않아야 한다
    const card = (await page.getByTestId('info-card').boundingBox())!;
    const controls = (await page.getByRole('navigation', { name: '운동 조작' }).boundingBox())!;
    expect(card.y + card.height).toBeLessThanOrEqual(controls.y);
    await check('player');
    await page.getByRole('button', { name: '다음', exact: true }).click();
    await expect(page.getByTestId('phase')).toHaveText('준비');
    await expect
      .poll(() => page.getByRole('img', { name: '다음 운동 체스트 프레스' }).evaluate((i: HTMLImageElement) => i.complete && i.naturalWidth))
      .toBe(1920);
    await check('rest');
  });
}

test('오프라인: 최초 캐시 후 네트워크 없이 운동 실행', async ({ browser }) => {
  const context = await browser.newContext({ serviceWorkers: 'allow', baseURL: 'http://127.0.0.1:4174' });
  const page = await context.newPage();
  await page.goto('/');
  await page.evaluate(() => navigator.serviceWorker.ready);
  // 최초 다운로드 진행 막대가 보이고, 다 받으면 사라진다
  const bar = page.getByRole('progressbar', { name: '운동 자료 다운로드' });
  await expect(bar).toBeVisible();
  await expect(bar).toBeHidden({ timeout: 90_000 });
  // 모든 동작의 썸네일과 영상이 저장된다
  const counts = await page.evaluate(async () => {
    const manifest = await (await fetch('/assets/exercises/manifest.json')).json();
    const expected = manifest.exercises.reduce((n: number, e: { media: { views?: unknown[] } }) => n + 2 + (e.media.views?.length ?? 0), 0);
    return { expected, stored: (await (await caches.open('exercise-timer-media')).keys()).length };
  });
  expect(counts.stored).toBe(counts.expected);
  // 목록이 바뀌어 일부가 없으면 업데이트 막대를 보여 주고 다시 받는다
  await page.evaluate(async () => {
    const cache = await caches.open('exercise-timer-media');
    // 첫 화면에 보이지 않는 동작을 지운다(보이는 그림은 화면이 먼저 다시 받는다)
    const posters = (await cache.keys()).filter((r) => /\/(barbell-curl|cable-curl|push-up)\/poster/.test(r.url));
    for (const request of posters) await cache.delete(request);
  });
  await page.reload();
  const update = page.getByRole('progressbar', { name: '운동 목록 업데이트 다운로드' });
  await expect(update).toBeVisible();
  await expect(update).toHaveAttribute('max', '3');
  await expect(update).toBeHidden({ timeout: 60_000 });
  await context.setOffline(true);
  await page.reload();
  await page.getByRole('button', { name: '시작', exact: true }).click();
  await expect(page.getByTestId('phase')).toHaveText('남은 시간', { timeout: 20_000 });
  await expect.poll(async () => (await videoState(page)).time).toBeGreaterThan(0.3);
  await context.close();
});

test('seed 110초 실시간 완주(가속 없음)', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: '시작', exact: true }).click();
  await expect(page.getByTestId('phase')).toHaveText('남은 시간');
  const begin = Date.now();
  await expect(page.getByRole('heading', { name: '운동 완료' })).toBeVisible({ timeout: 130_000 });
  const seconds = (Date.now() - begin) / 1000;
  console.log(`실측 ${seconds.toFixed(1)}초`);
  expect(seconds).toBeGreaterThan(108.5);
  expect(seconds).toBeLessThan(111.5);
  await expect(page.getByText('실제 운동 01:30 · 실제 준비 00:20')).toBeVisible();
});

test('운동 목록의 재생 버튼을 누르면 운동 영상이 재생된다', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('navigation', { name: '주 메뉴' }).getByRole('link', { name: '운동 목록' }).click();
  for (const name of ['레그 익스텐션', '체스트 프레스', '랫 풀다운', '스쿼트', '벤치프레스', '풀업', '달리기']) {
    await page.getByRole('button', { name: `${name} 재생`, exact: true }).click();
    const video = page.getByRole('dialog').locator('video');
    await expect.poll(() => video.evaluate((v: HTMLVideoElement) => !v.paused && v.currentTime > 0.3)).toBe(true);
    await page.getByRole('button', { name: '닫기' }).click();
    await expect(page.getByRole('dialog')).toHaveCount(0);
  }
});

test('운동 영상의 일시정지·전체 보기 버튼은 아래 가운데에 작게 있다', async ({ page }) => {
  await page.setViewportSize({ width: 844, height: 390 });
  await page.goto('/admin/exercises');
  await page.getByRole('button', { name: '체스트 프레스 재생', exact: true }).click();
  const dialog = page.getByRole('dialog');
  const video = dialog.locator('video');
  const paused = () => video.evaluate((v: HTMLVideoElement) => v.paused);
  await expect.poll(paused).toBe(false);
  expect(await video.evaluate((v: HTMLVideoElement) => v.controls)).toBe(false);
  await dialog.getByRole('button', { name: '전체 보기', exact: true }).click();
  const pause = dialog.getByRole('button', { name: '일시정지' });
  await expect.poll(async () => Math.round((await video.boundingBox())!.width)).toBeGreaterThan(800);
  const button = (await pause.boundingBox())!;
  const screen = (await video.boundingBox())!;
  expect(button.width).toBeLessThanOrEqual(40);
  expect(button.y).toBeGreaterThan(screen.y + screen.height * 0.8);
  expect(Math.abs(button.x + button.width / 2 - (screen.x + screen.width / 2))).toBeLessThan(40);
  await page.screenshot({ path: 'test-results/preview-full.png' });
  await pause.click();
  await expect.poll(paused).toBe(true);
  await dialog.getByRole('button', { name: '재생', exact: true }).click();
  await expect.poll(paused).toBe(false);
  await dialog.getByRole('button', { name: '전체 보기 끝내기' }).click();
  await expect(dialog.getByRole('button', { name: '전체 보기', exact: true })).toBeVisible();
});

test('운동 영상을 끌거나 버튼으로 회전해도 재생이 이어진다', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('navigation', { name: '주 메뉴' }).getByRole('link', { name: '운동 목록' }).click();
  await page.getByRole('button', { name: '스쿼트 재생', exact: true }).click();
  const area = page.getByTestId('orbit-area');
  const video = area.locator('video');
  const playing = () => video.evaluate((v: HTMLVideoElement) => !v.paused && v.readyState >= 2);
  await expect.poll(playing).toBe(true);
  const first = await video.getAttribute('src');
  const box = (await area.boundingBox())!;
  const y = box.y + box.height / 3;
  await page.mouse.move(box.x + box.width / 2, y);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2 - 105, y, { steps: 6 });
  await page.mouse.up();
  await expect(area).toHaveAttribute('data-view', '2');
  await expect.poll(async () => (await video.getAttribute('src')) !== first).toBe(true);
  await expect.poll(playing).toBe(true);
  await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.videoWidth)).toBe(1280);
  await page.getByRole('button', { name: '왼쪽으로 회전' }).click();
  await page.getByRole('button', { name: '왼쪽으로 회전' }).click();
  await expect(area).toHaveAttribute('data-view', '0');
  await expect.poll(() => video.getAttribute('src')).toBe(first);
});

test('운동 중에도 회전할 수 있고 타이머는 계속 간다', async ({ page }) => {
  await createRoutine(page, '회전', [['레그 익스텐션', 30, 0]]);
  await start(page);
  await expect.poll(async () => (await videoState(page)).time).toBeGreaterThan(0.3);
  await page.getByRole('button', { name: '오른쪽으로 회전' }).click();
  await expect.poll(async () => (await videoState(page)).width).toBe(1280);
  await expect.poll(async () => (await videoState(page)).paused).toBe(false);
  const before = await page.getByTestId('time').textContent();
  await expect(page.getByTestId('time')).not.toHaveText(before!);
  await page.getByRole('button', { name: '일시정지' }).click();
  await page.getByRole('button', { name: '오른쪽으로 회전' }).click();
  await expect(page.getByTestId('orbit-area')).toHaveAttribute('data-view', '2');
  await expect.poll(async () => (await videoState(page)).paused).toBe(true);
});

for (const [name, width, height] of [
  ['desktop', 1440, 900],
  ['phone-landscape', 844, 390],
  ['phone-portrait', 390, 844],
] as const)
  test(`전체화면 보기 ${name}: 영상·시간·다음 안내와 메뉴 버튼만`, async ({ page }) => {
    await createRoutine(page, '전체', [['레그 익스텐션', 30, 5], ['스쿼트', 10, 0]]);
    await start(page);
    await page.setViewportSize({ width, height });
    await page.getByRole('button', { name: '전체화면', exact: true }).click();
    const menu = page.getByRole('button', { name: '메뉴' });
    await expect(menu).toBeVisible();
    await expect(page.getByRole('navigation', { name: '운동 조작' })).toBeHidden();
    await expect(page.getByRole('heading', { name: '전체' })).toBeHidden();
    await expect(page.getByTestId('info-card')).toContainText('다음: 준비 5초');
    await expect(page.getByTestId('info-card')).not.toContainText('레그 익스텐션');
    const video = (await page.getByTestId('work-video').boundingBox())!;
    const time = (await page.getByTestId('time').boundingBox())!;
    if (width > height) expect(time.x).toBeGreaterThan(video.x + video.width - 1);
    else expect(time.y).toBeGreaterThan(video.y + video.height - 1);
    for (const box of [video, time, (await page.getByTestId('info-card').boundingBox())!]) {
      expect(box.x + box.width).toBeLessThanOrEqual(width + 1);
      expect(box.y + box.height).toBeLessThanOrEqual(height + 1);
    }
    await page.screenshot({ path: test.info().outputPath(`focus-${name}.png`) });
    await menu.click();
    await page.getByRole('button', { name: '일시정지' }).click();
    await page.getByRole('button', { name: '재개' }).click();
    await expect(page.getByRole('navigation', { name: '운동 조작' })).toBeHidden();
    await menu.click();
    await page.getByRole('button', { name: '전체화면 나가기' }).click();
    await expect(menu).toBeHidden();
    await expect(page.getByRole('navigation', { name: '운동 조작' })).toBeVisible();
  });

test('동작별 메모: 안내 패널의 다음 운동 위에 보이고, 없으면 숨긴다', async ({ page }) => {
  await createRoutine(page, '메모', [['레그 익스텐션', 30, 5], ['스쿼트', 10, 0], ['풀업', 10, 0]]);
  await page.getByLabel('1번 메모').fill('40kg 15회');
  await page.getByLabel('2번 메모').fill('무릎 주의');
  await page.getByRole('button', { name: '저장' }).click();
  await expect(page.getByText('저장했습니다.')).toBeVisible();
  await page.reload();
  await expect(page.getByLabel('1번 메모')).toHaveValue('40kg 15회');
  await start(page);
  const card = page.getByTestId('info-card');
  await expect(card).toHaveText('메모: 40kg 15회다음: 준비 5초');
  const above = (await page.getByTestId('memo').boundingBox())!;
  expect(above.y).toBeLessThan((await card.locator('.title').boundingBox())!.y);
  await page.getByRole('button', { name: '전체화면', exact: true }).click();
  await expect(page.getByTestId('memo')).toContainText('40kg 15회');
  await page.screenshot({ path: test.info().outputPath('memo.png') });
  await page.getByRole('button', { name: '메뉴' }).click();
  await page.getByRole('button', { name: '다음', exact: true }).click();
  // 준비 중에는 곧 할 동작의 메모
  await expect(card).toHaveText('메모: 무릎 주의다음: 스쿼트');
  await page.getByRole('button', { name: '준비 건너뛰기' }).click();
  await page.getByRole('button', { name: '다음', exact: true }).click();
  await expect(card).toHaveText('다음: 운동 완료');
  await expect(page.getByTestId('memo')).toHaveCount(0);
});

for (const style of ['ring', 'flip', 'digital'] as const)
  test(`시간 상자(${style}): 1초에 하나씩 줄고 10초 전 노랑, 5초 전 빨강`, async ({ page }) => {
    await page.goto('/settings');
    await page.getByLabel('타이머 모양').selectOption(style);
    await createRoutine(page, `상자${style}`, [['스쿼트', 13, 0]]);
    await start(page);
    const bar = page.getByTestId('time-bar');
    await expect(bar.locator('.on, .off')).toHaveCount(13);
    if (style !== 'ring') expect(new Set(await bar.locator('i').evaluateAll((els) => els.map((e) => e.getBoundingClientRect().top))).size).toBe(1);
    await expect(bar).toHaveClass(/level-green/);
    await expect(bar.locator('.on')).toHaveCount(12, { timeout: 3000 });
    await page.screenshot({ path: test.info().outputPath(`bar-${style}-green.png`) });
    await expect(bar).toHaveClass(/level-yellow/, { timeout: 5000 });
    await expect(bar.locator('.on')).toHaveCount(10);
    await page.screenshot({ path: test.info().outputPath(`bar-${style}-yellow.png`) });
    await expect(bar).toHaveClass(/level-red/, { timeout: 8000 });
    await expect(bar.locator('.on')).toHaveCount(5);
    await page.screenshot({ path: test.info().outputPath(`bar-${style}-red.png`) });
  });

test('시간만 보기: 동작을 숨겨도 타이머는 계속 가고 다시 볼 수 있다', async ({ page }) => {
  await createRoutine(page, '시간', [['레그 익스텐션', 30, 5], ['스쿼트', 10, 0]]);
  await start(page);
  await page.getByRole('button', { name: '시간만 보기' }).click();
  await expect(video(page)).toBeHidden();
  const before = await page.getByTestId('time').textContent();
  await expect(page.getByTestId('time')).not.toHaveText(before!);
  await page.screenshot({ path: test.info().outputPath('time-only.png') });
  await page.getByRole('button', { name: '다음', exact: true }).click();
  await expect(page.getByTestId('phase')).toHaveText('준비');
  await expect(page.getByRole('img', { name: '다음 운동 스쿼트' })).toBeHidden();
  await page.getByRole('button', { name: '전체화면', exact: true }).click();
  await page.screenshot({ path: test.info().outputPath('time-only-focus.png') });
  await page.getByRole('button', { name: '메뉴' }).click();
  await page.getByRole('button', { name: '동작 보기' }).click();
  await expect(page.getByRole('img', { name: '다음 운동 스쿼트' })).toBeVisible();
  await page.getByRole('button', { name: '메뉴' }).click();
  await page.getByRole('button', { name: '준비 건너뛰기' }).click();
  await expect(video(page)).toBeVisible();
  await expect.poll(async () => (await videoState(page)).paused).toBe(false);
});

for (const [style, name] of [['flip', '플립 시계'], ['digital', '디지털 숫자'], ['ring', '원형 (아날로그)']] as const)
  test(`타이머 모양 ${name}: 설정에서 고르면 저장되고 운동 화면에 쓰인다`, async ({ page }) => {
    await page.goto('/settings');
    await page.getByLabel('타이머 모양').selectOption({ label: name });
    await page.reload();
    await expect(page.getByLabel('타이머 모양')).toHaveValue(style);
    await createRoutine(page, style, [['레그 익스텐션', 75, 0]]);
    await start(page);
    const timer = page.getByRole('timer');
    await expect(timer).toHaveClass(new RegExp(`style-${style}`));
    const before = await page.getByTestId('time').textContent();
    await expect(page.getByTestId('time')).not.toHaveText(before!);
    await page.waitForTimeout(700);
    await page.screenshot({ path: test.info().outputPath(`timer-${style}.png`) });
    await page.setViewportSize({ width: 390, height: 844 });
    const box = (await timer.boundingBox())!;
    expect(box.x + box.width).toBeLessThanOrEqual(391);
    await page.screenshot({ path: test.info().outputPath(`timer-${style}-phone.png`) });
  });

test('운동 목록에 개발용 링크가 보이지 않는다', async ({ page }) => {
  await page.goto('/admin/exercises');
  await expect(page.getByRole('heading', { name: '운동 목록' })).toBeVisible();
  await expect(page.getByText('개발용')).toHaveCount(0);
});

test('운동 설계: 일련번호와 등록 메모', async ({ page }) => {
  await createRoutine(page, '번호확인', [['레그 익스텐션', 10, 0]]);
  await expect(page.getByRole('complementary', { name: '운동 목록' }).getByText('1. 레그 익스텐션')).toBeVisible();
  await page.getByLabel('메모', { exact: true }).fill('월요일\n하체');
  await page.getByRole('button', { name: '저장' }).click();
  await expect(page.getByText('저장했습니다.')).toBeVisible();
  await page.goto('/admin/routines');
  await expect(page.getByRole('link', { name: '새 운동 등록' })).toBeVisible();
  const items = page.locator('.program-list > li');
  await expect(items.first()).toContainText('1. ');
  await expect(items.filter({ hasText: '번호확인' })).toContainText('월요일');
});

test('목록의 [시작]은 펼침 여부와 상관없이 바로 시작한다', async ({ page }) => {
  for (const expand of [false, true]) {
    await page.goto('/');
    if (expand) await page.getByRole('button', { name: /1\. 기구 운동 샘플/ }).click();
    await page.getByRole('button', { name: '시작', exact: true }).click();
    await expect(page).toHaveURL(/\/session\//);
    await expect(page.getByTestId('phase')).toHaveText('남은 시간');
  }
});

/** 손잡이를 끌어 다른 항목 위에 놓는다. */
async function dragTo(page: Page, from: Locator, to: Locator) {
  const a = (await from.boundingBox())!;
  const b = (await to.boundingBox())!;
  await page.mouse.move(a.x + a.width / 2, a.y + a.height / 2);
  await page.mouse.down();
  await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2, { steps: 8 });
  await page.mouse.up();
}

test('운동 프로그램 목록: 버튼과 끌기로 순서를 바꾸고 저장된다', async ({ page }) => {
  await createRoutine(page, '둘째', [['스쿼트', 10, 0]]);
  await page.getByRole('button', { name: '저장' }).click();
  await expect(page.getByText('저장했습니다.')).toBeVisible();
  await page.goto('/');
  const titles = page.locator('.program-toggle strong');
  await expect(titles).toHaveText(['1. 둘째', '2. 기구 운동 샘플']);
  await page.getByRole('button', { name: '둘째 아래로' }).click();
  await expect(titles).toHaveText(['1. 기구 운동 샘플', '2. 둘째']);
  await page.reload();
  await expect(titles).toHaveText(['1. 기구 운동 샘플', '2. 둘째']);
  const items = page.locator('.program-list > li');
  await dragTo(page, items.nth(1).locator('.drag-handle'), items.nth(0));
  await expect(titles).toHaveText(['1. 둘째', '2. 기구 운동 샘플']);
});

test('설계 화면의 운동 단계를 끌어 순서를 바꾼다', async ({ page }) => {
  await createRoutine(page, '단계', [['레그 익스텐션', 10, 0], ['스쿼트', 10, 0]]);
  const steps = page.getByTestId('step');
  await dragTo(page, steps.nth(1).locator('.drag-handle'), steps.nth(0));
  await expect(steps.nth(0)).toContainText('스쿼트');
});

test('운동 목록: 일련번호와 순서 변경이 저장되고 설계 화면에도 적용된다', async ({ page }) => {
  await page.goto('/admin/exercises');
  const titles = page.locator('.cards.large li strong');
  await expect(titles.first()).toHaveText('1. 레그 익스텐션');
  await page.getByRole('button', { name: '레그 익스텐션 아래로' }).click();
  await expect(titles.nth(0)).toHaveText('1. 체스트 프레스');
  await expect(titles.nth(1)).toHaveText('2. 레그 익스텐션');
  await page.reload();
  await expect(titles.nth(1)).toHaveText('2. 레그 익스텐션');
  await page.goto('/admin/routines/new');
  await expect(page.locator('.picker li strong').first()).toHaveText('1. 체스트 프레스');
});

test('운동 목록: 끌어서 순서를 바꾸고 설계 화면의 목록에서도 끌 수 있다', async ({ page }) => {
  await page.goto('/admin/exercises');
  const cards = page.locator('.cards.large > li');
  const titles = page.locator('.cards.large li strong');
  await expect(titles.first()).toHaveText('1. 레그 익스텐션');
  await dragTo(page, cards.nth(2).locator('.drag-handle'), cards.nth(0));
  await expect(titles.nth(1)).toHaveText('2. 레그 익스텐션');
  const first = (await titles.first().textContent())!;
  await page.reload();
  await expect(titles.first()).toHaveText(first);

  await page.goto('/admin/routines/new');
  const picker = page.locator('.library-panel .cards > li');
  await expect(picker.first().locator('strong')).toHaveText(first);
  await dragTo(page, picker.nth(1).locator('.drag-handle'), picker.nth(0));
  await expect(picker.first().locator('strong')).toHaveText('1. 레그 익스텐션');
});

test.describe('터치', () => {
  test('손가락으로 운동 목록의 순서를 바꾼다', async ({ page, context }) => {
    await page.goto('/admin/exercises');
    const cards = page.locator('.cards.large > li');
    const titles = page.locator('.cards.large li strong');
    await expect(titles.first()).toHaveText('1. 레그 익스텐션');
    const handle = cards.nth(1).locator('.drag-handle');
    await handle.scrollIntoViewIfNeeded();
    const a = (await handle.boundingBox())!;
    const b = (await cards.nth(0).boundingBox())!;
    const cdp = await context.newCDPSession(page);
    const x = a.x + a.width / 2;
    const y = a.y + a.height / 2;
    const endY = Math.max(b.y + b.height - 20, 70);
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] });
    for (let i = 1; i <= 6; i++) await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x, y: y + ((endY - y) * i) / 6 }] });
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    await expect(titles.nth(1)).toHaveText('2. 레그 익스텐션');
  });

  test.use({ hasTouch: true, viewport: { width: 390, height: 844 } });
  test('손가락으로 끌어 순서를 바꾼다', async ({ page, context }) => {
    await page.goto('/admin/routines/new');
    await page.getByLabel('프로그램명').fill('터치');
    for (const name of ['레그 익스텐션', '스쿼트']) {
      await page.getByRole('button', { name: '운동 추가', exact: true }).click();
      await page.getByRole('button', { name: `${name} 추가`, exact: true }).click();
    }
    await page.getByRole('button', { name: '저장' }).click();
    await expect(page.getByText('저장했습니다.')).toBeVisible();
    await page.goto('/');
    const titles = page.locator('.program-toggle strong');
    await expect(titles).toHaveText(['1. 터치', '2. 기구 운동 샘플']);
    const items = page.locator('.program-list > li');
    const a = (await items.nth(1).locator('.drag-handle').boundingBox())!;
    const b = (await items.nth(0).boundingBox())!;
    const cdp = await context.newCDPSession(page);
    const touch = (type: 'touchStart' | 'touchMove' | 'touchEnd', x: number, y: number) =>
      cdp.send('Input.dispatchTouchEvent', { type, touchPoints: type === 'touchEnd' ? [] : [{ x, y }] });
    const [x, y, endY] = [a.x + a.width / 2, a.y + a.height / 2, b.y + b.height / 2];
    await touch('touchStart', x, y);
    for (let i = 1; i <= 6; i++) await touch('touchMove', x, y + ((endY - y) * i) / 6);
    await touch('touchEnd', x, endY);
    await expect(titles).toHaveText(['1. 기구 운동 샘플', '2. 터치']);
  });
});

test('운동 시작: 프로그램 메모가 펼치지 않아도 보인다', async ({ page }) => {
  await createRoutine(page, '메모목록', [['스쿼트', 10, 0]]);
  await page.getByLabel('메모', { exact: true }).fill('화요일\n가볍게');
  await page.getByRole('button', { name: '저장' }).click();
  await expect(page.getByText('저장했습니다.')).toBeVisible();
  await page.goto('/');
  const item = page.getByRole('button', { name: /1\. 메모목록/ });
  await expect(item).toHaveAttribute('aria-expanded', 'false');
  await expect(item.getByText('화요일')).toBeVisible();
});

test('남은 시간 제목, 다음 준비 안내, 총 소요시간', async ({ page }) => {
  await createRoutine(page, '안내', [['스쿼트', 20, 7], ['풀업', 20, 0]]);
  await start(page);
  await expect(page.getByTestId('info-card')).toHaveText('다음: 준비 7초');
  await expect(page.getByTestId('elapsed')).toContainText(/총 소요시간 00:0[01] \/ 전체 시간 00:47/);
  await expect(page.getByTestId('elapsed')).toContainText('총 소요시간 00:02', { timeout: 4000 });
  await page.getByRole('button', { name: '일시정지' }).click();
  const frozen = await page.getByTestId('elapsed').textContent();
  await page.waitForTimeout(1500);
  await expect(page.getByTestId('elapsed')).toHaveText(frozen!);
  await page.getByRole('button', { name: '재개' }).click();
  await page.getByRole('button', { name: '전체화면', exact: true }).click();
  await expect(page.getByTestId('elapsed')).toBeVisible();
  await page.screenshot({ path: test.info().outputPath('elapsed.png') });
  await page.getByRole('button', { name: '메뉴' }).click();
  await page.getByRole('button', { name: '다음', exact: true }).click();
  await expect(page.getByTestId('info-card')).toHaveText('다음: 풀업');
  await page.getByRole('button', { name: '준비 건너뛰기' }).click();
  await page.getByRole('button', { name: '다음', exact: true }).click();
  await expect(page.getByText(/총 소요시간 00:0\d \/ 전체 시간 00:47/)).toBeVisible();
});

for (const style of ['flip', 'digital'])
  test(`긴 시간(${style}): 상자 120개도 한 줄에 꽉 찬다`, async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 740 });
    await page.goto('/settings');
    await page.getByLabel('타이머 모양').selectOption(style);
    await page.setViewportSize({ width: 1280, height: 800 });
    await createRoutine(page, `긴${style}`, [['스쿼트', 180, 0]]);
    await start(page);
    await page.setViewportSize({ width: 360, height: 740 });
    const bar = page.getByTestId('time-bar');
    const rects = await bar.locator('i').evaluateAll((els) => els.map((e) => e.getBoundingClientRect().toJSON()));
    expect(rects).toHaveLength(90);
    expect(new Set(rects.map((r) => r.top)).size).toBe(1);
    const box = (await bar.boundingBox())!;
    expect(Math.min(...rects.map((r) => r.width))).toBeGreaterThan(0.5);
    expect(rects.at(-1)!.right).toBeGreaterThan(box.x + box.width - 2);
    await page.waitForTimeout(1600);
    await page.screenshot({ path: test.info().outputPath(`long-${style}.png`) });
  });

test('준비 메모: 저장되고 준비 중에만 보이며, 없으면 다음 동작 메모', async ({ page }) => {
  await createRoutine(page, '준비메모', [['스쿼트', 30, 20], ['풀업', 30, 20], ['레그 익스텐션', 30, 0]]);
  await page.getByLabel('1번 메모').fill('40kg');
  await page.getByLabel('1번 준비 메모').fill('물 마시기');
  await page.getByLabel('3번 메모').fill('천천히');
  await page.getByRole('button', { name: '저장' }).click();
  await expect(page.getByText('저장했습니다.')).toBeVisible();
  await page.reload();
  await expect(page.getByLabel('1번 준비 메모')).toHaveValue('물 마시기');
  await page.screenshot({ path: test.info().outputPath('editor-rest-memo.png') });
  await page.goto('/');
  await page.getByRole('button', { name: /준비메모/ }).first().click();
  await expect(page.getByText('준비: 물 마시기')).toBeVisible();
  await page.getByRole('button', { name: '시작', exact: true }).first().click();
  await expect(page.getByTestId('phase')).toHaveText('남은 시간');
  const card = page.getByTestId('info-card');
  const next = () => page.getByRole('button', { name: /^(다음|준비 건너뛰기)$/ }).click();
  await expect(card).toHaveText('메모: 40kg다음: 준비 20초');
  await next();
  await expect(card).toHaveText('메모: 물 마시기다음: 풀업');
  await next();
  await expect(card).toHaveText('다음: 준비 20초');
  await next();
  await expect(card).toHaveText('메모: 천천히다음: 레그 익스텐션');
});

test('근육 색상 안내는 설정에만 있고 운동 화면·상세에는 없다', async ({ page }) => {
  await page.goto('/settings');
  await expect(page.getByRole('heading', { name: '메모: 근육 색상 안내' })).toBeVisible();
  await expect(page.getByText('실제 활성도·힘·EMG 아님')).toBeVisible();
  await page.screenshot({ path: test.info().outputPath('settings-legend.png') });
  await page.goto('/admin/exercises');
  await page.getByRole('button', { name: / 상세$/ }).first().click();
  await expect(page.getByRole('dialog').getByText('주 근육')).toBeVisible();
  await expect(page.locator('.legend')).toHaveCount(0);
  await page.goto('/');
  await page.getByRole('button', { name: '시작', exact: true }).first().click();
  await expect(page.getByTestId('phase')).toHaveText('남은 시간');
  await expect(page.locator('.legend')).toHaveCount(0);
  await expect(page.getByText('EMG')).toHaveCount(0);
});

test('폰 운동 설계: 운동 추가 버튼은 목록 아래에 있다', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/admin/routines/new');
  const add = page.getByRole('button', { name: '운동 추가', exact: true });
  for (const name of ['레그 익스텐션', '스쿼트']) {
    await add.click();
    await page.getByRole('button', { name: `${name} 추가`, exact: true }).click();
  }
  const last = (await page.getByTestId('step').last().boundingBox())!;
  expect((await add.boundingBox())!.y).toBeGreaterThanOrEqual(last.y + last.height);
});

test('운동 이력: 마친 운동이 번호·일시·소요시간과 함께 남고 이동·삭제할 수 있다', async ({ page }) => {
  await createRoutine(page, '이력', [['레그 익스텐션', 5, 0]]);
  await start(page);
  await expect(page.getByRole('heading', { name: '운동 완료' })).toBeVisible({ timeout: 20_000 });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/history');
  const row = page.getByTestId('history');
  await expect(row).toHaveCount(1);
  await expect(row).toContainText('1. 이력');
  await expect(row).toContainText('소요시간 00:05');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: 'test-results/history.png' });
  await page.getByRole('link', { name: '1번 프로그램으로 이동' }).click();
  await expect(page.getByLabel('프로그램명')).toHaveValue('이력');
  await page.getByRole('navigation', { name: '주 메뉴' }).getByRole('link', { name: '운동 이력' }).click();
  await page.getByRole('button', { name: '1번 이력 삭제' }).click();
  await page.getByRole('button', { name: '삭제 확인' }).click();
  await expect(row).toHaveCount(0);
  await expect(page.getByText('아직 마친 운동이 없습니다.')).toBeVisible();
});

test('좁은 폰(320·360·390)과 큰 글꼴에서도 상단 메뉴는 한 줄이다', async ({ page }) => {
  await page.goto('/');
  for (const [width, font] of [[320, 16], [360, 16], [390, 16], [390, 22]] as const) {
    await page.setViewportSize({ width, height: 800 });
    await page.evaluate((px) => (document.documentElement.style.fontSize = `${px}px`), font);
    const links = page.getByRole('navigation', { name: '주 메뉴' }).getByRole('link');
    await expect(links).toHaveCount(4);
    const boxes = await links.evaluateAll((all) => all.map((a) => a.getBoundingClientRect().toJSON()));
    expect(new Set(boxes.map((b) => Math.round(b.y))).size).toBe(1);
    expect(boxes.at(-1)!.right).toBeLessThanOrEqual(width);
    if (width === 320) await page.screenshot({ path: 'test-results/menu-320.png', clip: { x: 0, y: 0, width, height: 180 } });
  }
});

test('운동 프로그램 목록의 시작 버튼으로 바로 운동한다', async ({ page }) => {
  await page.goto('/admin/routines');
  await expect(page.getByRole('heading', { name: '운동 프로그램 목록' })).toBeVisible();
  await page.getByRole('button', { name: '시작', exact: true }).click();
  await expect(page.getByTestId('phase')).toHaveText('남은 시간', { timeout: 20_000 });
});

test('프로그램의 버튼들은 좁은 폰에서도 한 줄이고 화면 안에 있다', async ({ page }) => {
  for (const width of [320, 390]) {
    await page.setViewportSize({ width, height: 800 });
    await page.goto('/');
    const buttons = page.locator('.program-actions').first().locator('button, a');
    await expect(buttons).toHaveCount(6);
    const boxes = await buttons.evaluateAll((all) => all.map((b) => b.getBoundingClientRect().toJSON()));
    expect(new Set(boxes.map((b) => Math.round(b.y + b.height / 2))).size).toBe(1);
    expect(boxes.at(-1)!.right).toBeLessThanOrEqual(width);
    await page.screenshot({ path: `test-results/list-${width}.png` });
    if (width === 320) await page.screenshot({ path: 'test-results/list-small.png' });
  }
});
