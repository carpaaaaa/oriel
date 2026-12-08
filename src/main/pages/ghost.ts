// The floating video's way home (studio/06 §3.5; Float.swift land). Coming
// back to its tab, the little window vanished in its corner while the page
// came up under a flat cover somewhere else, with nothing tying the two
// together (carpa, 29 Nov 2026: the way back from the floating video looked
// awful). Now a picture of its last frame takes the little window's place,
// in a clear window of its own above everything, and flies into the video's
// place in the page while the page comes in around it; there it fades into
// the video already playing underneath. The picture moves by transform, on
// the glide spring (tokens.css --ease-glide), so it keeps the screen's pace
// whatever the page below is doing.
// Owned by the pages module.

import { BaseWindow, WebContentsView, screen, type NativeImage } from 'electron'
import type { Rect } from '../../shared/state'
import { keepOnPage } from '../views/guard'
import { win32 } from '../win/user32'

/** Its page: a picture that is put, flown, faded. Driven through executeJavaScript. */
const PAGE = `<!doctype html><meta charset=utf-8><title>Floating video</title><style>
html,body{margin:0;height:100%;overflow:hidden;background:transparent}
#g{position:absolute;left:0;top:0;transform-origin:0 0;overflow:hidden;background:#000;opacity:0;will-change:transform,opacity}
#g img{display:block;width:100%;height:100%}
</style><div id=g><img id=i alt=""></div><script>
const g = document.getElementById('g'), img = document.getElementById('i')
const SHADOW = '0 8px 28px rgba(0,0,0,.28)', NONE = '0 0 0 rgba(0,0,0,0)'
const frames = n => new Promise(r => { const f = k => k <= 0 ? r() : requestAnimationFrame(() => f(k - 1)); f(n) })
// now: where it rests; goal and moving: where it flies, and the promise of getting there.
let now = null, goal = null, moving = null
const box = r => { g.style.left = r.x + 'px'; g.style.top = r.y + 'px'; g.style.width = r.w + 'px'; g.style.height = r.h + 'px' }
const stop = () => { for (const a of g.getAnimations()) a.cancel() }
const near = (a, b) => Math.abs(a.x - b.x) < 1.5 && Math.abs(a.y - b.y) < 1.5 && Math.abs(a.w - b.w) < 1.5 && Math.abs(a.h - b.h) < 1.5
window.put = async (src, r, radius) => {
  stop(); g.style.opacity = '0'; g.style.transform = 'none'; g.style.transformOrigin = '0 0'
  img.src = src
  try { await img.decode() } catch {}
  box(r); g.style.borderRadius = radius + 'px'; g.style.boxShadow = SHADOW
  now = { ...r, radius }; goal = null; moving = null
  await frames(1)
  g.style.opacity = '1'
  await frames(2)
  return true
}
// To a rectangle of this window, from where it rests or, mid-flight, from where it is.
window.fly = (to, radius, ms, easing) => {
  if (moving && goal && near(goal, to)) return moving
  let from = now, shadow = SHADOW
  if (moving && goal) {
    const b = g.getBoundingClientRect()
    from = { x: b.left, y: b.top, w: b.width, h: b.height, radius: goal.radius }
    shadow = getComputedStyle(g).boxShadow || NONE
  }
  if (!from) return Promise.resolve(false)
  stop()
  goal = { ...to, radius }
  box(to); g.style.transform = 'none'; g.style.borderRadius = radius + 'px'; g.style.boxShadow = 'none'
  const sx = Math.max(0.01, from.w / Math.max(1, to.w)), sy = Math.max(0.01, from.h / Math.max(1, to.h))
  const a = g.animate([
    { transform: 'translate(' + (from.x - to.x) + 'px,' + (from.y - to.y) + 'px) scale(' + sx + ',' + sy + ')',
      borderRadius: (from.radius / sx) + 'px / ' + (from.radius / sy) + 'px', boxShadow: shadow },
    { transform: 'none', borderRadius: radius + 'px', boxShadow: NONE },
  ], { duration: ms, easing })
  // There to the eye well before the spring's tail settles: it says so then,
  // so the still gives way to the live video without lingering on it.
  const mine = new Promise(res => {
    const soon = setTimeout(() => res(true), ms * 0.62)
    a.finished.then(() => { clearTimeout(soon); res(true) }, () => { clearTimeout(soon); res(false) })
  })
  a.finished.then(() => { if (moving === mine) { now = { ...to, radius }; moving = null; goal = null } }, () => {})
  moving = mine
  return mine
}
window.fade = async (ms, shrink) => {
  const b = g.getBoundingClientRect()
  stop()
  box({ x: b.left, y: b.top, w: b.width, h: b.height }); g.style.transform = 'none'; g.style.transformOrigin = '50% 50%'
  const a = g.animate([{ opacity: 1, transform: 'none' }, { opacity: 0, transform: shrink ? 'scale(.96)' : 'none' }], { duration: ms, easing: 'ease-out', fill: 'forwards' })
  // Its end, or its time: a window that draws no frames never ends an animation.
  await Promise.race([a.finished.catch(() => {}), new Promise(r => setTimeout(r, ms + 80))])
  stop(); g.style.opacity = '0'; g.style.transformOrigin = '0 0'; now = null; goal = null; moving = null
  return true
}
window.clear = () => { stop(); g.style.opacity = '0'; now = null; goal = null; moving = null; img.removeAttribute('src'); return true }
</script>`

