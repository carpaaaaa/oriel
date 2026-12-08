// WebUSB (reported 7 Dec 2026: the NumWorks Workshop and Arduino tools
// loaded, but no chooser came up and the connection failed). Search on the
// Mac has no WebUSB, WebKit doesn't offer it: Oriel adds it anyway, as
// Chrome has it. navigator.usb.requestDevice() raises a chooser over the
// page, anchored as the site questions are (permissions.ts); a device
// chosen stays allowed for the site that asked, kept as `usb.<origin>`
// (vendor, product and serial number, as Chrome keeps it), and Settings ›
// Privacy lists it with Remove. A private tab keeps it only while it is
// open. A device with no serial number is allowed until it is unplugged or
// Oriel quits, as in Chrome: there is nothing to know it again by.
// Chromium's protected classes (audio, video, HID, mass storage, smart
// card, wireless) stay protected: no setUSBProtectedClassesHandler is set,
// so Electron keeps its own list, and Chromium's blocklist applies.

import { webContents as allContents, type Session, type WebContents } from 'electron'
import type { ID } from '../../shared/state'
import type { SavedUsbDevice, UsbAsk, UsbChoice } from '../../shared/modules/settings'
import { model } from '../model/model'
import { handle } from '../router'
import { need } from '../context'
import { onPageSession, runtimes } from '../views/tabs'
import { controllerFor, overlayFree, type WindowController } from '../views/window'
import { isInternal } from './internal'
import { originOf } from './permissions'
import { markSettings, settingsPart, showPanel, hidePanel } from './slice'

/** What is kept of a device: enough to know it again after a restart. */
export interface KeptDevice { vendorId: number; productId: number; serialNumber: string; name: string }

/** The fields of Electron's USBDevice this file reads (and the bench's fakes carry). */
export interface DeviceLike { deviceId?: string; vendorId: number; productId: number; serialNumber?: string; productName?: string; manufacturerName?: string }

const PREFIX = 'usb.'
const hex = (n: number) => (Number(n) || 0).toString(16).padStart(4, '0')
export const keyOf = (d: { vendorId: number; productId: number; serialNumber?: string }) => `${hex(d.vendorId)}:${hex(d.productId)}:${d.serialNumber ?? ''}`

/** The chooser's line for a device: its name, or its vendor and product ids. */
export function nameOf(d: DeviceLike): string {
  const name = (d.productName ?? '').trim()
  return name || `Unknown device (${hex(d.vendorId)}:${hex(d.productId)})`
}

// grants

/** Private stores' grants, by partition: gone with their last tab. */
const fleeting = new Map<string, Map<string, KeptDevice[]>>()
/** Each page session's partition, for its handlers. */
const partitions = new WeakMap<Session, string>()

const isPrivate = (partition: string) => partition.startsWith('shy-')

function kept(partition: string, origin: string): KeptDevice[] {
  if (isPrivate(partition)) return fleeting.get(partition)?.get(origin) ?? []
  const v = model.prefs[PREFIX + origin]
  return Array.isArray(v) ? (v as KeptDevice[]) : []
}

function keep(partition: string, origin: string, list: KeptDevice[]): void {
  if (isPrivate(partition)) {
    const m = fleeting.get(partition) ?? new Map<string, KeptDevice[]>()
    if (list.length) m.set(origin, list); else m.delete(origin)
    fleeting.set(partition, m)
    return
  }
  model.setPref(PREFIX + origin, list.length ? list : undefined)
}

/** Keeps a device chosen for a site. One without a serial number isn't kept:
 * Electron allows it itself until it is unplugged. */
export function grant(partition: string, origin: string, d: DeviceLike): boolean {
  const serialNumber = d.serialNumber ?? ''
  if (!origin || !serialNumber) return false
  const entry: KeptDevice = { vendorId: d.vendorId, productId: d.productId, serialNumber, name: nameOf(d) }
  const list = kept(partition, origin).filter(k => keyOf(k) !== keyOf(entry))
  keep(partition, origin, [...list, entry])
  return true
}

export function revoke(partition: string, origin: string, key: string): void {
  const list = kept(partition, origin)
  const left = list.filter(k => keyOf(k) !== key)
  if (left.length !== list.length) keep(partition, origin, left)
}

/** The device permission handler's answer: a USB device kept for this
 * origin. HID and serial ports Oriel doesn't offer. */
