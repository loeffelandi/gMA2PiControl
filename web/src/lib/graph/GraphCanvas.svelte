<script lang="ts">
  import type { Attachment } from 'svelte/attachments';

  import { SIGNAL_STYLES, editableParams, paramValue, portText, type SignalType } from './catalog';
  import type { GraphEditor } from './editor.svelte';
  import {
    NODE_WIDTH,
    HEADER_HEIGHT,
    DETAIL_HEIGHT,
    ROW_HEIGHT,
    overlaps,
    toGraph,
    wirePath,
    type PlacedNode,
    type PlacedPort,
    type Point,
  } from './layout';
  import type { GraphLive } from './live.svelte';
  import type { DeviceTag } from './devices';
  import { refOf, type PortRef } from './model';
  import PortMarker from './PortMarker.svelte';

  interface Props {
    editor: GraphEditor;
    live?: GraphLive | null;
  }

  let { editor, live = null }: Props = $props();

  const CORNER = 8;

  /** The drawing element, taken by the attachment below (for pointer coordinates). */
  let surface: SVGSVGElement | null = null;

  const byId = $derived(new Map(editor.placed.map((node) => [node.id, node])));
  /** Up to this many nodes everything is drawn (and reachable by Tab); beyond it only what is on screen. */
  const CULL_ABOVE = 80;

  const visible = $derived(
    new Set(
      editor.filteredPlaced
        .filter(
          (node) =>
            editor.filteredPlaced.length <= CULL_ABOVE ||
            overlaps(node.box, editor.view, editor.size),
        )
        .map((node) => node.id),
    ),
  );

  interface DrawnWire {
    target: string;
    source: string;
    type: SignalType;
    from: Point;
    to: Point;
    loop: boolean;
    failed: boolean;
  }

  const wires = $derived.by((): DrawnWire[] => {
    const drawn: DrawnWire[] = [];
    for (const [target, source] of Object.entries(editor.shown?.wires ?? {})) {
      const to = locate(target, 'in');
      const from = locate(source, 'out');
      if (!to || !from) continue;
      // Device filter: both ends must belong in the view. Viewport cull: either end on screen.
      if (editor.deviceFilter) {
        if (!visible.has(to.node) || !visible.has(from.node)) continue;
      } else if (!visible.has(to.node) && !visible.has(from.node)) {
        continue;
      }
      const failure = editor.error;
      drawn.push({
        target,
        source,
        type: from.port.type,
        from: { x: from.port.x, y: from.port.y },
        to: { x: to.port.x, y: to.port.y },
        loop: editor.loopNodes.has(to.node) && editor.loopNodes.has(from.node),
        failed: failure?.kind === 'wire' && refOf(failure.node, failure.port) === target,
      });
    }
    return drawn;
  });

  function locate(
    ref: string,
    direction: 'in' | 'out',
  ): { node: string; port: PlacedPort } | null {
    const dot = ref.indexOf('.');
    if (dot <= 0) return null;
    const node = byId.get(ref.slice(0, dot));
    const name = ref.slice(dot + 1);
    const port = (direction === 'in' ? node?.inputs : node?.outputs)?.find((p) => p.name === name);
    return node && port ? { node: node.id, port } : null;
  }

  const armedPoint = $derived.by((): Point | null => {
    const armed = editor.armed;
    if (!armed) return null;
    const found = locate(refOf(armed.node, armed.port), 'out');
    return found ? { x: found.port.x, y: found.port.y } : null;
  });

  const missingKeys = $derived(new Set(editor.missing.map((item) => refOf(item.node, item.port))));

  function clip(text: string, length: number): string {
    return text.length > length ? `${text.slice(0, length - 1)}…` : text;
  }

  /** The line under the header: the device (when the node has one) and the key parameters. */
  function detail(node: PlacedNode): { tag: DeviceTag | null; text: string } {
    const raw = editor.shown?.nodes[node.id];
    const type = editor.types.get(node.type);
    const tag = editor.deviceOf(node.id);
    if (!raw || !type) return { tag, text: '' };
    const values = editableParams(type)
      .filter((spec) => !(tag && spec.path === 'device'))
      .filter((spec) => raw.params[spec.path] !== undefined && raw.params[spec.path] !== null)
      .map((spec) => {
        const value = paramValue(type, raw.params, spec.path);
        return typeof value === 'string' ? value : `${spec.label} ${String(value)}`;
      });
    const parts = tag ? [tag.name, ...values.slice(0, 1)] : values.slice(0, 2);
    return { tag, text: clip(parts.join(' · '), tag ? 29 : 32) };
  }

  /** Header shape: rounded on top, straight where it meets the body. */
  const headPath = `M 0 ${HEADER_HEIGHT} V ${CORNER} A ${CORNER} ${CORNER} 0 0 1 ${CORNER} 0 H ${NODE_WIDTH - CORNER} A ${CORNER} ${CORNER} 0 0 1 ${NODE_WIDTH} ${CORNER} V ${HEADER_HEIGHT} Z`;

  function label(node: PlacedNode): string {
    return editor.types.get(node.type)?.label ?? node.type;
  }

  function kind(node: PlacedNode): string {
    return editor.types.get(node.type)?.kind ?? 'unknown';
  }

  function portName(node: PlacedNode, port: PlacedPort): string {
    const style = SIGNAL_STYLES[port.type].label;
    const direction = port.direction === 'in' ? 'Eingang' : 'Ausgang';
    const wired =
      port.direction === 'in'
        ? editor.model?.wires[refOf(node.id, port.name)]
          ? `, verbunden mit ${editor.model.wires[refOf(node.id, port.name)]}`
          : port.required
            ? ', Pflicht, nicht verbunden'
            : ', nicht verbunden'
        : '';
    const text = portText(port);
    const named = text.startsWith(direction) ? text : `${direction} ${text}`;
    return `${named} von ${node.id}, ${style}${wired}`;
  }

  function valueText(key: string, type: SignalType): string | null {
    const value = live?.values[key];
    if (value === undefined || type === 'bool') return null;
    return typeof value === 'number' ? String(Math.round(value * 1000) / 1000) : String(value);
  }

  function isOn(key: string, type: SignalType): boolean {
    return type === 'bool' && live?.values[key] === true;
  }

  // -------------------------------------------------------------------------
  // Pointer handling

  function graphPoint(event: { clientX: number; clientY: number }): Point {
    const box = surface?.getBoundingClientRect();
    return toGraph(editor.view, {
      x: (Number.isFinite(event.clientX) ? event.clientX : 0) - (box?.left ?? 0),
      y: (Number.isFinite(event.clientY) ? event.clientY : 0) - (box?.top ?? 0),
    });
  }

  function capture(event: PointerEvent): void {
    (event.currentTarget as Element).setPointerCapture?.(event.pointerId);
  }

  let pan: { x: number; y: number; moved: boolean } | null = null;

  function backgroundDown(event: PointerEvent): void {
    if (event.button !== 0) return;
    capture(event);
    pan = { x: event.clientX, y: event.clientY, moved: false };
  }

  function backgroundMove(event: PointerEvent): void {
    if (editor.armed) editor.cursor = graphPoint(event);
    if (!pan) return;
    const dx = event.clientX - pan.x;
    const dy = event.clientY - pan.y;
    if (Math.abs(dx) + Math.abs(dy) > 3) pan.moved = true;
    if (pan.moved) editor.pan(dx, dy);
    pan.x = event.clientX;
    pan.y = event.clientY;
  }

  function backgroundUp(): void {
    if (pan && !pan.moved) editor.clearSelection();
    pan = null;
  }

  let nodeDrag: { x: number; y: number } | null = null;

  function nodeDown(event: PointerEvent, id: string): void {
    if (event.button !== 0) return;
    event.stopPropagation();
    if (editor.armed) return;
    if (event.shiftKey || event.ctrlKey || event.metaKey) editor.toggle(id);
    else if (!editor.selection.includes(id)) editor.select([id]);
    if (editor.readOnly) return;
    capture(event);
    nodeDrag = { x: event.clientX, y: event.clientY };
    editor.startNodeDrag(editor.selection);
  }

  function nodeMove(event: PointerEvent): void {
    if (!nodeDrag) return;
    editor.updateNodeDrag(
      (event.clientX - nodeDrag.x) / editor.view.zoom,
      (event.clientY - nodeDrag.y) / editor.view.zoom,
    );
  }

  function nodeUp(): void {
    if (!nodeDrag) return;
    nodeDrag = null;
    editor.endNodeDrag();
  }

  let wireDrag: { x: number; y: number; moved: boolean; toggleOff: boolean } | null = null;
  /** The press of this click was already handled by the pointer events. */
  let pointerHandled = false;

  const isArmed = (ref: PortRef): boolean =>
    editor.armed?.node === ref.node && editor.armed?.port === ref.port;

  function outputDown(event: PointerEvent, ref: PortRef): void {
    if (event.button !== 0 || editor.readOnly) return;
    event.stopPropagation();
    capture(event);
    const toggleOff = isArmed(ref);
    editor.arm(ref);
    wireDrag = { x: event.clientX, y: event.clientY, moved: false, toggleOff };
    editor.cursor = graphPoint(event);
  }

  function outputMove(event: PointerEvent): void {
    if (!wireDrag) return;
    if (Math.abs(event.clientX - wireDrag.x) + Math.abs(event.clientY - wireDrag.y) > 6) {
      wireDrag.moved = true;
    }
    editor.cursor = graphPoint(event);
  }

  /** A press that moved is a drag and ends on the input under the pointer; one that did not is a click. */
  function outputUp(event: PointerEvent, ref: PortRef): void {
    const drag = wireDrag;
    wireDrag = null;
    pointerHandled = true;
    if (!drag?.moved) {
      editor.cursor = null;
      if (drag?.toggleOff) editor.disarm();
      return;
    }
    const target = editor.inputAt(graphPoint(event));
    if (target) editor.connect(ref, target);
    else editor.disarm();
  }

  function outputClick(ref: PortRef): void {
    if (pointerHandled) {
      pointerHandled = false;
      return;
    }
    if (isArmed(ref)) editor.disarm();
    else editor.arm(ref);
  }

  function inputClick(node: string, ref: PortRef): void {
    if (editor.armed) editor.connect(editor.armed, ref);
    else editor.select([node]);
  }

  function nodeKey(event: KeyboardEvent, id: string): void {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      if (event.shiftKey) editor.toggle(id);
      else editor.select([id]);
    } else if (event.key.startsWith('Arrow') && !editor.readOnly) {
      event.preventDefault();
      if (!editor.selection.includes(id)) editor.select([id]);
      const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[
        event.key
      ];
      if (step) editor.nudge(step[0], step[1]);
    }
  }

  function wrapperKey(event: KeyboardEvent): void {
    const target = event.target as HTMLElement | null;
    if (target && ['INPUT', 'SELECT', 'TEXTAREA'].includes(target.tagName)) return;
    const mod = event.ctrlKey || event.metaKey;
    if (event.key === 'Delete' || event.key === 'Backspace') {
      event.preventDefault();
      editor.removeSelection();
    } else if (event.key === 'Escape') {
      editor.clearSelection();
      editor.cancelReplace();
    } else if (mod && event.key.toLowerCase() === 'a') {
      event.preventDefault();
      editor.selectAll();
    } else if (mod && event.key.toLowerCase() === 'c') {
      editor.copy();
    } else if (mod && event.key.toLowerCase() === 'v') {
      event.preventDefault();
      editor.paste();
    } else if (mod && event.key.toLowerCase() === 'd') {
      event.preventDefault();
      editor.duplicateSelection();
    } else if (event.key === '+' || event.key === '=') {
      editor.zoomBy(1.2);
    } else if (event.key === '-') {
      editor.zoomBy(1 / 1.2);
    } else if (event.key === '0') {
      editor.fit();
    }
  }

  const wheel: Attachment<SVGSVGElement> = (element) => {
    surface = element;
    function onWheel(event: WheelEvent): void {
      event.preventDefault();
      const box = element.getBoundingClientRect();
      editor.zoomBy(event.deltaY > 0 ? 1.1 : 1 / 1.1, {
        x: event.clientX - box.left,
        y: event.clientY - box.top,
      });
    }
    element.addEventListener('wheel', onWheel, { passive: false });
    return () => {
      element.removeEventListener('wheel', onWheel);
      surface = null;
    };
  };

  const measure: Attachment<HTMLElement> = (element) => {
    const read = (): void => editor.setSize(element.clientWidth, element.clientHeight);
    read();
    const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(read);
    observer?.observe(element);
    return () => observer?.disconnect();
  };

  const transform = $derived(
    `scale(${editor.view.zoom}) translate(${-editor.view.x} ${-editor.view.y})`,
  );
