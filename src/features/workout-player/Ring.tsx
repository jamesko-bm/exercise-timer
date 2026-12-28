import { useState } from 'react';
import type { TimerStyle } from '../../types';

interface Props {
  label: string;
  tone: 'work' | 'rest';
  text: string;
  /** 이번 단계의 전체 시간과 남은 시간(초) */
  total: number;
  left: number;
  variant: TimerStyle;
}

// 상자 하나는 1초. 2분을 넘으면 상자가 너무 작아져 여러 초를 한 칸으로 묶는다.
const MAX_BOXES = 120;

function boxes(total: number, left: number) {
  const unit = Math.max(1, Math.ceil(total / MAX_BOXES));
  return {
    count: Math.max(1, Math.ceil(total / unit)),
    lit: Math.ceil(left / unit),
    level: left <= 5 ? 'red' : left <= 10 ? 'yellow' : 'green',
  };
}

export function Ring({ label, tone, text, total, left, variant }: Props) {
  const bar = boxes(total, left);
  return (
    <div className={`ring ${tone} style-${variant}`} role="timer" aria-label={`${label} ${text}`}>
      {variant === 'ring' ? <Circle text={text} label={label} {...bar} /> : <Board text={text} label={label} {...bar} variant={variant} />}
    </div>
  );
}

type Boxes = ReturnType<typeof boxes>;

function Circle({ label, text, count, lit, level }: { label: string; text: string } & Boxes) {
  // 둘레를 칸 수로 나눈 너비(틈 포함)
  const width = Math.min(12, ((2 * Math.PI * 89) / count) * 0.7);
  return (
    <>
      <svg viewBox="0 0 200 200" aria-hidden="true">
        <circle cx="100" cy="100" r="78" className="ring-bg" />
        <g className={`segments level-${level}`} data-testid="time-bar">
          {Array.from({ length: count }, (_, i) => (
            <line key={i} x1="100" y1="2" x2="100" y2="19" strokeWidth={width} transform={`rotate(${((i + 0.5) * 360) / count} 100 100)`} className={i < lit ? 'on' : 'off'} />
          ))}
        </g>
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

/** 플립 시계·디지털: 숫자판 + 남은 시간 상자 */
function Board({ label, text, count, lit, level, variant }: { label: string; text: string; variant: 'flip' | 'digital' } & Boxes) {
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
      <span className={`board-bar segments level-${level}`} data-testid="time-bar" style={{ gridTemplateColumns: `repeat(${count}, 1fr)`, columnGap: count > 60 ? '1px' : count > 30 ? '2px' : undefined }} aria-hidden="true">
        {Array.from({ length: count }, (_, i) => (
          <i key={i} className={i < lit ? 'on' : 'off'} />
        ))}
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