export function allowed(partition: string, deviceType: string, origin: string, d: DeviceLike): boolean {
  if (deviceType !== 'usb' || !d?.serialNumber) return false
  const key = keyOf(d)
  return kept(partition, originOf(origin)).some(k => keyOf(k) === key)
}

/** The devices sites may use, for Settings › Privacy (private ones never). */
export function savedDevices(): SavedUsbDevice[] {
  const out: SavedUsbDevice[] = []
  for (const [k, v] of Object.entries(model.prefs)) {
    if (!k.startsWith(PREFIX) || !Array.isArray(v)) continue
    for (const d of v as KeptDevice[]) out.push({ origin: k.slice(PREFIX.length), name: d.name, key: keyOf(d) })
  }
  return out.sort((a, b) => `${a.origin}|${a.name}`.localeCompare(`${b.origin}|${b.name}`))
}

export function forgetDevices(): void {
  for (const k of Object.keys(model.prefs)) if (k.startsWith(PREFIX) && Array.isArray(model.prefs[k])) model.setPref(k, undefined)
}

// the chooser

interface Pending {
  ask: UsbAsk
  win: ID
  partition: string
  origin: string
  contents: WebContents
  /** Every device Electron listed or added, by id (only these can be sent back). */
  devices: Map<string, DeviceLike>
  callback: (deviceId?: string) => void
}

const shown = new Map<ID, Pending>()
/** What was asked and answered, for the bench. */
export const chosen: { host: string; answer?: string; devices: number }[] = []
let counter = 0

export function usbIn(c: WindowController): UsbAsk | null { return shown.get(c.record.id)?.ask ?? null }

function tabOf(wc: WebContents | null | undefined): ID | null {
  if (!wc) return null
  for (const [id, rt] of runtimes) if (rt.contents === wc) return id
  return null
}

function hostOf(origin: string): string {
  try { return new URL(origin).hostname || 'This page' } catch { return 'This page' }
}

/** A page called requestDevice(): Electron's list, the frame asking, and
 * the callback that answers it (nothing: NotFoundError, as Chrome). */
export function choose(partition: string, wc: WebContents | null | undefined, frameOrigin: string, list: DeviceLike[], callback: (deviceId?: string) => void): void {
  const cancel = () => { try { callback() } catch {} }
  const tab = tabOf(wc)
  const win = tab ? model.windowOf(tab) : null
  const c = win && controllerFor(win.id)
  const origin = originOf(frameOrigin)
  if (!wc || !tab || !win || !c || !origin || origin === 'null' || isInternal(wc.getURL())) return cancel()
  // Only the page in front asks (requestDevice needs a click on it).
  if (win.active[win.space] !== tab || !model.onScreen(tab)) return cancel()
  const before = shown.get(win.id)
  if (before) {
    // The same tab asking again replaces its chooser; another tab is refused.
    if (before.ask.tab !== tab) return cancel()
    settle(win.id, undefined, 'replaced')
  }
  const devices = new Map<string, DeviceLike>()
  for (const d of list) if (d.deviceId) devices.set(d.deviceId, d)
  const ask: UsbAsk = { id: String(++counter), tab, host: hostOf(origin), devices: choices(devices), shown: Date.now() }
  shown.set(win.id, { ask, win: win.id, partition, origin, contents: wc, devices, callback })
  chosen.push({ host: ask.host, devices: devices.size })
  markSettings(c)
  showChooser(c)
}

function choices(devices: Map<string, DeviceLike>): UsbChoice[] {
  return [...devices].map(([id, d]) => ({ id, name: nameOf(d) }))
}

/** The card's height for a list this long: rows of 32, from one (the
 * "none" line) to five, then it scrolls (settings.css .uc-*). */
export const chooserHeight = (n: number) => 156 + 32 * Math.min(5, Math.max(1, n))

function showChooser(c: WindowController): void {
  const p = shown.get(c.record.id)
  if (!p) return
  const layer = c.overlayLayer
  if (!overlayFree(layer) && !(layer.kind === 'panel' && layer.name === 'settings.usb')) { setTimeout(() => showChooser(c), 400); return }
  const b = runtimes.get(p.ask.tab)?.view?.getBounds()
  if (!b || !b.width) { setTimeout(() => showChooser(c), 200); return }
  // From the page's foot, 30 above it, centred, as the site questions.
  const width = Math.min(b.width - 24, 440), height = Math.min(b.height, chooserHeight(p.ask.devices.length))
  showPanel(c, 'settings.usb', { x: Math.round(b.x + (b.width - width) / 2), y: b.y + b.height - height, width, height })
}