</script>

<!-- The surface only hosts the shortcuts of the focusable nodes and ports inside it. -->
<!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
<div
  class="surface"
  role="group"
  aria-label={`Verdrahtungsfläche: ${editor.filteredPlaced.length} Knoten${editor.deviceFilter ? ` (Gerät ${editor.deviceFilter})` : ''}, ${Object.keys(editor.shown?.wires ?? {}).length} Leitungen. Die Listenansicht bietet dieselben Möglichkeiten als Liste.`}
  tabindex="0"
  onkeydown={wrapperKey}
  {@attach measure}
  data-testid="wiring-canvas"
>
  <svg
    width="100%"
    height="100%"
    role="presentation"
    {@attach wheel}
    onpointermove={backgroundMove}
  >
    <rect
      class="background"
      width="100%"
      height="100%"
      role="presentation"
      onpointerdown={backgroundDown}
      onpointerup={backgroundUp}
      onpointercancel={backgroundUp}
    />
    <g {transform}>
      {#each wires as wire (wire.target)}
        {@const style = SIGNAL_STYLES[wire.type]}
        {@const on = isOn(wire.source, wire.type)}
        {@const flash = live?.flashes[wire.source]}
        {@const text = valueText(wire.source, wire.type)}
        <g
          class={{
            wire: true,
            selected: editor.selectedWire === wire.target,
            loop: wire.loop,
            failed: wire.failed,
            on,
            stale: live?.stale && on,
          }}
          data-testid={`wire-${wire.target}`}
          data-source={wire.source}
        >
          <path
            class="line"
            d={wirePath(wire.from, wire.to)}
            stroke={style.color}
            stroke-dasharray={style.dash === 'none' ? undefined : style.dash}
          />
          {#if flash}
            {#key flash.count}
              <path class="flash" d={wirePath(wire.from, wire.to)} stroke={style.color} />
            {/key}
          {/if}
          <path
            class="hit"
            d={wirePath(wire.from, wire.to)}
            role="presentation"
            onclick={() => editor.selectWire(wire.target)}
          />
          {#if text !== null}
            <text
              class="value"
              x={(wire.from.x + wire.to.x) / 2}
              y={(wire.from.y + wire.to.y) / 2 - 6}
              text-anchor="middle">{text}</text
            >
          {/if}
          <title>{`${wire.source} → ${wire.target}`}</title>
        </g>
      {/each}

      {#if editor.armed && editor.cursor && armedPoint}
        <path class="preview" d={wirePath(armedPoint, editor.cursor)} />
      {/if}

      {#each editor.placed as node (node.id)}
        {#if visible.has(node.id)}
          {@const failure = editor.nodeError(node.id)}
          {@const info = detail(node)}
          <g
            class={{
              node: true,
              [kind(node)]: true,
              selected: editor.selection.includes(node.id),
              loop: editor.loopNodes.has(node.id),
              failed: failure.text !== null || failure.param !== null,
            }}
            transform={`translate(${node.box.x} ${node.box.y})`}
            role="button"
            tabindex="0"
            aria-pressed={editor.selection.includes(node.id)}
            aria-label={`Knoten ${node.id}, ${label(node)}${info.tag ? `, Gerät ${info.tag.name}` : ''}${failure.text ? `, ${failure.text}` : ''}`}
            data-testid={`node-${node.id}`}
            onpointerdown={(event) => nodeDown(event, node.id)}
            onpointermove={nodeMove}
            onpointerup={nodeUp}
            onpointercancel={nodeUp}
            onkeydown={(event) => nodeKey(event, node.id)}
          >
            <rect class="body" width={node.box.width} height={node.box.height} rx={CORNER} />
            <path class="head" d={headPath} />
            {#if info.tag}
              <rect
                class="device-band"
                y={HEADER_HEIGHT - 1.5}
                width={NODE_WIDTH}
                height="3"
                style:fill={info.tag.color}
              />
            {/if}
            <text class="title" x="10" y="19">{clip(label(node), 18)}</text>
            <text class="id" x={NODE_WIDTH - 10} y="19" text-anchor="end">{clip(node.id, 16)}</text>
            {#if info.tag}
              <circle class="device-dot" cx="14" cy={HEADER_HEIGHT + DETAIL_HEIGHT / 2 + 1} r="4" style:fill={info.tag.color} />
            {/if}
            {#if info.text}
              <text
                class={{ detail: true, device: info.tag !== null }}
                x={info.tag ? 24 : 10}
                y={HEADER_HEIGHT + DETAIL_HEIGHT / 2 + 5}
                style:fill={info.tag?.color}>{info.text}</text
              >
            {/if}
            {#each node.inputs as port (port.name)}
              {@const key = refOf(node.id, port.name)}
              {@const candidate = editor.candidates.get(key)}
              <g
                class={{
                  port: true,
                  input: true,
                  missing: missingKeys.has(key),
                  failed: failure.port === port.name,
                  [`candidate-${candidate?.state ?? 'none'}`]: candidate !== undefined,
                }}
                role="button"
                tabindex="0"
                aria-label={portName(node, port)}
                data-testid={`port-${key}`}
                onpointerdown={(event) => event.stopPropagation()}
                onclick={() => inputClick(node.id, { node: node.id, port: port.name })}
                onkeydown={(event) => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault();
                    inputClick(node.id, { node: node.id, port: port.name });
                  }
                }}
              >
                <circle
                  class="halo"
                  cx="0"
                  cy={port.y - node.box.y}
                  r="12"
                  role="presentation"
                />
                <PortMarker type={port.type} x={0} y={port.y - node.box.y} />
                <text class="label" x="12" y={port.y - node.box.y + 4}>{clip(portText(port), 14)}</text>
                {#if candidate?.state === 'blocked'}<title>{candidate.reason}</title>{/if}
                {#if missingKeys.has(key)}<title>Pflichteingang ist nicht verdrahtet</title>{/if}
              </g>
            {/each}
            {#each node.outputs as port (port.name)}
              {@const key = refOf(node.id, port.name)}
              {@const value = valueText(key, port.type)}
              {@const flash = live?.flashes[key]}
              <g
                class={{
                  port: true,
                  output: true,
                  armed: isArmed({ node: node.id, port: port.name }),
                }}
                role="button"
                tabindex="0"
                aria-label={portName(node, port)}
                aria-pressed={isArmed({ node: node.id, port: port.name })}
                data-testid={`port-${key}`}
                onpointerdown={(event) => outputDown(event, { node: node.id, port: port.name })}
                onpointermove={outputMove}
                onpointerup={(event) => outputUp(event, { node: node.id, port: port.name })}
                onclick={() => outputClick({ node: node.id, port: port.name })}
                onkeydown={(event) => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault();
                    if (isArmed({ node: node.id, port: port.name })) editor.disarm();
                    else editor.arm({ node: node.id, port: port.name });
                  }
                }}
              >
                <circle class="halo" cx={NODE_WIDTH} cy={port.y - node.box.y} r="12" role="presentation" />
                {#if flash}
                  {#key flash.count}
                    <circle
                      class="pulse"
                      cx={NODE_WIDTH}
                      cy={port.y - node.box.y}
                      r="6"
                      stroke={SIGNAL_STYLES[port.type].color}
                    />
                  {/key}
                {/if}
                <PortMarker
                  type={port.type}
                  x={NODE_WIDTH}
                  y={port.y - node.box.y}
                  active={isOn(key, port.type)}
                />
                <text class="label" x={NODE_WIDTH - 12} y={port.y - node.box.y + 4} text-anchor="end"
                  >{value !== null ? `${clip(portText(port), 8)} ${value}` : clip(portText(port), 14)}</text
                >
              </g>
            {/each}
            {#if failure.text}<title>{failure.text}</title>{/if}
          </g>
        {/if}
      {/each}
    </g>
  </svg>

  {#if editor.placed.length === 0}
    <p class="empty">
      {editor.readOnly ? 'Dieser Graph hat keine Knoten.' : 'Noch keine Knoten. Wähle links einen Knotentyp oder eine Vorlage.'}
    </p>
  {/if}
</div>

<style>
  .surface {
    position: relative;
    min-height: 22rem;
    height: 100%;
    background: var(--surface-inset);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    overflow: hidden;
    touch-action: none;
  }

  .surface:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }

  svg {
    display: block;
    touch-action: none;
    user-select: none;
  }

  .background {
    fill: transparent;
  }

  .empty {
    position: absolute;
    inset: 40% 1rem auto;
    margin: 0;
    text-align: center;
    color: var(--text-muted);
    pointer-events: none;
  }

  .wire .line {
    fill: none;
    stroke-width: 2.5;
    opacity: 0.55;
  }

  .wire.on .line {
    opacity: 1;
    stroke-width: 3.5;
  }

  .wire.stale .line {
    opacity: 0.4;
  }

  .wire.selected .line {
    stroke-width: 4;
    opacity: 1;
    filter: drop-shadow(0 0 3px var(--text));
  }

  .wire.loop .line {
    stroke: var(--warning) !important;
  }

  .wire.failed .line {
    stroke: var(--danger) !important;
    opacity: 1;
  }

  .wire .hit {
    fill: none;
    stroke: transparent;
    stroke-width: 14;
    cursor: pointer;
  }

  .wire .flash {
    fill: none;
    stroke-width: 6;
    animation: flash 0.6s ease-out forwards;
    pointer-events: none;
  }

  .wire .value {
    fill: var(--text);
    font-size: 11px;
    font-family: var(--font-mono);
    paint-order: stroke;
    stroke: var(--surface-inset);
    stroke-width: 3px;
  }

  .preview {
    fill: none;
    stroke: var(--accent);
    stroke-width: 2.5;
    stroke-dasharray: 5 4;
    pointer-events: none;
  }

  .node {
    cursor: grab;
    outline: none;
  }

  .node .body {
    fill: var(--surface-raised);
    stroke: var(--border-strong);
    stroke-width: 1.5;
  }

  .node .head {
    fill: var(--surface);
    stroke: var(--border-strong);
    stroke-width: 1.5;
  }

  .node.source .head {
    fill: #1d3a2a;
  }
  .node.logic .head {
    fill: #2a2f3d;
  }
  .node.state .head {
    fill: #3d2f1d;
  }
  .node.effect .head {
    fill: #3a2430;
  }
  .node.display .head {
    fill: #2a3a3d;
  }

  .node.selected .body,
  .node:focus-visible .body {
    stroke: var(--accent);
    stroke-width: 2.5;
  }

  .node.loop .body {
    stroke: var(--warning);
  }

  .node.failed .body {
    stroke: var(--danger);
    stroke-width: 2.5;
  }

  .node text {
    fill: var(--text);
    font-size: 12px;
    pointer-events: none;
  }

  .node .title {
    font-weight: 600;
  }

  .node .detail.device {
    font-weight: 600;
  }

  .node .id,
  .node .detail {
    fill: var(--text-muted);
    font-family: var(--font-mono);
    font-size: 10.5px;
  }

  .port {
    cursor: crosshair;
    outline: none;
  }

  .port .halo {
    fill: transparent;
    stroke: transparent;
    stroke-width: 2;
  }

  .port:focus-visible .halo {
    stroke: var(--accent);
  }

  .port.armed .halo {
    stroke: var(--accent);
    fill: rgb(108 187 137 / 0.2);
  }

  .port.candidate-free .halo {
    stroke: var(--accent);
    fill: rgb(108 187 137 / 0.25);
  }

  .port.candidate-taken .halo {
    stroke: var(--warning);
    fill: rgb(231 203 132 / 0.25);
  }

  .port.candidate-blocked {
    opacity: 0.4;
  }

  .port.missing .halo {
    stroke: var(--danger);
    stroke-dasharray: 3 2;
  }

  .port.failed .halo {
    stroke: var(--danger);
    fill: rgb(232 149 138 / 0.3);
  }

  .port .pulse {
    fill: none;
    stroke-width: 3;
    animation: pulse 0.6s ease-out forwards;
    transform-box: fill-box;
    transform-origin: center;
    pointer-events: none;
  }

  @keyframes flash {
    from {
      opacity: 0.9;
    }
    to {
      opacity: 0;
    }
  }

  @keyframes pulse {
    from {
      opacity: 1;
      transform: scale(1);
    }
    to {
      opacity: 0;
      transform: scale(2.6);
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .wire .flash,
    .port .pulse {
      animation-duration: 0.01s;
    }
  }

  :global(.node .label) {
    font-size: 11px;
  }
</style>
