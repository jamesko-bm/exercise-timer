interface Props {
  label: string;
  tone: 'work' | 'rest';
  text: string;
  ratio: number;
}

export function Ring({ label, tone, text, ratio }: Props) {
  const r = 88;
  const length = 2 * Math.PI * r;
  return (
    <div className={`ring ${tone}`} role="timer" aria-label={`${label} ${text}`}>
      <svg viewBox="0 0 200 200" aria-hidden="true">
        <circle cx="100" cy="100" r={r} className="ring-bg" />
        <circle
          cx="100"
          cy="100"
          r={r}
          className="ring-fg"
          strokeDasharray={length}
          strokeDashoffset={length * (1 - Math.max(0, Math.min(1, ratio)))}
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
    </div>
  );
}
