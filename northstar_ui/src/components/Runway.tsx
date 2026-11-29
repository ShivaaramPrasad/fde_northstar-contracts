import type { CSSProperties } from 'react'
import { Link } from 'react-router-dom'
import { daysBetween, noticeText } from '../format'
import type { ContractListItem } from '../types'

/**
 * The notice-deadline runway: every contract in the list placed on a day axis.
 * Left of "today" is the overdue zone; the right edge is the end of the chosen window.
 */
export default function Runway({ asOf, windowDays, items }: { asOf: string; windowDays: number; items: ContractListItem[] }) {
  const placed = items.map(c => ({ c, days: daysBetween(asOf, c.notice_deadline) }))
  const min = Math.min(-14, ...placed.map(p => p.days - 3))
  const max = windowDays
  const span = max - min
  const pos = (d: number) => ((d - min) / span) * 100

  // Stack markers that would overlap into separate lanes.
  const lanes: number[] = []
  const markers = [...placed].sort((a, b) => a.days - b.days).map(p => {
    const x = pos(p.days)
    let lane = lanes.findIndex(lastX => x - lastX > 13)
    if (lane === -1) { lane = lanes.length; lanes.push(x) } else lanes[lane] = x
    return { ...p, x, lane }
  })
  const laneCount = Math.max(1, lanes.length)
  const LANE = 52, MARKER = 40
  const trackHeight = laneCount * LANE + 20
  const step = max <= 30 ? 7 : max <= 60 ? 14 : 30
  const ticks = [0]
  for (let t = step; t <= max - step / 2; t += step) ticks.push(t)
  ticks.push(max)

  return (
    <figure className="runway" aria-label={`Notice deadlines over the next ${windowDays} days`}>
      <div className="runway-track" style={{ height: `${trackHeight}px` }}>
        <div className="runway-overdue" style={{ width: `${pos(0)}%` }}><span>Past notice</span></div>
        <div className="runway-today" style={{ left: `${pos(0)}%` }}><span>Today</span></div>
        {markers.map(({ c, days, x, lane }) => (
          <Link key={c.id} to={`/contracts/${c.id}`}
                className={`runway-marker ${days < 0 ? 'is-overdue' : 'is-due'}`}
                style={{ left: `${x}%`, top: `${lane * LANE + 12}px`,
                         '--drop': `${trackHeight - (lane * LANE + 12) - MARKER}px` } as CSSProperties}
                aria-label={`${c.contract_code}, ${c.supplier_name}: ${noticeText(days)}`}>
            <strong>{c.contract_code}</strong>
            <span>{days < 0 ? `${-days}d late` : days === 0 ? 'today' : `${days}d`}</span>
          </Link>
        ))}
      </div>
      <div className="runway-axis" aria-hidden="true">
        {ticks.map(t => (
          <span key={t} style={{ left: `${pos(t)}%` }}>{t === 0 ? '0' : `+${t}`}</span>
        ))}
      </div>
      <figcaption>Days until each contract's notice deadline. Select a contract to open it.</figcaption>
    </figure>
  )
}
