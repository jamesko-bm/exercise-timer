import { z } from 'zod';
import type { Settings } from '../types';

export const settingsSchema = z.object({
  sound: z.boolean(),
  wakeLock: z.boolean(),
  fullscreenOnStart: z.boolean(),
  timeFormat: z.enum(['seconds', 'mmss']),
});

export const DEFAULT_SETTINGS: Settings = { sound: true, wakeLock: true, fullscreenOnStart: false, timeFormat: 'seconds' };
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
