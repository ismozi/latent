import { createRoot } from 'react-dom/client'
import { useCallback, useEffect, useRef, useState } from 'react'
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Bookmark,
  ChevronRight,
  CircleHelp,
  Compass,
  FlaskConical,
  History,
  Layers,
  LayoutGrid,
  Lightbulb,
  Pause,
  Play,
  Plus,
  Search,
  Settings2,
  Target,
  X,
  type LucideIcon,
} from 'lucide-react'
import { type Lab, type Run, type Panel, request, date, idText, pct, marketsFor, pending, gain } from './api'
import { MarketIcon, MarketRow, Modality, Price, Status, Workspace, useLab } from './shared'
import { Tile, Wave, Spark } from './Art'
import { Overlay } from './panels'
import './style.css'
import { Digital } from './digital'
import { Operator } from './operator'

const pages: [string, LucideIcon][] = [
  ['Overview', LayoutGrid],
  ['Experiments', FlaskConical],
  ['Opportunities', Lightbulb],
  ['Library', BookOpen],
]
const currentPage = () =>
  pages.find(([name]) => name.toLowerCase() === location.hash.slice(1))?.[0] ?? 'Overview'

function Nav({ page }: { page: string }) {
  const { open, go } = useLab()
  return (
    <header>
      <div className="wrap nav">
        <button className="brand" onClick={() => go('Overview')}>
          <img src="/mark.svg" alt="" />
          Latent
        </button>
        <nav>
          {pages.map(([name, Icon]) => (
            <a
              key={name}
              className={page === name ? 'active' : ''}
              aria-current={page === name ? 'page' : undefined}
              href={'#' + name.toLowerCase()}
            >
              <Icon size={17} />
              {name}
            </a>
          ))}
        </nav>
        <div className="tools">
          <a className="icon" aria-label="Opportunity lab" title="Opportunity lab" href="/">
            <Compass size={19} />
          </a>
          <button
            className="icon"
            title="Lab guide"
            aria-label="Lab guide"
            onClick={() => open({ type: 'guide' })}
          >
            <CircleHelp />
          </button>
          <button
            className="icon"
            title="Activity"
            aria-label="Activity"
            onClick={() => open({ type: 'activity' })}
          >
            <History />
          </button>
          <i />
          <button
            className="icon"
            title="Engine settings"
            aria-label="Engine settings"
            onClick={() => open({ type: 'settings' })}
          >
            <Settings2 />
          </button>
        </div>
      </div>
    </header>
  )
}

function NewButton() {
  const { open } = useLab()
  return (
    <button className="btn primary" onClick={() => open({ type: 'create' })}>
      <Plus size={19} />
      New experiment
    </button>
  )
}

function Hero() {
  const { lab, notify, refresh, open } = useLab()
  const [saving, setSaving] = useState(false)
  const { enabled, minutes } = lab.settings
  async function toggle() {
    setSaving(true)
    try {
      await request('settings', { enabled: !enabled, minutes }, 'PUT')
      await refresh()
      notify(
        enabled
          ? 'Automatic runs paused. You can still run experiments manually.'
          : 'Automatic runs resumed.',
      )
    } catch (e) {
      notify((e as Error).message)
    } finally {
      setSaving(false)
    }
  }
  return (
    <section className="hero">
      <Wave />
      <div className="intro">
        <button
          className={'engine-state ' + (!enabled ? 'paused' : '')}
          onClick={() => open({ type: 'settings' })}
        >
          <span />
          {enabled ? 'Engine active' : 'Engine paused'}
        </button>
        <h1>Discovery engine</h1>
        <p>Uncover valuable signals through blind experiments.</p>
        <div className="actions">
          <NewButton />
          <button className="btn soft" onClick={toggle} disabled={saving}>
            {enabled ? <Pause size={16} /> : <Play size={16} />}
            {enabled ? 'Pause' : 'Resume'} engine
          </button>
        </div>
      </div>
    </section>
  )
}