function settle(winID: ID, deviceId: string | undefined, answer: string): void {
  const p = shown.get(winID)
  if (!p) return
  shown.delete(winID)
  const last = chosen.findLast(a => a.host === p.ask.host && !a.answer)
  if (last) last.answer = answer
  try { p.callback(deviceId) } catch {}
  const c = controllerFor(winID)
  if (c) { hidePanel(c, 'settings.usb'); markSettings(c) }
}

function changed(p: Pending): void {
  p.ask = { ...p.ask, devices: choices(p.devices) }
  const c = controllerFor(p.win)
  if (c) { markSettings(c); showChooser(c) }
}

/** A device plugged in or out while a chooser waits (Electron sends only
 * the ones matching the page's filters). */
export function deviceAdded(wc: WebContents | null | undefined, d: DeviceLike): void {
  for (const p of shown.values()) if (p.contents === wc && d.deviceId) { p.devices.set(d.deviceId, d); changed(p) }
}
export function deviceRemoved(wc: WebContents | null | undefined, d: DeviceLike): void {
  for (const p of shown.values()) if (p.contents === wc && d.deviceId && p.devices.delete(d.deviceId)) changed(p)
}

handle('usb.answer', ({ device }, ctx) => {
  const c = need(ctx)
  const p = shown.get(c.record.id)
  if (!p) return { taken: false }
  if (device == null) { settle(c.record.id, undefined, 'cancel'); return { taken: true } }
  // A page can time a click to land where Connect is about to be.
  const d = p.devices.get(device)
  if (!d || Date.now() - p.ask.shown < 500) return { taken: false }
  grant(p.partition, p.origin, d)
  settle(c.record.id, device, 'connect')
  return { taken: true }
})

// Leaving the tab, closing it or going elsewhere cancels its chooser.
model.prependListener('window-changed', (winID: ID, slices: string[]) => {
  if (!slices.includes('activeID') && !slices.includes('space')) return
  const p = shown.get(winID)
  const win = p && model.windowOf(p.ask.tab)
  if (p && win && win.active[win.space] !== p.ask.tab) settle(winID, undefined, 'left')
})
model.on('selected', (win: { id: ID }, id: ID) => {
  const p = shown.get(win.id)
  if (p && p.ask.tab !== id) settle(win.id, undefined, 'left')
})
model.on('tab-closed', (id: ID) => {
  for (const [winID, p] of shown) if (p.ask.tab === id) settle(winID, undefined, 'closed')
  // A private store's last tab gone: its devices go too.
  setTimeout(() => {
    for (const partition of fleeting.keys()) if (![...runtimes.values()].some(r => r.partition === partition)) fleeting.delete(partition)
  }, 0)
})
model.on('tab-changed', (tab: { id: ID }, patch: Record<string, unknown>) => {
  if (!('url' in patch)) return
  for (const [winID, p] of shown) if (p.ask.tab === tab.id) settle(winID, undefined, 'navigated')
})

// the session's handlers

export function partitionOf(s: Session): string { return partitions.get(s) ?? '' }

onPageSession((s, partition) => {
  partitions.set(s, partition)
  s.on('select-usb-device', (event, details, callback) => {
    event.preventDefault()
    const frame = details.frame
    const wc = frame ? allContents.fromFrame(frame) : undefined
    choose(partition, wc, frame?.origin ?? '', details.deviceList, callback)
  })
  s.on('usb-device-added', (_e, device, wc) => deviceAdded(wc, device))
  s.on('usb-device-removed', (_e, device, wc) => deviceRemoved(wc, device))
  // The page's USBDevice.forget(): it isn't allowed any more.
  s.on('usb-device-revoked', (_e, details) => {
    const d = details.device as DeviceLike
    if (details.origin && d?.serialNumber) revoke(partition, originOf(details.origin), keyOf(d))
  })
  s.setDevicePermissionHandler(d => allowed(partition, d.deviceType, d.origin, d.device as DeviceLike))
})

// Settings › Privacy

handle('permission.usbList', () => ({ devices: savedDevices() }))
handle('permission.usbRemove', ({ origin, key }) => { revoke('', origin, key); return { devices: savedDevices() } })

settingsPart(c => ({ usb: usbIn(c) }))