/** --ease-glide (tokens.css), the spring things that move ride on. */
const GLIDE_EASE = 'linear(0, 0.0530, 0.1737, 0.3204, 0.4674, 0.6003, 0.7126, 0.8026, 0.8716, 0.9223, 0.9579, 0.9817, 0.9967, 1.0053, 1.0096, 1.0110, 1.0108, 1.0096, 1.0080, 1.0064, 1.0048, 1.0035, 1.0024, 1.0016, 1)'
const GLIDE_MS = 467
/** Saving power (motion.light): a short ease-out instead of the spring. */
const LIGHT_MS = 220

/** Windows' own fade as a window opens or closes, which this window must never have. */
const DWMWA_TRANSITIONS_FORCEDISABLED = 3

let win: BaseWindow | null = null
let view: WebContentsView | null = null
let loaded: Promise<boolean> | null = null
/** Where the ghost window is on the screen while it shows. */
let origin = { x: 0, y: 0 }
let flight = 0
let rest: NodeJS.Timeout | null = null
/** A video floats: the window stays made for its landing, however long it floats. */
let wanted = false
// n tells one flight from the last (the bench: two landings alike read the same).
let lastFlight: { n: number; from: Rect; to: Rect | null; how: string; why?: string } | null = null

/** The window and its page, made ahead of time (when a video floats out), so
 * coming back never waits for them. */
export function ghostReady(): Promise<boolean> {
  wanted = true
  if (rest) { clearTimeout(rest); rest = null }
  if (win && !win.isDestroyed() && loaded) return loaded
  win = new BaseWindow({
    x: 0, y: 0, width: 64, height: 64, frame: false, transparent: true, show: false, focusable: false, skipTaskbar: true,
    resizable: false, minimizable: false, maximizable: false, fullscreenable: false, hasShadow: false, title: 'Floating video',
    ...(process.platform === 'win32' ? { type: 'toolbar', thickFrame: false } : {}),
  } as Electron.BaseWindowConstructorOptions)
  win.setAlwaysOnTop(true, process.platform === 'win32' ? 'screen-saver' : 'floating')
  win.setIgnoreMouseEvents(true)
  noFade(win)
  view = new WebContentsView({ webPreferences: { sandbox: true, contextIsolation: true, nodeIntegration: false, javascript: true, backgroundThrottling: false } })
  view.setBackgroundColor('#00000000')
  keepOnPage(view.webContents)
  win.contentView.addChildView(view)
  view.setBounds({ x: 0, y: 0, width: 64, height: 64 })
  const w = win
  w.on('closed', () => { if (win === w) { win = null; view = null; loaded = null } })
  loaded = view.webContents.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(PAGE)).then(() => true, () => false)
  return loaded
}

/** No fade of Windows' own as `w` shows, hides or closes (it would show the
 * window's last picture fading where it was, beside the one flying away). */
export function noFade(w: BaseWindow): void {
  const api = process.platform === 'win32' ? win32() : null
  if (api && !w.isDestroyed()) { try { api.dwmSet(api.hwnd(w.getNativeWindowHandle()), DWMWA_TRANSITIONS_FORCEDISABLED, 1) } catch {} }
}

const within = (p: Promise<unknown>, ms: number): Promise<unknown> => Promise.race([p.catch(() => null), new Promise(r => setTimeout(r, ms))])

