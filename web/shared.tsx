import { createContext, useContext } from 'react'
import {
  Activity,
  AudioLines,
  Box,
  Cable,
  Check,
  Clock3,
  Database,
  FileImage,
  Film,
  Focus,
  Headphones,
  LoaderCircle,
  MonitorSmartphone,
  Orbit,
  Package,
  Printer,
  Scissors,
  Sun,
  Wrench,
  X,
  Sparkles,
  type LucideIcon,
} from 'lucide-react'
import { type Lab, type Run, type Panel, type Market, dollars } from './api'

export const Workspace = createContext<{
  lab: Lab
  open: (p: Panel) => void
  close: () => void
  refresh: () => Promise<void>
  notify: (s: string) => void
  go: (page: string) => void
}>(null!)
export const useLab = () => useContext(Workspace)
export function Modality({ kind }: { kind: string }) {
  const Icon: LucideIcon =
    (
      {
        Audio: AudioLines,
        Image: FileImage,
        Video: Film,
        Geometry: Box,
        Physics: Orbit,
        Data: Database,
      } as Record<string, LucideIcon>
    )[kind] || Activity
  return (
    <span className="modality">
      <Icon size={15} />
      {kind}
    </span>
  )
}
export function Status({ r }: { r: Run }) {
  const Icon =
    r.status === 'Complete'
      ? Check
      : r.status === 'Running'
        ? LoaderCircle
        : r.status === 'Queued'
          ? Clock3
          : X
  return (
    <span className={'status ' + r.status}>
      <Icon size={13} />
      {r.status}
    </span>
  )
}
export function MarketIcon({ m }: { m: Market }) {
  const Symbol =
    [MonitorSmartphone, Wrench, Scissors, Printer, Package, Headphones, Focus, Cable, Sun][Number(m.id)] ||
    Sparkles
  return (
    <span className={'symbol color' + ([0, 1, 2, 3, 1, 0, 3, 2, 3][Number(m.id)] ?? 0)}>
      <Symbol size={21} />
    </span>
  )
}
export function Price({ m }: { m: Market }) {
  return (
    <span className="price">
      {dollars(m.price)}
      <small>Est. value</small>
    </span>
  )
}
export function MarketRow({ m }: { m: Market }) {
  const { open } = useLab()
  return (
    <button className="market-row" onClick={() => open({ type: 'market', id: m.id })}>
      <MarketIcon m={m} />
      <span className="row-text">
        <strong>{m.title}</strong>
        <small>{m.buyer}</small>
      </span>
      <Price m={m} />
    </button>
  )
}
