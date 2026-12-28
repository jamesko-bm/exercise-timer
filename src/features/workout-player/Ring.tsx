import { useState } from 'react';
import type { TimerStyle } from '../../types';

interface Props {
  label: string;
  tone: 'work' | 'rest';
  text: string;
  ratio: number;
  variant: TimerStyle;
}

export function Ring({ label, tone, text, ratio, variant }: Props) {
  const clamped = Math.max(0, Math.min(1, ratio));
  return (
    <div className={`ring ${tone} style-${variant}`} role="timer" aria-label={`${label} ${text}`}>
      {variant === 'ring' ? <Circle text={text} label={label} ratio={clamped} /> : <Board text={text} label={label} ratio={clamped} variant={variant} />}
    </div>
  );
}

function Circle({ label, text, ratio }: { label: string; text: string; ratio: number }) {
  const r = 88;
  const length = 2 * Math.PI * r;
  return (
    <>
      <svg viewBox="0 0 200 200" aria-hidden="true">
        <circle cx="100" cy="100" r={r} className="ring-bg" />
        <circle
          cx="100"
          cy="100"
          r={r}
          className="ring-fg"
          strokeDasharray={length}
          strokeDashoffset={length * (1 - ratio)}
          transform="rotate(-90 100 100)"
        />
      </svg>
      <div className="ring-text">
        <span className="ring-label" data-testid="phase">
          {label}
        </span>
        <span className={`ring-time ${text.length > 3 ? 'long' : ''}`} data-testid="time">
          {text}
        </span>
      </div>
    </>
  );
}

/** 플립 시계·디지털: 숫자판 + 남은 시간 막대 */
function Board({ label, text, ratio, variant }: { label: string; text: string; ratio: number; variant: 'flip' | 'digital' }) {
  const chars = [...text];
  return (
    <div className="board">
      <span className="ring-label" data-testid="phase">
        {label}
      </span>
      <span className="visually-hidden" data-testid="time">
        {text}
      </span>
      <span className={`digits ${text.length > 3 ? 'long' : ''}`} aria-hidden="true">
        {chars.map((c, i) => {
          // 오른쪽 자리 기준 key: 자릿수가 바뀌어도 같은 자리의 숫자판이 유지된다
          const key = chars.length - i;
          if (c === ':') return <span key={key} className="colon">:</span>;
          return variant === 'flip' ? <FlipDigit key={key} value={c} /> : <SegmentDigit key={key} value={c} />;
        })}
      </span>
      <span className="board-bar" aria-hidden="true">
        <span style={{ width: `${ratio * 100}%` }} />
      </span>
    </div>
  );
}

function FlipDigit({ value }: { value: string }) {
  const [shown, setShown] = useState({ current: value, previous: value });
  if (value !== shown.current) setShown({ current: value, previous: shown.current });
  const { current, previous } = shown;
  const half = (side: 'top' | 'bottom', digit: string, extra = '') => (
    <span className={`half ${side} ${extra}`}>
      <b>{digit}</b>
    </span>
  );
  return (
    <span className="flip">
      {half('top', current)}
      {half('bottom', previous)}
      {/* key 를 바꿔 숫자가 달라질 때마다 넘김 동작을 다시 시작한다 */}
      {current !== previous && (
        <span key={current}>
          {half('top', previous, 'flap-top')}
          {half('bottom', current, 'flap-bottom')}
        </span>
      )}
    </span>
  );
}

// 7세그먼트: a(위) b(오른쪽 위) c(오른쪽 아래) d(아래) e(왼쪽 아래) f(왼쪽 위) g(가운데)
const SEGMENTS: Record<string, string> = {
  '0': 'abcdef', '1': 'bc', '2': 'abged', '3': 'abgcd', '4': 'fgbc',
  '5': 'afgcd', '6': 'afgedc', '7': 'abc', '8': 'abcdefg', '9': 'abfgcd',
};
const across = (y: number) => `M10 ${y}l5 -5h30l5 5l-5 5h-30z`;
const down = (x: number, y: number) => `M${x} ${y}l5 5v31l-5 5l-5 -5v-31z`;
const PATHS = {
  a: across(7), g: across(50), d: across(93),
  f: down(8, 8), b: down(52, 8), e: down(8, 51), c: down(52, 51),
};

function SegmentDigit({ value }: { value: string }) {
  return (
    <svg className="segment" viewBox="0 0 60 100">
      {Object.entries(PATHS).map(([name, d]) => (
        <path key={name} d={d} className={SEGMENTS[value]?.includes(name) ? 'on' : 'off'} />
      ))}
    </svg>
  );
}
