<!--
  Copyright 2026 Shekhar Maheshwari
  SPDX-License-Identifier: Apache-2.0

  The product page's ⚙ settings window: the shared LookModal on the design
  being edited.
-->
<script lang="ts">
  import LookModal from '../layout/LookModal.svelte';
  import { pdpDesign, pdpLookTarget, pdpSource } from '../../../lib/pdp/pdpStore.js';
  import { setLookFor } from '../../../lib/pdp/pdpController.js';
  import { lookOf } from '../../../lib/pdp/pdpLook.js';
  import { labelOf } from '../../../lib/pdp/pdpDesign.js';
  import { PAGE_ITEMS, type LookRef, type PdpDesign, type PdpLook } from '../../../lib/pdp/pdpTypes.js';

  $: target = $pdpLookTarget;
  $: design = $pdpDesign;
  $: full = target ? current(design, target) : {};
  $: title = target ? name(design, target) : '';

  function current(d: PdpDesign, t: LookRef): PdpLook {
    if (t.kind === 'item') return d.looks?.[t.id] ?? {};
    const r = d.rows[t.row];
    return lookOf(t.kind === 'row' ? r : r?.cells[t.cell]);
  }
  function name(d: PdpDesign, t: LookRef): string {
    if (t.kind === 'row') return `Row ${t.row + 1}`;
    if (t.kind === 'cell') return `Row ${t.row + 1} · Cell ${t.cell + 1}`;
    const f = d.fields.find(x => x.name === t.id);
    const labels = Object.fromEntries($pdpSource.fields.map(x => [x.name, x.label]));
    return f ? labelOf(f, labels) : PAGE_ITEMS.find(i => i.id === t.id)?.label ?? t.id;
  }
  // The row or cell went away (row deleted, cells reduced): nothing to edit.
  $: if (target && target.kind !== 'item' && !(target.kind === 'row' ? design.rows[target.row] : design.rows[target.row]?.cells[target.cell])) close();

  const close = () => pdpLookTarget.set(null);
</script>

<LookModal {target} {full} {title} on:close={close} on:change={e => target && setLookFor(target, e.detail.patch, e.detail.device)} />
