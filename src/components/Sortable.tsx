import { useState, type PointerEvent as ReactPointerEvent } from 'react';

/**
 * 손잡이를 마우스나 손가락으로 끌어 순서를 바꾼다(놓을 때 한 번 적용).
 * 항목에는 item(i), 손잡이에는 handle(i), 항목들을 감싼 요소에는 data-sort-group 을 붙인다.
 */
export function useDragSort(onMove: (from: number, to: number) => void) {
  const [drag, setDrag] = useState<{ from: number; over: number } | null>(null);

  const handle = (from: number) => ({
    className: 'drag-handle',
    onPointerDown: (down: ReactPointerEvent<HTMLElement>) => {
      if (down.button !== 0) return;
      down.preventDefault();
      const group = down.currentTarget.closest('[data-sort-group]');
      let over = from;
      // 팝업처럼 안에서 스크롤되는 영역이면 그 영역을 함께 움직인다
      let box = group?.parentElement ?? null;
      while (box && !(box.scrollHeight > box.clientHeight && (box.tagName === 'DIALOG' || /auto|scroll/.test(getComputedStyle(box).overflowY)))) box = box.parentElement;
      setDrag({ from, over });
      const move = (e: PointerEvent) => {
        const target = document.elementFromPoint(e.clientX, e.clientY)?.closest<HTMLElement>('[data-sort-index]');
        if (target && group?.contains(target)) {
          over = Number(target.dataset.sortIndex);
          setDrag({ from, over });
        }
        // 화면 끝으로 끌면 함께 스크롤
        const view = box?.getBoundingClientRect();
        const top = Math.max(view?.top ?? 0, 0);
        const bottom = Math.min(view?.bottom ?? window.innerHeight, window.innerHeight);
        const step = e.clientY < top + 60 ? -14 : e.clientY > bottom - 60 ? 14 : 0;
        if (step) (box ?? window).scrollBy(0, step);
      };
      const end = (e: PointerEvent) => {
        window.removeEventListener('pointermove', move);
        window.removeEventListener('pointerup', end);
        window.removeEventListener('pointercancel', end);
        setDrag(null);
        if (e.type === 'pointerup' && over !== from) onMove(from, over);
      };
      window.addEventListener('pointermove', move);
      window.addEventListener('pointerup', end);
      window.addEventListener('pointercancel', end);
    },
  });

  const item = (index: number) => ({
    'data-sort-index': index,
    'data-drag': drag?.from === index ? 'source' : drag?.over === index ? (index > drag.from ? 'below' : 'above') : undefined,
  });

  return { handle, item };
}

export function UpDown({ name, index, count, onMove }: { name: string; index: number; count: number; onMove: (from: number, to: number) => void }) {
  return (
    <span className="updown">
      <button type="button" aria-label={`${name} 위로`} disabled={index === 0} onClick={() => onMove(index, index - 1)}>
        ↑
      </button>
      <button type="button" aria-label={`${name} 아래로`} disabled={index === count - 1} onClick={() => onMove(index, index + 1)}>
        ↓
      </button>
    </span>
  );
}
