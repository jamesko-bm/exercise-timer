import { z } from 'zod';
import type { Settings } from '../types';

export const settingsSchema = z.object({
  sound: z.boolean(),
  wakeLock: z.boolean(),
  fullscreenOnStart: z.boolean(),
  timeFormat: z.enum(['seconds', 'mmss']),
  // 이 항목이 없는 기존 설정·백업은 원형으로 읽는다
  timerStyle: z.enum(['ring', 'flip', 'digital']).default('ring'),
});

export const DEFAULT_SETTINGS: Settings = { sound: true, wakeLock: true, fullscreenOnStart: false, timeFormat: 'seconds', timerStyle: 'ring' };
const KEY = 'exercise-timer.settings';

export function loadSettings(): Settings {
  try {
    return settingsSchema.parse(JSON.parse(localStorage.getItem(KEY) ?? ''));
  } catch {
    return DEFAULT_SETTINGS;
  }
}

export function storeSettings(settings: Settings): void {
  localStorage.setItem(KEY, JSON.stringify(settings));
}
