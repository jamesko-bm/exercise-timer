import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react';
import { Modal } from './ui';

/** 다이얼 한 칸의 높이(px). styles.css 의 .wheel 과 같아야 한다. */
const ROW = 56;
const pad = (n: number) => String(n).padStart(2, '0');
export const formatHms = (sec: number) => `${pad(Math.floor(sec / 3600))}:${pad(Math.floor(sec / 60) % 60)}:${pad(sec % 60)}`;

/** 위아래로 돌려 0~count-1 을 고르는 다이얼. 값이 3개 이상이면 끝에서 처음으로 이어진다. */
function Wheel({ label, value, count, onChange }: { label: string; value: number; count: number; onChange: (v: number) => void }) {
  const wrap = count > 2;
  const fit = (n: number) => (wrap ? ((n % count) + count) % count : Math.min(count - 1, Math.max(0, n)));
  const [shift, setShift] = useState(0);
  const element = useRef<HTMLDivElement>(null);
  const current = useRef(value);
  current.current = value;
  const drag = useRef<{ y: number; from: number; moved: boolean; lastY: number; lastAt: number; speed: number } | null>(null);
  const spin = useRef(0);
  const typed = useRef({ text: '', at: 0 });

  const set = (n: number) => {
    current.current = fit(n);
    onChange(current.current);
  };
  const stop = () => cancelAnimationFrame(spin.current);
  useEffect(() => stop, []);

  /** 칸 단위의 실수 위치를 값과 남는 픽셀로 나눠 반영한다. */
  const place = (position: number) => {
    const bounded = wrap ? position : Math.min(count - 1, Math.max(0, position));
    const nearest = Math.round(bounded);
    set(nearest);
    setShift((nearest - bounded) * ROW);
  };

  useEffect(() => {
    const node = element.current;
    if (!node) return;
    let rest = 0;
    // React 의 onWheel 은 passive 라 화면 스크롤을 막을 수 없다
    const turn = (e: WheelEvent) => {
      e.preventDefault();
      stop();
      rest += e.deltaMode === 1 ? e.deltaY * 40 : e.deltaY;
      const steps = Math.trunc(rest / 40);
      if (!steps) return;
      rest -= steps * 40;
      set(current.current + Math.sign(steps));
    };
    node.addEventListener('wheel', turn, { passive: false });
    return () => node.removeEventListener('wheel', turn);
  });

  const down = (e: PointerEvent<HTMLDivElement>) => {
    stop();
    element.current?.focus();
    e.currentTarget.setPointerCapture(e.pointerId);
    drag.current = { y: e.clientY, from: current.current, moved: false, lastY: e.clientY, lastAt: e.timeStamp, speed: 0 };
    setShift(0);
  };
  const move = (e: PointerEvent<HTMLDivElement>) => {
    const d = drag.current;
    if (!d) return;
    if (Math.abs(e.clientY - d.y) > 6) d.moved = true;
    if (!d.moved) return;
    const gap = e.timeStamp - d.lastAt;
    if (gap > 0) d.speed = (d.lastY - e.clientY) / ROW / gap;
    d.lastY = e.clientY;
    d.lastAt = e.timeStamp;
    place(d.from + (d.y - e.clientY) / ROW);
  };
  const up = (e: PointerEvent<HTMLDivElement>) => {
    const d = drag.current;
    drag.current = null;
    if (!d) return;
    if (!d.moved) {
      // 눌렀다 떼기: 위 숫자면 -1, 아래 숫자면 +1
      const row = Math.floor((e.clientY - e.currentTarget.getBoundingClientRect().top) / ROW);
      if (row !== 1) set(current.current + (row < 1 ? -1 : 1));
      return;
    }
    let speed = e.timeStamp - d.lastAt > 80 ? 0 : d.speed;
    let position = d.from + (d.y - e.clientY) / ROW;
    let before = performance.now();
    // 빠르게 튕기면 조금 더 돌다가 멈춘다
    const glide = (now: number) => {
      const gap = Math.min(now - before, 40);
      before = now;
      position += speed * gap;
      speed *= 0.995 ** gap;
      if (Math.abs(speed) < 0.004 || (!wrap && (position <= 0 || position >= count - 1))) {
        place(Math.round(position));
        return;
      }
      place(position);
      spin.current = requestAnimationFrame(glide);
    };
    spin.current = requestAnimationFrame(glide);
  };

  const key = (e: KeyboardEvent) => {
    const jump: Record<string, number> = { ArrowUp: 1, ArrowDown: -1, PageUp: 10, PageDown: -10 };
    if (/^\d$/.test(e.key)) {
      const joined = e.timeStamp - typed.current.at < 1500 ? typed.current.text + e.key : e.key;
      const text = Number(joined) < count ? joined : e.key;
      typed.current = { text, at: e.timeStamp };
      if (Number(text) < count) set(Number(text));
    } else {
      typed.current = { text: '', at: 0 };
      if (e.key === 'Home') set(0);
      else if (e.key === 'End') set(count - 1);
      else if (jump[e.key]) set(current.current + jump[e.key]!);
      else return;
    }
    stop();
    setShift(0);
    e.preventDefault();
  };

  const around = (offset: number) => {
    const n = value + offset;
    return wrap || (n >= 0 && n < count) ? pad(fit(n)) : '';
  };

  return (
    <div
      ref={element}
      className="wheel"
      role="spinbutton"
      tabIndex={0}
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={count - 1}
      aria-valuenow={value}
      onPointerDown={down}
      onPointerMove={move}
      onPointerUp={up}
      onPointerCancel={() => {
        drag.current = null;
        setShift(0);
      }}
      onKeyDown={key}
    >
      <div style={{ transform: `translateY(${shift - ROW}px)` }} aria-hidden="true">
        {[-2, -1, 0, 1, 2].map((offset) => (
          <span key={offset} className={offset === 0 ? 'on' : undefined}>
            {around(offset)}
          </span>
        ))}
      </div>
    </div>
  );
}

