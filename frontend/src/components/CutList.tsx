'use client'

export interface SegmentItem {
  id: number
  start_ms: number
  end_ms: number
  text: string
  action: 'manter' | 'cortar'
  motivo: string
  score: number
}

interface Props {
  segments: SegmentItem[]
  onChange: (segments: SegmentItem[]) => void
}

function msToTimestamp(ms: number): string {
  const totalS = Math.floor(ms / 1000)
  const m = Math.floor(totalS / 60).toString().padStart(2, '0')
  const s = (totalS % 60).toString().padStart(2, '0')
  return `${m}:${s}`
}

export default function CutList({ segments, onChange }: Props) {
  function toggle(id: number) {
    onChange(
      segments.map((s) =>
        s.id === id ? { ...s, action: s.action === 'manter' ? 'cortar' : 'manter' } : s
      )
    )
  }

  const cuts = segments.filter((s) => s.action === 'cortar')
  const totalCutS = cuts.reduce((acc, s) => acc + (s.end_ms - s.start_ms), 0) / 1000

  return (
    <div className="flex flex-col gap-3">
      {/* Summary bar */}
      <div className="flex gap-6 text-sm px-1">
        <span className="text-zinc-400">
          <span className="text-white font-semibold">{segments.length}</span> segmentos
        </span>
        <span className="text-red-400">
          <span className="font-semibold">{cuts.length}</span> cortes
        </span>
        <span className="text-zinc-500">{totalCutS.toFixed(1)}s removidos</span>
      </div>

      {/* Segment rows */}
      <div className="flex flex-col gap-1 max-h-[60vh] overflow-y-auto pr-1">
        {segments.map((seg) => {
          const isCut = seg.action === 'cortar'
          return (
            <div
              key={seg.id}
              className={`flex items-start gap-3 rounded-lg p-3 text-sm transition-colors
                ${isCut ? 'bg-red-950/40 border border-red-900/40' : 'bg-zinc-900 border border-zinc-800'}`}
            >
              {/* Timestamp */}
              <span className="text-zinc-500 font-mono text-xs shrink-0 mt-0.5 w-12">
                {msToTimestamp(seg.start_ms)}
              </span>

              {/* Text + motivo */}
              <div className="flex-1 min-w-0">
                <p className={`leading-snug ${isCut ? 'line-through text-zinc-500' : 'text-zinc-200'}`}>
                  {seg.text}
                </p>
                {isCut && seg.motivo && (
                  <p className="text-xs text-red-400 mt-0.5">{seg.motivo}</p>
                )}
              </div>

              {/* Toggle button */}
              <button
                onClick={() => toggle(seg.id)}
                className={`shrink-0 text-xs px-2 py-1 rounded font-medium transition-colors
                  ${isCut
                    ? 'bg-red-900/60 text-red-300 hover:bg-green-900/60 hover:text-green-300'
                    : 'bg-zinc-800 text-zinc-400 hover:bg-red-900/60 hover:text-red-300'
                  }`}
              >
                {isCut ? 'restaurar' : 'cortar'}
              </button>
            </div>
          )
        })}
      </div>
    </div>
  )
}