function Stats() {
  const { lab } = useLab()
  const done = lab.runs.filter((r) => r.status === 'Complete')
  const n = done.reduce((s, r) => s + r.n, 0)
  const results = done.slice(0, 18).reverse()
  const timeline = results.map((r) => r.finished!)
  const acc = done.reduce((s, r) => s + r.correct, 0) / (n || 1)
  const low = Math.min(...timeline),
    high = Math.max(...timeline)
  const counts = timeline.map((_, i) => {
    const t = low + ((high - low) * i) / (timeline.length - 1 || 1)
    return timeline.filter((v) => v <= t).length
  })
  const opportunityValues = lab.matches.map((m) => m.price)
  const c = (v: number) => v.toLocaleString('en-US')
  const stats: [LucideIcon, string, string, number[], string][] = [
    [FlaskConical, 'Experiments', c(lab.runs.length), counts, 'Cumulative completions over time'],
    [Layers, 'Blind trials', c(n), results.map((r) => r.n), 'Held-out trial count per completed run'],
    [
      Target,
      'Avg. accuracy',
      n ? pct(acc) : '—',
      results.map((r) => r.accuracy),
      'Accuracy per run. The average is weighted by trial count.',
    ],
    [
      Lightbulb,
      'Opportunities',
      c(lab.matches.length),
      opportunityValues,
      'Estimated pilot prices by evidence rank',
    ],
  ]
  return (
    <div className="stats">
      {stats.map(([Icon, name, value, series, hint], i) => (
        <div
          className={'card stat color' + i}
          key={name}
          title={i === 3 ? hint : hint + ' · Last ' + timeline.length + ' runs'}
        >
          <div>
            <div className="stat-label">
              <Icon size={18} />
              {name}
            </div>
            <b>{value}</b>
          </div>
          <Spark id={i} data={series} />
        </div>
      ))}
    </div>
  )
}

function RunsTable({ runs, compact = false }: { runs: Run[]; compact?: boolean }) {
  const { open } = useLab()
  return (
    <div className={'table ' + (compact ? 'compact' : '')}>
      <div className="t-head t-grid">
        <span>Experiment</span>
        {!compact && (
          <>
            <span className="condition">Conditions</span>
            <span className="time">Created</span>
          </>
        )}
        <span>Accuracy</span>
        {!compact && <span className="gain">vs. baseline</span>}
        <span>Status</span>
        <span />
      </div>
      {runs.map((r) => (
        <button className="t-grid t-row" key={r.id} onClick={() => open({ type: 'experiment', id: r.id })}>
          <span className="run-name">
            <Tile code={r.code} />
            <span className="row-text">
              <strong>{r.task.title}</strong>
              <small>
                <Modality kind={r.task.kind} />
                <i />
                {pending(r) ? r.done + '/' : ''}
                {r.n} trials
              </small>
            </span>
          </span>
          {!compact && (
            <>
              <span className="condition">{r.level}</span>
              <span className="time">{date(r.created)}</span>
            </>
          )}
          <span className="acc">
            {r.status === 'Complete' ? pct(r.accuracy) : '—'}
            {(r.status === 'Complete' || r.status === 'Running') && (
              <span>
                <i style={{ width: pct(pending(r) ? r.done / r.n : r.accuracy) }} />
              </span>
            )}
          </span>
          {!compact && <span className="gain">{r.status === 'Complete' ? gain(r) : '—'}</span>}
          <span>
            <Status r={r} />
          </span>
          <ChevronRight size={17} className="chevron" />
        </button>
      ))}
    </div>
  )
}

