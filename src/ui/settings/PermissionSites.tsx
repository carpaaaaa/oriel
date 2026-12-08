// Settings › Privacy: saved site permissions, reset one at a time
// (Settings.swift:1709 PermissionSites, PermissionSiteRow), the USB devices
// a site may use (settings/usb.ts, Oriel's own: WebKit has no WebUSB), and
// the sites allowed to open pop-ups (BlockedPopups.swift:239).

import { createEffect, createSignal, For, Show } from 'solid-js'
import type { SavedPermission, PermissionKind, SavedUsbDevice } from '../../shared/modules/settings'
import { call } from './bridge'
import { Hunt, Line, Menu, Nothing, Pill } from './controls'
import { Symbol } from './symbols'

const titles: Record<PermissionKind, string> = { camera: 'Camera', microphone: 'Microphone', cameraAndMicrophone: 'Camera and microphone together', location: 'Location', notifications: 'Notifications' }
const choiceTitle = { allow: 'Allow', refuse: 'Refuse', different: 'Different' } as const

export function PermissionSites(p: { seen: number; notificationsOn: boolean }) {
  const [saved, setSaved] = createSignal<SavedPermission[]>([])
  const [query, setQuery] = createSignal('')
  const [kind, setKind] = createSignal<string>('all')
  const [devices, setDevices] = createSignal<SavedUsbDevice[]>([])
  const load = async () => {
    setSaved((await call<{ saved: SavedPermission[] }>({ do: 'permission.list' }))?.saved ?? [])
    setDevices((await call<{ devices: SavedUsbDevice[] }>({ do: 'permission.usbList' }))?.devices ?? [])
  }
  createEffect(() => { void p.seen; void load() })
  const found = (origin: string) => !query().trim() || origin.toLowerCase().includes(query().trim().toLowerCase())
  const shown = () => saved().filter(s => (kind() === 'all' || s.kind === kind()) && found(s.origin))
  const shownDevices = () => devices().filter(d => (kind() === 'all' || kind() === 'usb') && found(d.origin))
  const origins = () => [...new Set([...shown().map(s => s.origin), ...shownDevices().map(d => d.origin)])].sort()
  return (
    <Show when={saved().length || devices().length}>
      <div class="st-rule" />
      <div class="perm-head">
        <div class="perm-note">Reset asks again next time. Devices already in use keep running.</div>
        <div class="perm-tools">
          <Hunt value={query()} set={setQuery} prompt="Find a site" />
          <Menu label="Filter by permission" value={kind()} set={setKind}
            options={[['all', 'All permissions'], ['camera', 'Camera'], ['microphone', 'Microphone'], ['location', 'Location'], ['notifications', 'Notifications'], ['usb', 'USB devices']]} />
        </div>
      </div>
      <Show when={!origins().length}><Nothing text="No matching sites" /></Show>
      <For each={origins()}>{origin => (
        <SiteRow origin={origin} entries={shown().filter(s => s.origin === origin)} devices={shownDevices().filter(d => d.origin === origin)} notificationsOn={p.notificationsOn}
          reset={async e => { const r = await call<{ saved: SavedPermission[] }>({ do: 'permission.set', origin: e.origin, kind: e.kind, value: null }); setSaved(r?.saved ?? []) }}
          remove={async d => { const r = await call<{ devices: SavedUsbDevice[] }>({ do: 'permission.usbRemove', origin: d.origin, key: d.key }); setDevices(r?.devices ?? []) }} />
      )}</For>
    </Show>
  )
}

function SiteRow(p: { origin: string; entries: SavedPermission[]; devices: SavedUsbDevice[]; notificationsOn: boolean; reset: (e: SavedPermission) => void; remove: (d: SavedUsbDevice) => void }) {
  const [open, setOpen] = createSignal(false)
  const total = () => p.entries.length + p.devices.length
  const count = () => (total() === 1 ? '1 permission' : `${total()} permissions`)
  const status = (e: SavedPermission) => {
    const s = e.alternativeSpelling ? `Saved ${choiceTitle[e.choice]} · May differ from current permission`
      : e.choice === 'different' ? 'Different answers; refusal applies' : choiceTitle[e.choice]
    return e.kind === 'notifications' && !p.notificationsOn ? `${s} · Notifications are off` : s
  }
  return (
    <>
      <div class="st-rule" />
      <button class="perm-site" aria-label={`${p.origin}, ${count()}`} aria-expanded={open()} onClick={() => setOpen(!open())}>
        <span class="perm-origin">{p.origin}</span>
        <span class="perm-count">{count()}</span>
        <Symbol name={open() ? 'chevron.down' : 'chevron.right'} size={10} weight="semibold" />
      </button>
      <Show when={open()}>
        <For each={p.entries}>{e => {
          const action = e.alternativeSpelling ? 'Remove record' : 'Reset'
          return <Line title={titles[e.kind]} detail={status(e)}><Pill title={action} act={() => p.reset(e)} help={`${action}: ${titles[e.kind]} for ${e.origin}`} /></Line>
        }}</For>
        <For each={p.devices}>{d => (
          <Line title={`USB device: ${d.name}`} detail="Allow"><Pill title="Remove" act={() => p.remove(d)} help={`Remove: ${d.name} for ${d.origin}`} /></Line>
        )}</For>
      </Show>
    </>
  )
}

export function PopupSites(p: { sites: string[]; remove: (site: string) => void }) {
  return (
    <For each={p.sites}>{site => (
      <>
        <div class="st-rule" />
        <Line title={site} detail="Can open pop-ups without a click"><Pill title="Remove" act={() => p.remove(site)} /></Line>
      </>
    )}</For>
  )
}
