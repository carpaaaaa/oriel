// The window's grips on what the overlay lays over the window's edges (the
// strip that comes down at the top, the column out at its edge; studio/01
// §1.12, §5.29): the grips just inside the edge are the interface's, under the
// overlay, so these carry them on while it is out, as the column in sight
// does. Only for a window that can be resized (drawn by Oriel, free or snapped).

import { For, Show } from 'solid-js'
import type { Edge } from '../../shared/modules/window'
import { state } from '../lib/store'
import { gripDown } from './frame'

export const resizable = () => state.frame?.kind === 'drawn' && (state.frame.state === 'free' || state.frame.state === 'snapped')

/** `edges`: those of the window this layer touches. */
export function LayerGrips(p: { edges: Edge[]; class?: string }) {
  return (
    <Show when={resizable()}>
      <div class={`grips layer-grips ${p.class ?? ''}`}
        style={{ '--grip-out': '0px', '--grip-in': `${state.frame?.grip.inside ?? 4}px`, '--grip-corner': `${state.frame?.grip.corner ?? 20}px` }}>
        <For each={p.edges}>{edge => <div class={`grip-${edge}`} data-edge={edge} onPointerDown={e => gripDown(edge, e)} />}</For>
      </div>
    </Show>
  )
}
