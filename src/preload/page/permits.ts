// What a page reads of its permissions before asking (studio/06 §2.6), as
// Chrome answers: Electron reads every permission its check handler doesn't
// grant as "denied", so a camera, a microphone, the location or
// notifications not asked for yet looked blocked, and the sites that look
// before they ask (Discord, Zoom, Meet, Teams) said so and never asked: the
// question never came. Here what Oriel hasn't decided for the site reads
// "prompt" (Notification.permission "default"); what was refused stays
// "denied", what was allowed "granted". Asking stays the main process's
// (settings/permissions.ts). Runs in every frame: a call can live in one.
// The hooks read as the originals do (toString), as stealth.ts's.

import { contextBridge, ipcRenderer } from 'electron'

/** Whether Oriel would still ask this frame for `name`: nothing kept, or a private tab. */
function open(name: string): boolean {
  try { return ipcRenderer.sendSync('settings:permission-open', name) === true } catch { return false }
}

try { contextBridge.executeInMainWorld({ func: hooks, args: [open] }) } catch {}

/** In the page's world (serialized: nothing from outside it). */
function hooks(open: (name: string) => boolean): void {
  const { apply } = Reflect
  const gopd = Object.getOwnPropertyDescriptor
  const defp = Object.defineProperty
  const mapGet = WeakMap.prototype.get
  const mapSet = WeakMap.prototype.set
  const then = Promise.prototype.then
  const Str = String
  if (typeof Permissions !== 'function' || typeof PermissionStatus !== 'function') return

  const originals = new WeakMap<object, object>()
  const toString = Function.prototype.toString
  const masked = { toString(this: unknown) { return apply(toString, (typeof this === 'function' && apply(mapGet, originals, [this])) || this, []) } }.toString
  apply(mapSet, originals, [masked, toString])
  defp(Function.prototype, 'toString', { value: masked, writable: true, enumerable: false, configurable: true })
  const same = <T extends object>(hook: T, original: object): T => {
    apply(mapSet, originals, [hook, original])
    try { defp(hook, 'length', { value: (original as { length: number }).length }) } catch {}
    return hook
  }

  // Which permission each status answers for, when it is one Oriel asks for.
  const NAMES: Record<string, true> = { camera: true, microphone: true, geolocation: true, notifications: true }
  const named = new WeakMap<object, string>()

  const queryD = gopd(Permissions.prototype, 'query')
  if (queryD && typeof queryD.value === 'function') {
    const native = queryD.value as Permissions['query']
    const hook = { query(this: unknown, ...a: unknown[]) {
      const p = apply(native, this, a) as Promise<PermissionStatus>
      let name = ''
      try { const d = a[0] as { name?: unknown } | null; name = d && typeof d === 'object' ? Str(d.name) : '' } catch {}
      if (!NAMES[name]) return p
      return apply(then, p, [(s: PermissionStatus) => { apply(mapSet, named, [s, name]); return s }])
    } }.query
    defp(Permissions.prototype, 'query', { ...queryD, value: same(hook, native) })
  }

  const stateD = gopd(PermissionStatus.prototype, 'state')
  if (stateD?.get) {
    const native = stateD.get
    // Read at each look: once the question is answered, the real state shows.
    const hook = gopd({ get state() {
      const real = apply(native, this, []) as PermissionState
      const name = real === 'denied' ? apply(mapGet, named, [this]) as string | undefined : undefined
      return name && open(name) ? 'prompt' : real
    } }, 'state')!.get!
    defp(PermissionStatus.prototype, 'state', { ...stateD, get: same(hook, native) })
  }

  const permissionD = typeof Notification === 'function' ? gopd(Notification, 'permission') : undefined
  if (permissionD?.get) {
    const native = permissionD.get
    const hook = gopd({ get permission() {
      const real = apply(native, this, []) as NotificationPermission
      return real === 'denied' && open('notifications') ? 'default' : real
    } }, 'permission')!.get!
    defp(Notification, 'permission', { ...permissionD, get: same(hook, native) })
  }
}