function SectionHead({ title, page }: { title: string; page: string }) {
  const { go } = useLab()
  return (
    <div className="card-head">
      <h2>{title}</h2>
      <button className="link" onClick={() => go(page)}>
        View all <ArrowRight size={15} />
      </button>
    </div>
  )
}
function Overview() {
  const { lab } = useLab()
  const matches = [...lab.matches].sort((a, b) => b.price - a.price)
  return (
    <>
      <Hero />
      <Stats />
      <div className="columns">
        <section className="card">
          <SectionHead title="Recent experiments" page="Experiments" />
          <RunsTable compact runs={lab.runs.slice(0, 5)} />
          {!lab.runs.length && <Empty title="Start your first experiment" />}
        </section>
        <section className="card top-markets">
          <SectionHead title="Top opportunities" page="Opportunities" />
          {matches.slice(0, 5).map((m) => (
            <MarketRow m={m} key={m.id} />
          ))}
          {!matches.length && (
            <Empty
              title="No market matches yet"
              body="Matches appear after a run clears the accuracy and baseline checks."
            />
          )}
        </section>
      </div>
    </>
  )
}
function Empty({ title, body }: { title: string; body?: string }) {
  return (
    <div className="empty">
      <Compass size={26} />
      <strong>{title}</strong>
      {body && <p>{body}</p>}
    </div>
  )
}
function Filter({
  value,
  change,
  placeholder,
}: {
  value: string
  change: (s: string) => void
  placeholder: string
}) {
  return (
    <div className="search">
      <Search size={17} />
      <input
        type="search"
        placeholder={placeholder}
        aria-label={placeholder}
        value={value}
        onChange={(e) => change(e.target.value)}
      />
    </div>
  )
}
const kinds = ['Audio', 'Video', 'Image', 'Geometry', 'Physics', 'Data']
function Experiments() {
  const { lab } = useLab()
  const [q, query] = useState(''),
    [kind, setKind] = useState(''),
    [status, setStatus] = useState(''),
    [count, setCount] = useState(20)
  const filtered = lab.runs.filter(
    (r) =>
      (r.task.title + ' ' + idText(r.id) + ' ' + r.level).toLowerCase().includes(q.toLowerCase()) &&
      (!kind || kind === r.task.kind) &&
      (!status || r.status === status),
  )
  return (
    <>
      <div className="page-title">
        <div>
          <h1>Experiments</h1>
          <p>Explore blind runs, compare methods and inspect the evidence.</p>
        </div>
        <NewButton />
      </div>
      <section className="card">
        <div className="filters">
          <Filter value={q} change={query} placeholder="Search experiments" />
          <select aria-label="Signal type" value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="">All signals</option>
            {kinds.map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
          <select aria-label="Run status" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All statuses</option>
            {['Complete', 'Running', 'Queued', 'Cancelled', 'Failed'].map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        </div>
        <RunsTable runs={filtered.slice(0, count)} />
        {!filtered.length && (
          <Empty title="No experiments found" body="Try another search or change the filters." />
        )}
        {filtered.length > count && (
          <div className="more">
            <button className="btn" onClick={() => setCount((c) => c + 20)}>
              Load more
            </button>
          </div>
        )}
      </section>
    </>
  )
}

function Opportunities() {
  const { lab, open } = useLab()
  const [q, query] = useState(''),
    [view, setView] = useState('Matched'),
    [sort, sortBy] = useState('Evidence')
  const all = marketsFor(lab)
  const rows = all
    .filter(
      (m) =>
        ((view === 'Matched' && m.run) || (view === 'Saved' && m.saved) || view === 'All markets') &&
        (m.title + ' ' + m.keywords + ' ' + m.buyer).toLowerCase().includes(q.toLowerCase()),
    )
    .sort((a, b) => (sort === 'Evidence' ? (b.score || 0) - (a.score || 0) : b.price - a.price))
  return (
    <>
      <div className="page-title">
        <div>
          <h1>Opportunities</h1>
          <p>Match discoveries to potential buyers. Values are estimated pilot prices in USD.</p>
        </div>
        <button className="btn primary" onClick={() => open({ type: 'editMarket' })}>
          <Plus size={18} />
          Add market
        </button>
      </div>
      <div className="filters outside">
        <div className="switch">
          {['Matched', 'Saved', 'All markets'].map((v) => (
            <button className={view === v ? 'selected' : ''} key={v} onClick={() => setView(v)}>
              {v}
            </button>
          ))}
        </div>
        <Filter value={q} change={query} placeholder="Search markets" />
        <select aria-label="Sort markets" value={sort} onChange={(e) => sortBy(e.target.value)}>
          <option>Evidence</option>
          <option>Est. value</option>
        </select>
      </div>
      <div className="grid">
        {rows.map((m) => {
          const run = lab.runs.find((r) => r.id === m.run)
          return (
            <button key={m.id} className="card box" onClick={() => open({ type: 'market', id: m.id })}>
              <div className="spread">
                <MarketIcon m={m} />
                <Price m={m} />
              </div>
              <h2>
                {m.title} {m.saved && <Bookmark size={16} fill="currentColor" />}
              </h2>
              <strong>{m.buyer}</strong>
              <p>{m.use}</p>
              <div className="box-foot">
                {run ? pct(run.accuracy) + ' accuracy · ' + run.n + ' trials' : 'Awaiting a match'}
                <ArrowUpRight size={16} />
              </div>
            </button>
          )
        })}
      </div>
      {!rows.length && (
        <Empty
          title={view === 'Saved' ? 'No saved matches here' : 'No matching markets'}
          body={
            view === 'Saved'
              ? 'Open an opportunity and save it for later.'
              : 'Try a different search or browse all markets.'
          }
        />
      )}
    </>
  )
}

function Library() {
  const { open, lab } = useLab()
  const [q, query] = useState(''),
    [kind, setKind] = useState('')
  const templates = Object.entries(lab.problems).filter(
    ([, t]) => (!kind || t.kind === kind) && (t.title + ' ' + t.tags).toLowerCase().includes(q.toLowerCase()),
  )
  return (
    <>
      <div className="page-title">
        <div>
          <h1>Problem library</h1>
          <p>Choose a simulator or bring labeled measurements from the field.</p>
        </div>
        <button className="btn primary" onClick={() => open({ type: 'create', code: 'custom' })}>
          <Plus size={18} />
          Import dataset
        </button>
      </div>
      <div className="filters outside">
        <Filter value={q} change={query} placeholder="Search problems" />
        <select aria-label="Signal type" value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="">All signals</option>
          {kinds.slice(0, -1).map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
      </div>
      <div className="grid">
        {templates.map(([code, t]) => (
          <button className="card box" key={code} onClick={() => open({ type: 'template', code })}>
            <div className="spread">
              <Tile code={code} />
              <Modality kind={t.kind} />
            </div>
            <h2>{t.title}</h2>
            <p>{t.description}</p>
            <div className="box-foot">
              Explore problem
              <ArrowRight size={16} />
            </div>
          </button>
        ))}
      </div>
      {!templates.length && <Empty title="No problems found" body="Try a different term or signal." />}
    </>
  )
}

function App() {
  const [lab, set] = useState<Lab>(),
    [page, changePage] = useState(currentPage),
    [panel, show] = useState<Panel>()
  const [toast, message] = useState(''),
    [error, setError] = useState(false)
  const timer = useRef(0),
    seq = useRef(0)
  const notify = useCallback((msg: string) => {
    message(msg)
    clearTimeout(timer.current)
    timer.current = window.setTimeout(() => message(''), 4400)
  }, [])
  const refresh = useCallback(async () => {
    const id = ++seq.current
    try {
      const data = await request<Lab>('lab')
      if (id === seq.current) {
        set(data)
        setError(false)
      }
    } catch {
      if (id === seq.current) setError(true)
    }
  }, [])
  const live = lab?.runs.some(pending)
  useEffect(() => {
    refresh()
    const tick = window.setInterval(refresh, live ? 800 : 10000)
    return () => clearInterval(tick)
  }, [refresh, live])
  useEffect(() => {
    const change = () => {
      changePage(currentPage())
      show(undefined)
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', change)
    return () => window.removeEventListener('hashchange', change)
  }, [])
  const go = (name: string) => {
    location.hash = name.toLowerCase()
    show(undefined)
    window.scrollTo(0, 0)
  }
  if (!lab)
    return (
      <div className="loading">
        <img src="/mark.svg" alt="Latent" />
        {error ? 'Unable to connect to the engine. Retrying…' : 'Loading workspace…'}
      </div>
    )
  return (
    <Workspace.Provider value={{ lab, notify, refresh, open: show, close: () => show(undefined), go }}>
      <Nav page={page} />
      {error && <div className="warn">Connection lost. Reconnecting…</div>}
      <main className="wrap">
        {page === 'Overview' ? (
          <Overview />
        ) : page === 'Experiments' ? (
          <Experiments />
        ) : page === 'Library' ? (
          <Library />
        ) : (
          <Opportunities />
        )}
      </main>
      {panel && <Overlay key={panel.type + ('id' in panel ? panel.id : '')} panel={panel} />}
      {toast && (
        <div className="toast" role="status">
          {toast}
          <button className="icon" aria-label="Close message" onClick={() => message('')}>
            <X size={16} />
          </button>
        </div>
      )}
    </Workspace.Provider>
  )
}
const lab = new URLSearchParams(location.search).get('lab')
createRoot(document.querySelector('#root')!).render(
  lab === 'signals' ? <App /> : lab === 'digital' ? <Digital /> : <Operator />,
)