const run = <T>(js: string): Promise<T> => (view && !view.webContents.isDestroyed() ? view.webContents.executeJavaScript(js, true) as Promise<T> : Promise.reject(new Error('no ghost')))

/** Shows `image` exactly over `from` (on the screen), in a window that also
 * covers `room` (where it will fly to), on `room`'s screen. True once it is drawn. */
export async function ghostShow(image: NativeImage, from: Rect, room: Rect, radius: number): Promise<boolean> {
  if (!(await ghostReady()) || !win || win.isDestroyed() || !view) return false
  const id = ++flight
  // The window: the room and the little window together, kept to the room's screen
  // (a little window on another screen comes in from that side).
  const area = screen.getDisplayMatching(room).bounds
  const x0 = Math.max(area.x, Math.min(room.x, from.x)), y0 = Math.max(area.y, Math.min(room.y, from.y))
  const x1 = Math.min(area.x + area.width, Math.max(room.x + room.width, from.x + from.width))
  const y1 = Math.min(area.y + area.height, Math.max(room.y + room.height, from.y + from.height))
  const bounds = { x: Math.round(x0), y: Math.round(y0), width: Math.max(1, Math.round(x1 - x0)), height: Math.max(1, Math.round(y1 - y0)) }
  origin = { x: bounds.x, y: bounds.y }
  win.setBounds(bounds)
  view.setBounds({ x: 0, y: 0, width: bounds.width, height: bounds.height })
  const src = 'data:image/jpeg;base64,' + image.toJPEG(88).toString('base64')
  const r = { x: from.x - origin.x, y: from.y - origin.y, w: from.width, h: from.height }
  if (!win.isVisible()) win.showInactive()
  lastFlight = { n: id, from, to: null, how: 'shown' }
  const drawn = await run<boolean>(`put(${JSON.stringify(src)}, ${JSON.stringify(r)}, ${radius})`).catch(() => false)
  return drawn && id === flight
}

/** Flies the picture to `to` (on the screen) with that corner; again with
 * another place, it turns there from wherever it is. Resolves when it is there. */
export function ghostFly(to: Rect, radius: number, light: boolean): Promise<boolean> {
  const id = flight
  if (lastFlight) lastFlight = { ...lastFlight, to, how: 'flying' }
  const r = { x: to.x - origin.x, y: to.y - origin.y, w: to.width, h: to.height }
  return run<boolean>(`fly(${JSON.stringify(r)}, ${radius}, ${light ? LIGHT_MS : GLIDE_MS}, ${JSON.stringify(light ? 'cubic-bezier(0, 0, .58, 1)' : GLIDE_EASE)})`)
    // Its page gone: never a still left hanging over the screen.
    .then(ok => ok && id === flight, () => { if (id === flight) ghostHide(true); return false })
}

/** Why the still didn't fly where it was going (for the bench). */
export function ghostWhy(why: string): void { if (lastFlight) lastFlight.why = lastFlight.why ? `${lastFlight.why}; ${why}` : why }

/** Landed on the video playing in the page: the picture fades into it, and goes. */
export async function ghostLand(): Promise<void> {
  const id = flight
  if (lastFlight) lastFlight.how = 'landed'
  await within(run('fade(140, false)'), 600)
  if (id === flight) ghostHide(true)
}

/** Nowhere to go (the video gone from the page, out of sight): it fades where it is. */
export async function ghostFade(): Promise<void> {
  const id = flight
  if (lastFlight) lastFlight.how = 'faded'
  await within(run('fade(160, true)'), 600)
  if (id === flight) ghostHide(true)
}

/** Put away at once. done: nothing floats any more, so the window goes after
 * a while unless another video floats out (ghostReady) meanwhile. */
export function ghostHide(done = false): void {
  flight++
  if (done) wanted = false
  if (!win || win.isDestroyed()) return
  void run('clear()').catch(() => null).then(() => {
    if (!win || win.isDestroyed()) return
    win.hide()
    if (wanted || rest) return
    rest = setTimeout(() => { rest = null; if (!wanted && win && !win.isDestroyed() && !win.isVisible()) win.destroy() }, 30_000)
    rest.unref?.()
  })
}

/** For the bench. */
export function ghostInfo() {
  return { made: !!win && !win.isDestroyed(), visible: !!win && !win.isDestroyed() && win.isVisible(), bounds: win && !win.isDestroyed() ? win.getBounds() : null, last: lastFlight }
}
