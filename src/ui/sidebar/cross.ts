// When a tab's cross is there to press, on the column's rows and on the tabs
// across the top. Oriel parts from Search for Mac here, on purpose (carpa,
// 0.1.41, after tabs were closed by clicks meant to switch to them): on a
// tab you aren't on, the cross waits CROSS_DWELL of the pointer on it, as the
// column of icons' does, so a click anywhere on it, where the cross would be
// too, picks it. Don't bring Search's cross-at-once back for parity.

import { createSignal, onCleanup } from 'solid-js'
import { state } from '../lib/store'

/** How long the pointer stays on a tab before its cross shows
 * (SideIcons.swift IconTile.crossDwell, Search 1.0.22). */
export const CROSS_DWELL = 500

/** Closes in a row: where the pointer was when a tab went by its cross, and
 * the tab that came under it since. That tab has its cross at once, so tab
 * after tab can be closed without moving; once the pointer goes to another
 * tab, the wait is back. */
const [run, setRun] = createSignal<{ x: number; y: number; tab?: string } | null>(null)
/** How far the pointer may drift on the closed tab and still be where it closed. */
const STILL = 4
/** A tab entered within this of the last move came under the pointer (a hand at rest, a scaled screen). */
const SAME = 2
const near = (e: MouseEvent, p: { x: number; y: number }, by: number) => Math.abs(e.screenX - p.x) <= by && Math.abs(e.screenY - p.y) <= by

/** Where the pointer was at its last move. A tab entered there came under a
 * still pointer (rows closing up); entered anywhere else, the pointer moved
 * onto it (its enter comes before the move's own event). */
let last = { x: NaN, y: NaN }
const keep = (e: MouseEvent) => { last = { x: e.screenX, y: e.screenY } }
window.addEventListener('pointermove', keep, true)
window.addEventListener('pointerdown', keep, true)

/** A tab closed with its cross (its click). */
export function closedByCross(e: MouseEvent): void {
  keep(e)
  setRun({ x: e.screenX, y: e.screenY })
}

// Moved off the tabs (the column's empty end, say), the run is over; moves on
// a tab are the tab's to judge (crossWait).
window.addEventListener('pointermove', e => {
  const r = run()
  if (r && !(e.target as Element | null)?.closest?.('[data-tab]') && !near(e, r, STILL)) setRun(null)
}, true)
// Out of the interface altogether (onto the page, out of the window).
window.addEventListener('pointerout', e => { if (!e.relatedTarget && run()) setRun(null) }, true)

/** The tab the last close left the pointer on is gone (or there was none). */
const firstSince = (r: { tab?: string }) => !r.tab || !state.tabs.some(t => t.id === r.tab)

/** A tab's wait for its cross: `atOnce` on the tab you were on as the pointer
 * came (or the one that slid under it in a run of closes), `waited` once the
 * pointer has stayed CROSS_DWELL. Leaving starts it over. Whether the pointer
 * is on it now is the CSS's `:hover`, true as rows move under a still one. */
export function crossWait(id: () => string, live: () => boolean) {
  const [came, setCame] = createSignal(false)
  const [waited, setWaited] = createSignal(false)
  let over = false
  let timer = 0
  // How the pointer is on this tab, for the run: 'enter' (moved onto it, or
  // it came under a still pointer), 'move' (moving on it after its enter),
  // 'slid' (a move with no enter before: it had come under the pointer).
  const reach = (e: PointerEvent, how: 'enter' | 'move' | 'slid') => {
    const r = run()
    if (!r || r.tab === id()) return
    const joins = firstSince(r) && (how === 'slid' || (how === 'enter' ? near(e, last, SAME) : near(e, r, STILL)))
    setRun(joins ? { ...r, tab: id() } : null)
  }
  const arrive = (e: PointerEvent, how: 'enter' | 'slid') => {
    clearTimeout(timer)
    over = true
    setCame(live())
    setWaited(false)
    timer = window.setTimeout(() => setWaited(true), CROSS_DWELL)
    reach(e, how)
  }
  // Left by a pointer that moved, the run is over too; a tab moving away
  // from under a still one leaves it be.
  const leave = (e: PointerEvent) => {
    clearTimeout(timer)
    over = false
    setCame(false)
    setWaited(false)
    if (run() && !near(e, last, SAME)) setRun(null)
  }
  onCleanup(() => clearTimeout(timer))
  const inRun = () => {
    const r = run()
    return !!r && (r.tab === id() || firstSince(r))
  }
  return {
    on: {
      onPointerEnter: (e: PointerEvent) => arrive(e, 'enter'),
      onPointerMove: (e: PointerEvent) => (over ? reach(e, 'move') : arrive(e, 'slid')),
      onPointerLeave: leave,
    },
    atOnce: () => (came() && live()) || inRun(),
    waited,
  }
}