function TimePicker({ label, value, min, max, onDone, onClose }: { label: string; value: number; min: number; max: number; onDone: (v: number) => void; onClose: () => void }) {
  const [hours, setHours] = useState(Math.floor(value / 3600));
  const [minutes, setMinutes] = useState(Math.floor(value / 60) % 60);
  const [seconds, setSeconds] = useState(value % 60);
  const total = hours * 3600 + minutes * 60 + seconds;
  const ok = total >= min && total <= max;
  return (
    <Modal title={label} onClose={onClose}>
      <div className="dial">
        <span>시간</span>
        <span />
        <span>분</span>
        <span />
        <span>초</span>
        <Wheel label="시간" value={hours} count={Math.floor(max / 3600) + 1} onChange={setHours} />
        <b aria-hidden="true">:</b>
        <Wheel label="분" value={minutes} count={60} onChange={setMinutes} />
        <b aria-hidden="true">:</b>
        <Wheel label="초" value={seconds} count={60} onChange={setSeconds} />
      </div>
      <p className="dial-note" role="status">
        {ok ? formatHms(total) : `${formatHms(min)} ~ ${formatHms(max)} 사이로 맞춰 주세요.`}
      </p>
      <div className="actions">
        <button type="button" onClick={onClose}>
          취소
        </button>
        <button type="button" className="primary" disabled={!ok} onClick={() => onDone(total)}>
          확인
        </button>
      </div>
    </Modal>
  );
}

/** 현재 시간을 보여 주는 버튼. 누르면 시·분·초 다이얼이 열린다. */
export function TimeDial({ label, value, min, max, onChange }: { label: string; value: number; min: number; max: number; onChange: (v: number) => void }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" className="time-button" aria-label={label} onClick={() => setOpen(true)}>
        {formatHms(value)}
      </button>
      {open && (
        <TimePicker
          label={label}
          value={value}
          min={min}
          max={max}
          onClose={() => setOpen(false)}
          onDone={(v) => {
            onChange(v);
            setOpen(false);
          }}
        />
      )}
    </>
  );
}
