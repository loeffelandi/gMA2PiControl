import Activity from '@lucide/svelte/icons/activity';
import Binary from '@lucide/svelte/icons/binary';
import LayoutTemplate from '@lucide/svelte/icons/layout-template';
import LogIn from '@lucide/svelte/icons/log-in';
import LogOut from '@lucide/svelte/icons/log-out';
import Spline from '@lucide/svelte/icons/spline';
import Ampersand from '@lucide/svelte/icons/ampersand';
import Ban from '@lucide/svelte/icons/ban';
import Box from '@lucide/svelte/icons/box';
import CircleDot from '@lucide/svelte/icons/circle-dot';
import CirclePlay from '@lucide/svelte/icons/circle-play';
import Crosshair from '@lucide/svelte/icons/crosshair';
import Equal from '@lucide/svelte/icons/equal';
import Eye from '@lucide/svelte/icons/eye';
import Gauge from '@lucide/svelte/icons/gauge';
import GitBranch from '@lucide/svelte/icons/git-branch';
import Hash from '@lucide/svelte/icons/hash';
import IterationCw from '@lucide/svelte/icons/iteration-cw';
import ToggleRight from '@lucide/svelte/icons/toggle-right';
import Zap from '@lucide/svelte/icons/zap';
import Hourglass from '@lucide/svelte/icons/hourglass';
import Keyboard from '@lucide/svelte/icons/keyboard';
import Layers from '@lucide/svelte/icons/layers';
import Lightbulb from '@lucide/svelte/icons/lightbulb';
import ListFilter from '@lucide/svelte/icons/list-filter';
import Monitor from '@lucide/svelte/icons/monitor';
import MousePointerClick from '@lucide/svelte/icons/mouse-pointer-click';
import Play from '@lucide/svelte/icons/play';
import Repeat from '@lucide/svelte/icons/repeat';
import RotateCcw from '@lucide/svelte/icons/rotate-ccw';
import Scaling from '@lucide/svelte/icons/scaling';
import ScrollText from '@lucide/svelte/icons/scroll-text';
import SlidersVertical from '@lucide/svelte/icons/sliders-vertical';
import Split from '@lucide/svelte/icons/split';
import StickyNote from '@lucide/svelte/icons/sticky-note';
import Table from '@lucide/svelte/icons/table';
import Terminal from '@lucide/svelte/icons/terminal';
import Timer from '@lucide/svelte/icons/timer';
import ToggleLeft from '@lucide/svelte/icons/toggle-left';
import TrendingUp from '@lucide/svelte/icons/trending-up';
import type { Component } from 'svelte';

type Icon = Component<{
  size?: number;
  color?: string;
  x?: number;
  y?: number;
  width?: number;
  height?: number;
  'data-signal'?: string;
}>;

/** One Lucide icon per node type in the palette. Unknown types get a plain box. */
const ICONS: Record<string, Icon> = {
  'input.control': CircleDot,
  'input.hardkey': Keyboard,
  'input.executor': Play,
  'input.bank': Layers,
  'input.constant': Hash,
  'input.timer': Timer,
  'logic.not': Ban,
  'logic.and': Ampersand,
  'logic.or': Split,
  'logic.compare': Equal,
  'logic.edge': TrendingUp,
  'route.select': ListFilter,
  'route.table': Table,
  'route.scale': Scaling,
  'route.switch': GitBranch,
  'state.toggle': ToggleLeft,
  'state.cycle': Repeat,
  'state.delay': Hourglass,
  'ma.hardkey': Keyboard,
  'ma.command': Terminal,
  'ma.screen_shortcut': Monitor,
  'encoder.target': Crosshair,
  'encoder.press': MousePointerClick,
  'encoder.cycle_resolution': Gauge,
  'playback.button': CirclePlay,
  'playback.fader': SlidersVertical,
  'bank.select': Layers,
  'bank.indicator': Eye,
  'mapping.default': RotateCcw,
  'led.set': Lightbulb,
  'status.signal': Activity,
  'debug.log': ScrollText,
  'meta.note': StickyNote,
};

export function iconForNode(id: string): Icon {
  return ICONS[id] ?? Box;
}

/** Icon in front of a collapsible palette group. */
const GROUPS: Record<string, Icon> = {
  Eingänge: LogIn,
  Logik: Binary,
  Weichen: GitBranch,
  Zustand: ToggleLeft,
  Ausgänge: LogOut,
  Anzeige: Lightbulb,
  Notiz: StickyNote,
  Vorlagen: LayoutTemplate,
  Signaltypen: Spline,
};

const SIGNALS = {
  bool: ToggleRight,
  pulse: Zap,
  delta: IterationCw,
  number: Hash,
} as const;

/** Ein/Aus, Impuls, Drehschritte, Zahl. */
export function iconForSignal(type: keyof typeof SIGNALS): Icon {
  return SIGNALS[type];
}

export function iconForGroup(category: string): Icon {
  return GROUPS[category] ?? Box;
}
