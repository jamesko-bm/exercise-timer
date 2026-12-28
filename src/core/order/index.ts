/** 사용자가 정한 표시 순서. 항목 id 배열을 이 브라우저(localStorage)에 저장한다. */
export const ROUTINE_ORDER_KEY = 'exercise-timer.routine-order';
export const EXERCISE_ORDER_KEY = 'exercise-timer.exercise-order';

export function loadOrder(key: string): string[] {
  try {
    const value: unknown = JSON.parse(localStorage.getItem(key) ?? '[]');
    return Array.isArray(value) ? value.filter((v): v is string => typeof v === 'string') : [];
  } catch {
    return [];
  }
}

export function storeOrder(key: string, ids: string[]): void {
  localStorage.setItem(key, JSON.stringify(ids));
}

/** 저장된 순서를 적용한다. 순서에 없는 새 항목은 원래 차례대로 앞 또는 뒤에 둔다. */
export function applyOrder<T extends { id: string }>(items: readonly T[], order: readonly string[], unknown: 'first' | 'last'): T[] {
  const rank = new Map(order.map((id, i) => [id, i]));
  const missing = unknown === 'first' ? -1 : order.length;
  return [...items].sort((a, b) => (rank.get(a.id) ?? missing) - (rank.get(b.id) ?? missing));
}
