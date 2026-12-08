// The USB chooser (settings/usb.ts): a page's navigator.usb.requestDevice(),
// over the page's foot as the site questions are. "<site> wants to connect",
// the devices that match, Connect and Cancel. Search on the Mac has none
// (WebKit has no WebUSB); it takes the question's look.

import { createEffect, createSignal, For, Show } from 'solid-js'
import { state, cmd } from '../lib/store'
import { Symbol } from './symbols'

export function UsbChooser() {
  const ask = () => state.settings?.usb ?? null
  const [picked, setPicked] = createSignal<string | null>(null)
  // A new chooser, or the picked device unplugged: nothing picked.
  createEffect(() => {
    const q = ask()
    if (!q || !q.devices.some(d => d.id === picked())) setPicked(null)
  })
  const connect = (id: string | null) => { if (id) void cmd({ do: 'usb.answer', device: id }) }
  const cancel = () => void cmd({ do: 'usb.answer', device: null })
  return (
    <Show when={ask()}>{q => (
      <div class="pq uc" onKeyDown={e => { if (e.key === 'Escape') cancel() }}>
        <div class="pq-card uc-card" role="dialog" aria-label={`${q().host} wants to connect`} data-ask={q().id}>
          <div class="uc-head">
            <Symbol name="cable.connector" size={11} weight="medium" />
            <span class="pq-text uc-text">{q().host} wants to connect</span>
          </div>
          <div class="uc-list" role="listbox" aria-label="USB devices">
            <Show when={q().devices.length} fallback={<div class="uc-none">No compatible devices found</div>}>
              <For each={q().devices}>{d => (
                <button class="uc-device" role="option" aria-selected={picked() === d.id} classList={{ on: picked() === d.id }}
                  onClick={() => setPicked(d.id)} onDblClick={() => connect(d.id)}>
                  <span class="uc-name">{d.name}</span>
                  <Show when={picked() === d.id}><Symbol name="checkmark" size={10} weight="semibold" /></Show>
                </button>
              )}</For>
            </Show>
          </div>
          <div class="pq-actions uc-actions">
            <button class="pq-deny uc-cancel" onClick={cancel}>Cancel</button>
            <button class="pq-allow uc-connect" disabled={!picked()} onClick={() => connect(picked())}>Connect</button>
          </div>
        </div>
      </div>
    )}</Show>
  )
}
