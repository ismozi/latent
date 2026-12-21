import { useCallback, useEffect, useRef, useState, type ReactNode, type FormEvent } from 'react'
import {
  ArrowRight,
  ArrowUpRight,
  Bookmark,
  Box,
  Braces,
  Check,
  ChevronLeft,
  ChevronRight,
  CircleHelp,
  Clock,
  Copy as CopyIcon,
  Download,
  ExternalLink,
  FlaskConical,
  Folders,
  GitCompareArrows,
  Headphones,
  Library,
  LoaderCircle,
  PackageOpen,
  Play,
  Plus,
  Radar,
  Rocket,
  ScrollText,
  Search,
  Settings2,
  Sparkles,
  Trophy,
  WandSparkles,
  X,
  type LucideIcon,
} from 'lucide-react'
import { request, pct, date, dollars } from './api'
import { Wave } from './Art'
import './digital.css'

type Idea = {
  title: string
  sector: string
  buyer: string
  kind: string
  domain: string
  lens: string
  principle: string
  input: string
  deliver: string
  capability: string
  format: string
  baseline: string
  test: string
  stop: string
  pitch: string
}
type Details = {
  evidence: string
  answer: string
  proof: string
  guess: string
  ok: boolean
  baseline: string
  base_ok: boolean
  control?: string
  control_ok?: boolean
}
type Report = { id: number; model: string; hits: number; posted: number; details: Details[] }
type Source = { title: string; url: string; author: string; license: string }
type Rates = {
  savedTime: number
  wrongTime: number
  buyerRate: number
  price: number
  compute: number
  hourly: number
  minutes: number
  notes: string
}
type Trial = {
  id: number
  idea: Idea
  saved: boolean
  source: string
  assumptions: Rates
  created: number
  n: number
  submissions: Report[]
  base?: number
  control?: number
  controlName?: string
  prompt: string
  sources?: { bank: Record<string, Source>; queries: Source[] }
}
type Hub = {
  ideas: Trial[]
  connected: string
  auto: boolean
  mechanisms: Record<string, string>
  domains: Record<string, string>
  config: { enabled: number; minutes: number; niche: string; due: number; note: string }
}
type Start = { kind: string; domain: string }
type DialogState = 'guide' | 'settings' | 'new' | 'report'
type Tabs = 'Business case' | 'Evidence' | 'Test model' | 'Economics'
type Action = (
  path: string,
  data: unknown,
  then?: (r: { id: number }) => void,
  method?: string,
) => Promise<void>
const nav: [string, LucideIcon][] = [
  ['Discover', Radar],
  ['Experiments', FlaskConical],
  ['Saved', Bookmark],
]
const sections = ['All', 'Model leads', 'Tied', 'Alternative leads', 'Ready']
const symbol: Record<string, [LucideIcon, number]> = {
  scope: [ScrollText, 1],
  archive: [Headphones, 0],
  clone: [Braces, 3],
  witness: [GitCompareArrows, 4],
  bundle: [PackageOpen, 2],
  custom: [Sparkles, 0],
}
const best = (r: Trial) => Math.max(r.base ?? 0, r.control ?? 0)
const status = (r: Trial, s = r.submissions[0]) =>
  !s ? 4 : s.hits > best(r) ? 1 : s.hits === best(r) ? 2 : 3

function Emblem({ r }: { r: Trial }) {
  const [Icon, index] = symbol[r.idea.kind]
  return (
    <span className={'symbol color' + index}>
      <Icon size={21} />
    </span>
  )
}
function Badge({ r }: { r: Trial }) {
  const i = status(r)
  return <span className={'badge tag' + i}>{sections[i]}</span>
}
function Copy({
  text,
  label = 'Copy prompt',
  disabled = false,
}: {
  text: string
  label?: string
  disabled?: boolean
}) {
  const [state, set] = useState('')
  return (
    <button
      type="button"
      className="btn"
      disabled={disabled}
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text)
          set('Copied')
        } catch {
          const el = document.createElement('textarea')
          el.value = text
          const root = document.querySelector('dialog') || document.body
          root.appendChild(el)
          el.select()
          const ok = document.execCommand('copy')
          el.remove()
          set(ok ? 'Copied' : 'Select the text')
        }
        window.setTimeout(() => set(''), 2200)
      }}
    >
      {state === 'Copied' ? <Check size={15} /> : <CopyIcon size={15} />}
      {state || label}
    </button>
  )
}
function download(file: string, value: unknown) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], { type: 'application/json' }))
  const a = document.createElement('a')
  a.href = url
  a.download = file
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function Frame({ heading, close, children }: { heading: string; close: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = ref.current!
    dialog.showModal()
    document.body.style.overflow = 'hidden'
    return () => {
      dialog.close()
      document.body.style.overflow = ''
    }
  }, [])
  return (
    <dialog
      className="wide digital-dialog"
      ref={ref}
      aria-label={heading}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close()
      }}
    >
      <div className="panel">
        <div className="panel-head">
          <h2>{heading}</h2>
          <button className="icon" aria-label="Close dialog" onClick={close}>
            <X />
          </button>
        </div>
        <div className="panel-body">{children}</div>
      </div>
    </dialog>
  )
}

type Open = (r: Trial, tab?: Tabs) => void
function Results({ runs, open, compact = false }: { runs: Trial[]; open: Open; compact?: boolean }) {
  return (
    <div className={'ranking ' + (compact ? 'short' : '')}>
      <div className="rankline t-head">
        <span>Opportunity</span>
        <span>AI vs. alternative</span>
        <span>Outcome</span>
        <span />
      </div>
      {runs.map((r) => {
        const s = r.submissions[0]
        return (
          <button key={r.id} className="rankline finding" onClick={() => open(r)}>
            <span className="entry">
              <Emblem r={r} />
              <span className="row-text">
                <strong>{r.idea.title}</strong>
                <small>
                  {r.source}
                  <i />
                  {r.n} cases
                </small>
              </span>
            </span>
            {s ? (
              <span className="bars">
                {[s.hits, best(r)].map((count, i) => (
                  <span key={i} aria-label={(i ? 'Alternative' : 'Model') + ' ' + count + ' of ' + r.n}>
                    <span>
                      <b style={{ width: (100 * count) / r.n + '%' }} />
                    </span>
                    {Math.round((100 * count) / r.n)}%
                  </span>
                ))}
              </span>
            ) : (
              <span className="muted">Untested</span>
            )}
            <Badge r={r} />
            <ChevronRight className="chevron" size={16} />
          </button>
        )
      })}
      {!runs.length && (
        <div className="empty">
          <Folders size={26} />
          <b>No experiments here yet</b>
          <p>Try a different filter or start a new hypothesis.</p>
        </div>
      )}
    </div>
  )
}
function currentPage() {
  const key = location.hash.slice(1).split('?')[0]
  return nav.find(([page]) => page.toLowerCase() === key)?.[0] || 'Discover'
}
function collection(r: Trial) {
  return r.idea.kind === 'custom' ? 'Original' : r.idea.sector
}
export function Digital() {
  const [hub, update] = useState<Hub>(),
    [page, changePage] = useState(currentPage),
    [query, search] = useState(''),
    [filter, pick] = useState('All')
  const [modal, setModal] = useState<DialogState>(),
    [view, detail] = useState<Trial>(),
    [firstTab, choose] = useState<Tabs>('Business case')
  const [error, fail] = useState(''),
    [alert, warn] = useState(''),
    [busy, loading] = useState(false),
    [preset, setPreset] = useState<Start>()
  const [net, offline] = useState(false)
  const sequence = useRef(0)
  const refresh = useCallback(async () => {
    const id = ++sequence.current
    try {
      const h = await request<Hub>('digital')
      if (id === sequence.current) {
        update(h)
        offline(false)
      }
    } catch {
      if (id === sequence.current) offline(true)
    }
  }, [])
  useEffect(() => {
    refresh()
    const timer = setInterval(refresh, 30000)
    const move = () => {
      changePage(currentPage())
      setModal(undefined)
      pick(new URLSearchParams(location.hash.split('?')[1]).get('outcome') || 'All')
      search('')
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', move)
    return () => {
      clearInterval(timer)
      window.removeEventListener('hashchange', move)
    }
  }, [refresh])
  useEffect(() => {
    if (alert) {
      const t = setTimeout(() => warn(''), 3200)
      return () => clearTimeout(t)
    }
  }, [alert])
  const show = (d?: DialogState) => {
    fail('')
    warn('')
    setModal(d)
  }
  const close = () => show(undefined)
  const openById = async (id: number, t?: Tabs) => {
    try {
      const r = await request<Trial>('digital/ideas/' + id)
      detail(r)
      choose(t ?? (r.submissions.length ? 'Business case' : 'Test model'))
      show('report')
    } catch (e) {
      warn((e as Error).message)
    }
  }
  const open: Open = (r, t) => openById(r.id, t)
  const start = (p?: Start) => {
    setPreset(p)
    show('new')
  }
  const action: Action = async (path, data, then, method = 'POST') => {
    if (busy) return
    loading(true)
    fail('')
    try {
      const r = await request<{ id: number }>('digital/' + path, data, method)
      await refresh()
      if (then) await then(r)
    } catch (e) {
      const msg = (e as Error).message
      if (modal) fail(msg)
      else warn(msg)
    } finally {
      loading(false)
    }
  }
  if (!hub)
    return (
      <div className="loading">
        <img src="/mark.svg" alt="Latent" />
        {net ? 'Could not connect. Retrying…' : 'Opening the opportunity lab…'}
      </div>
    )
  const ideas = hub.ideas
  const ready = ideas.filter((r) => !r.submissions.length),
    done = ideas.filter((r) => r.submissions.length)
  const priority = [...done].sort(
    (a, b) =>
      Number(b.source === 'Public records') - Number(a.source === 'Public records') ||
      status(a) - status(b) ||
      b.id - a.id,
  )
  const filtered = ideas.filter(
    (r) =>
      (page !== 'Saved' || r.saved) &&
      (filter === 'All' || sections[status(r)] === filter) &&
      [r.idea.title, r.idea.buyer, r.idea.sector, r.idea.capability, r.source]
        .join(' ')
        .toLowerCase()
        .includes(query.toLowerCase()),
  )
  function go(filter = 'All') {
    pick(filter)
    search('')
    location.hash = 'experiments' + (filter === 'All' ? '' : '?outcome=' + encodeURIComponent(filter))
  }
  const config = hub.config
  const count = ideas.filter((r) => status(r) === 1).length
  const stats: [LucideIcon, string, number, string][] = [
    [FlaskConical, 'Hypotheses', ideas.length, 'All'],
    [Library, 'Cases tested', done.reduce((n, r) => n + r.n, 0), 'All'],
    [Trophy, 'Model leads', count, 'Model leads'],
    [Clock, 'Ready to test', ready.length, 'Ready'],
  ]
  const newButton = (
    <button className="btn primary" onClick={() => start()}>
      <Plus size={18} />
      New hypothesis
    </button>
  )
  return (
    <div className="digital">
      <header>
        <div className="wrap nav">
          <a className="brand" href="/" title="Operator lab">
            <img src="/mark.svg" alt="" />
            Latent
          </a>
          <nav>
            {nav.map(([label, Icon]) => (
              <a
                key={label}
                className={page === label ? 'active' : ''}
                href={'#' + label.toLowerCase()}
                aria-current={page === label ? 'page' : undefined}
              >
                <Icon size={17} />
                {label}
              </a>
            ))}
          </nav>
          <div className="tools">
            <a className="aux" href="?lab=signals" title="Open the original physical experiments">
              <Box size={16} />
              Signal lab
            </a>
            <i />
            <button
              className="icon"
              aria-label="How it works"
              title="How it works"
              onClick={() => show('guide')}
            >
              <CircleHelp />
            </button>
            <button
              className="icon"
              aria-label="Discovery settings"
              title="Discovery settings"
              onClick={() => show('settings')}
            >
              <Settings2 />
            </button>
          </div>
        </div>
      </header>
      {net && <div className="warn">Could not refresh the lab. Retrying…</div>}
      <main className="wrap">
        {page === 'Discover' ? (
          <>
            <section className="hero">
              <Wave />
              <div className="intro">
                <button
                  className={'engine-state ' + (!config.enabled ? 'paused' : '')}
                  onClick={() => show('settings')}
                >
                  <span />
                  {config.enabled ? 'Discovery active' : 'Discovery paused'}
                </button>
                <h1>Opportunity lab</h1>
                <p>Find digital work where a model has a measurable edge.</p>
                <div className="actions">
                  {newButton}
                  <button className="btn soft" onClick={() => start({ kind: 'scope', domain: 'game' })}>
                    <Play size={16} />
                    Test a model
                  </button>
                </div>
              </div>
            </section>
            <div className="d-stats">
              {stats.map(([Icon, label, value, filter], i) => (
                <button
                  className={'card metric color' + [0, 1, 2, 3][i]}
                  key={label}
                  onClick={() => go(filter)}
                >
                  <span className="symbol">
                    <Icon size={22} />
                  </span>
                  <span>
                    <small>{label}</small>
                    <b>{value}</b>
                  </span>
                </button>
              ))}
            </div>
            <div className="columns">
              <section className="card">
                <div className="card-head">
                  <h2>Experiment results</h2>
                  <button className="link" onClick={() => go()}>
                    View all <ArrowRight size={15} />
                  </button>
                </div>
                <Results runs={priority.slice(0, 5)} open={open} compact />
                <div className="legend">
                  <span>Model</span>
                  <span>Best comparison</span>
                  <button aria-label="How scores work" className="link" onClick={() => show('guide')}>
                    <CircleHelp size={15} />
                  </button>
                </div>
              </section>
              <section className="card queue">
                <div className="card-head">
                  <h2>Ready to test</h2>
                  <div className="count">{ready.length}</div>
                </div>
                {ready.slice(0, 4).map((r) => (
                  <button className="support" key={r.id} onClick={() => open(r)}>
                    <Emblem r={r} />
                    <span className="row-text">
                      <strong>{r.idea.title}</strong>
                      <small>
                        {collection(r)}
                        <i />
                        {r.n} cases
                      </small>
                    </span>
                    <span className="go">
                      <ArrowUpRight size={17} />
                    </span>
                  </button>
                ))}
                {!ready.length && (
                  <div className="empty">
                    <Rocket />
                    Start a new experiment to test a hypothesis.
                  </div>
                )}
                <div className="stretch-button">
                  <button
                    className="btn"
                    disabled={busy}
                    onClick={() => action('transfer', {}, (r) => openById(r.id, 'Business case'))}
                  >
                    <WandSparkles size={16} />
                    Explore another market
                  </button>
                </div>
              </section>
            </div>
            <div className="note">
              Pilot prices are assumptions. Public and synthetic tests are labeled separately.
            </div>
          </>
        ) : (
          <>
            <div className="page-title">
              <div>
                <h1>{page === 'Saved' ? 'Saved opportunities' : 'Experiments'}</h1>
                <p>
                  {page === 'Saved'
                    ? 'Revisit offers, costs and field notes.'
                    : 'Compare models with simpler alternatives and inspect individual decisions.'}
                </p>
              </div>
              {newButton}
            </div>
            <section className="card">
              <div className="filters">
                <div className="search">
                  <Search size={17} />
                  <input
                    type="search"
                    aria-label="Search experiments"
                    value={query}
                    onChange={(e) => search(e.target.value)}
                    placeholder="Search markets or ideas"
                  />
                </div>
                <select aria-label="Outcome" value={filter} onChange={(e) => pick(e.target.value)}>
                  {sections.map((s) => (
                    <option key={s} value={s}>
                      {s === 'All' ? 'All outcomes' : s}
                    </option>
                  ))}
                </select>
              </div>
              {page === 'Saved' && !ideas.some((r) => r.saved) ? (
                <div className="empty">
                  <Bookmark />
                  <b>Your shortlist is empty</b>
                  <p>Open an experiment and select Save.</p>
                </div>
              ) : (
                <Results runs={filtered} open={open} />
              )}
            </section>
          </>
        )}
      </main>
      {modal && (
        <Frame
          key={modal + (modal === 'report' ? view!.id + ':' + view!.submissions.length : '')}
          heading={
            modal === 'guide'
              ? 'How it works'
              : modal === 'settings'
                ? 'Discovery settings'
                : modal === 'new'
                  ? 'New hypothesis'
                  : 'Experiment details'
          }
          close={close}
        >
          {modal === 'guide' ? (
            <Guide />
          ) : modal === 'settings' ? (
            <Schedule hub={hub} save={(data) => action('schedule', data, close, 'PUT')} />
          ) : modal === 'new' ? (
            <Create
              hub={hub}
              preset={preset}
              action={action}
              load={(id) => openById(id, 'Test model')}
              busy={busy}
            />
          ) : (
            view && (
              <Review
                trial={view}
                initial={firstTab}
                hub={hub}
                action={action}
                start={start}
                busy={busy}
                reload={(t) => openById(view.id, t)}
              />
            )
          )}
          {error && (
            <div className="warn" role="alert">
              {error}
            </div>
          )}
          {busy && (
            <div className="working">
              <LoaderCircle className="spin" size={16} />
              Working…
            </div>
          )}
        </Frame>
      )}
      {alert && (
        <div className="toast" role="status">
          {alert}
          <button className="icon" onClick={() => warn('')}>
            <X size={14} />
          </button>
        </div>
      )}
    </div>
  )
}

function Guide() {
  return (
    <>
      <h3>Find an expensive decision</h3>
      <p>
        Start with something a buyer already pays to do. Ask what evidence the work leaves behind, what a
        model might infer, and how the buyer could verify the output cheaply.
      </p>
      <h3>Set up a fair test</h3>
      <p>
        In New hypothesis, generate an original task, use a built-in challenge, or import cases you control.
        Give a fresh model chat only the blind prompt. Paste its answer array back to grade it.
      </p>
      <h3>Check the strongest alternative</h3>
      <p>
        A lead means more correct answers than the strongest included comparison. A tie points to a simpler
        way to deliver the work. Some comparisons assume a person has already structured the data. Look at
        that assumption before deciding whether AI adds value.
      </p>
      <p>
        The dashboard uses the latest submission for each experiment. Small trials help choose what to test
        next. They cannot prove a general capability, novelty or demand.
      </p>
      <h3>Test willingness to pay</h3>
      <p>
        Open Business case for a pilot offer and a reason to walk away. Use Economics to set an estimated fee,
        review time and expenses. Record actual buyer feedback before treating a price as credible.
      </p>
      <h3>What ran here</h3>
      <p>
        Codex answered the five starter prompts in one conversation, before seeing their individual answer
        keys. It also authored the synthetic generators. The Blender exercise uses public community labels.
        The rest are simulations. A fresh model and independent cases are the next checks.
      </p>
      <p>
        Discovery prepares cross-market tests locally. Hosted mode uses copy and paste. A self-hosted instance
        can connect to a model endpoint. Signal lab preserves the original physical experiments.
      </p>
    </>
  )
}
function Schedule({ hub, save }: { hub: Hub; save: (v: unknown) => void }) {
  const c = hub.config
  const [on, toggle] = useState(!!c.enabled)
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        const fd = new FormData(e.currentTarget)
        save({ enabled: on, minutes: Number(fd.get('minutes')), niche: fd.get('niche') })
      }}
    >
      <div className="spread">
        <h2>Scheduled discovery</h2>
        <button
          type="button"
          className="toggle"
          role="switch"
          aria-label="Scheduled discovery"
          aria-checked={on}
          onClick={() => toggle(!on)}
        >
          <i />
        </button>
      </div>
      <p>
        While this workspace is awake, each cycle prioritizes transferring the largest observed advantage to
        an untested market. There are 20 built-in pairings.
      </p>
      <div className="callout">
        <Clock size={17} />
        <div>
          <b>{c.enabled ? 'Next cycle · ' + date(c.due) : 'Schedule paused'}</b>
          <p>{c.note}</p>
        </div>
      </div>
      <label>
        Interval
        <select name="minutes" defaultValue={c.minutes}>
          {Array.from(new Set([15, 30, 60, 180, 360, 720, 1440, 10080, c.minutes])).map((n) => (
            <option value={n} key={n}>
              {n === 10080
                ? 'Weekly'
                : n === 1440
                  ? 'Daily'
                  : n === 60
                    ? 'Hourly'
                    : 'Every ' + n + ' minutes'}
            </option>
          ))}
        </select>
      </label>
      <label>
        Default focus for original hypotheses
        <textarea name="niche" defaultValue={c.niche} minLength={3} maxLength={350} required />
      </label>
      <h3>{hub.connected ? 'Connected · ' + hub.connected : 'Copy and paste mode'}</h3>
      <p>
        {hub.auto
          ? 'The configured endpoint will test synthetic and generated challenges, then propose new tasks once the built-in pairings are exhausted. Imported cases are excluded.'
          : 'Scheduled cycles prepare blind prompts. Model calls are manual. When all pairings are covered, use New hypothesis for original problems.'}
      </p>
      <div className="end">
        <button className="btn primary">Save settings</button>
      </div>
    </form>
  )
}

const example = {
  title: 'Reconcile license renewals',
  buyer: 'Software procurement teams',
  sector: 'Software',
  format:
    'Return the excess number of licenses paid for as a string. Use 0 when everyone is covered and no paid seat is unused.',
  baseline: 'Assume no excess licenses',
  cases: [
    { evidence: '3 paid seats, 2 active users', answer: '1', baseline: '0' },
    { evidence: '17 active users, 17 subscriptions', answer: '0', baseline: '0' },
    {
      evidence: '24 seats include 2 free seats. 21 users consume the free seats first.',
      answer: '3',
      baseline: '0',
    },
    { evidence: '10 licenses, 4 hires and 6 existing users', answer: '0', baseline: '0' },
  ],
}
function parse(raw: string) {
  return JSON.parse(
    raw
      .trim()
      .replace(/^```(?:json)?\s*/i, '')
      .replace(/\s*```$/, ''),
  )
}
function Prompt({ text }: { text: string }) {
  return (
    <div className="prompt">
      <textarea readOnly aria-label="Prompt" onFocus={(e) => e.target.select()} value={text} />
      <div className="actions">
        <Copy text={text} />
        <button
          type="button"
          className="link"
          onClick={() => download('blind-prompt.json', { prompt: text })}
        >
          <Download size={15} />
          Download
        </button>
      </div>
    </div>
  )
}
function Create({
  hub,
  preset,
  load,
  action,
  busy,
}: {
  hub: Hub
  preset?: Start
  action: Action
  load: (id: number) => void
  busy: boolean
}) {
  const [tab, set] = useState(preset?.kind === 'archive' ? 3 : preset ? 1 : 0),
    [niche, describe] = useState(hub.config.niche),
    [idea, prompt] = useState(''),
    [error, fail] = useState('')
  const [kind, select] = useState(preset?.kind || 'scope')
  async function invent() {
    try {
      const r = await request<{ prompt: string }>('digital/propose', { niche })
      prompt(r.prompt)
      fail('')
    } catch (e) {
      fail((e as Error).message)
    }
  }
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const fd = new FormData(e.currentTarget)
    fail('')
    if (tab === 1) {
      action('simulate', { kind, domain: fd.get('domain'), count: Number(fd.get('count')) }, (r) =>
        load(r.id),
      )
      return
    }
    try {
      const value = parse(String(fd.get('proposal')))
      if (!value || !Array.isArray(value.cases)) throw Error()
      action('import?generated=' + (tab === 0), value, (r) => load(r.id))
    } catch {
      fail('Paste a JSON object with a cases array. The example shows the expected format.')
    }
  }
  return (
    <>
      <div className="switch stretch">
        {['Original idea', 'Built-in test', 'Import JSON', 'Ticket CSV'].map((t, i) => (
          <button
            key={t}
            className={tab === i ? 'selected' : ''}
            onClick={() => {
              set(i)
              fail('')
            }}
          >
            {t}
          </button>
        ))}
      </div>
      {tab === 3 ? (
        <TicketImport action={action} busy={busy} load={load} />
      ) : (
        <form key={tab} onSubmit={submit}>
          {tab === 1 ? (
            <>
              <label>
                Economic opportunity
                <select
                  aria-label="Economic opportunity"
                  value={kind}
                  onChange={(e) => select(e.target.value)}
                >
                  {Object.entries(hub.mechanisms).map(([k, m]) => (
                    <option key={k} value={k}>
                      {m}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Industry
                <select aria-label="Industry" name="domain" defaultValue={preset?.domain || 'game'}>
                  {Object.entries(hub.domains).map(([k, m]) => (
                    <option key={k} value={k}>
                      {m}
                    </option>
                  ))}
                </select>
              </label>
              <div className="callout">
                <FlaskConical size={17} />
                <div>
                  <b>Synthetic benchmark</b>
                  <p>
                    {
                      (
                        {
                          scope: 'Match differently worded deliverables with a contract and paid invoices.',
                          clone:
                            'Infer an executable pricing rule from examples. Each rule is checked against 20 unseen orders.',
                          bundle: 'Assemble the cheapest combination that covers the brief.',
                          witness: 'Find an input that breaks equivalence between two pricing policies.',
                        } as Record<string, string>
                      )[kind]
                    }
                  </p>
                </div>
              </div>
              <label>
                Cases per test
                <input name="count" type="number" min="4" max="60" defaultValue={12} required />
              </label>
              <div className="end">
                <button disabled={busy} className="btn primary">
                  <Play size={15} />
                  Create blind test
                </button>
              </div>
            </>
          ) : (
            <>
              {tab === 0 ? (
                <>
                  <h3>What already costs someone money?</h3>
                  <p>
                    Describe a niche, expensive decision or overlooked digital asset. A model will propose an
                    offer and build a test that could disprove it.
                  </p>
                  <label>
                    Your focus
                    <textarea
                      maxLength={350}
                      minLength={3}
                      name="focus"
                      value={niche}
                      onChange={(e) => {
                        describe(e.target.value)
                        prompt('')
                      }}
                      required
                    />
                  </label>
                  <div className="actions">
                    <button
                      className="btn primary"
                      type="button"
                      disabled={niche.trim().length < 3}
                      onClick={invent}
                    >
                      <Sparkles size={16} />
                      Build discovery prompt
                    </button>
                    {hub.connected && (
                      <button
                        className="btn"
                        type="button"
                        disabled={busy}
                        onClick={() => action('invent', { niche }, (r) => load(r.id))}
                      >
                        Ask {hub.connected}
                      </button>
                    )}
                  </div>
                  {idea && (
                    <>
                      <p>
                        Give this to a model in a separate chat. Review its proposed answers and comparison
                        before importing. Use a fresh chat for the blind test.
                      </p>
                      <Prompt text={idea} />
                    </>
                  )}
                </>
              ) : (
                <>
                  <h3>Bring your own benchmark</h3>
                  <p>
                    Include 4–200 independent cases with known answers and a prediction from your chosen
                    comparison method. Use data you have permission to process. Omit identifying details.
                  </p>
                </>
              )}
              {(tab === 2 || idea) && (
                <>
                  <label>
                    {tab === 2 ? 'Challenge JSON' : 'Model proposal'}
                    <textarea
                      className="code"
                      name="proposal"
                      required
                      placeholder="Paste the full JSON object here"
                    />
                  </label>
                  <div className="spread">
                    <button type="button" className="link" onClick={() => download('example.json', example)}>
                      <Download size={15} />
                      Example JSON
                    </button>
                    <button className="btn primary" disabled={busy}>
                      Import and test
                    </button>
                  </div>
                  <p className="hint">
                    Grades exact strings after trimming and ignoring case. Your imported evidence and answers
                    persist in this workspace.
                  </p>
                </>
              )}
            </>
          )}
          {error && (
            <div className="warn" role="alert">
              {error}
            </div>
          )}
        </form>
      )}
    </>
  )
}
function Review({
  trial: r,
  initial,
  action,
  start,
  hub,
  busy,
  reload,
}: {
  trial: Trial
  initial: Tabs
  action: Action
  start: (p?: Start) => void
  hub: Hub
  busy: boolean
  reload: (t: Tabs) => void
}) {
  const [tab, setTab] = useState(initial),
    [id, choose] = useState(r.submissions[0]?.id)
  const s = r.submissions.find((s) => s.id === id)
  const a = r.idea
  const tabs: Tabs[] = s
    ? ['Business case', 'Evidence', 'Test model', 'Economics']
    : ['Business case', 'Test model', 'Economics']
  const [saved, save] = useState(r.saved)
  return (
    <>
      <div className="detail-title">
        <Emblem r={r} />
        <div>
          <h2>{a.title}</h2>
          <small>
            {a.sector} · {r.source} · {r.n} cases
          </small>
        </div>
        <button
          className={'btn mark ' + (saved ? 'marked' : '')}
          onClick={() => action('ideas/' + r.id + '/save', {}, () => save(!saved), 'PUT')}
          disabled={busy}
        >
          <Bookmark size={15} fill={saved ? 'currentColor' : 'none'} />
          {saved ? 'Saved' : 'Save'}
        </button>
      </div>
      <div className="switch stretch tabs">
        {tabs.map((t) => (
          <button className={t === tab ? 'selected' : ''} key={t} onClick={() => setTab(t)}>
            {t}
          </button>
        ))}
      </div>
      {tab === 'Business case' && (
        <>
          {s ? (
            <Summary trial={r} s={s} evidence={() => setTab('Evidence')} />
          ) : (
            <div className="callout">
              <FlaskConical size={17} />
              <div>
                <b>Ready for a blind test</b>
                <p>{a.capability || a.format}</p>
                <button className="link" onClick={() => setTab('Test model')}>
                  Test a model <ArrowRight size={15} />
                </button>
              </div>
            </div>
          )}
          {a.principle && (
            <>
              <h3>Why this could work</h3>
              <p>{a.principle}</p>
            </>
          )}
          <h3>Who pays</h3>
          <p>{a.buyer}</p>
          {a.input && (
            <>
              <h3>What they provide</h3>
              <p>{a.input}</p>
            </>
          )}
          {a.deliver && (
            <>
              <h3>What they get</h3>
              <p>{a.deliver}</p>
            </>
          )}
          {a.test && (
            <>
              <h3>First paid pilot</h3>
              <p>{a.test}</p>
            </>
          )}
          {a.stop && (
            <>
              <h3>When to walk away</h3>
              <p>{a.stop}</p>
            </>
          )}
          {a.pitch && (
            <div className="offer">
              <b>Offer to test</b>
              <p>{a.pitch}</p>
              <Copy text={a.pitch} label="Copy offer" />
            </div>
          )}
          {a.kind === 'archive' && (
            <button className="link" onClick={() => start(r.idea)}>
              Test your own ticket archive <ArrowRight size={15} />
            </button>
          )}
          <div className="end">
            <button className="btn" onClick={() => setTab('Economics')}>
              Estimate costs
            </button>
            <button className="btn primary" onClick={() => setTab('Test model')}>
              Test a model <ArrowRight size={15} />
            </button>
          </div>
        </>
      )}
      {tab === 'Evidence' && s && (
        <>
          {r.submissions.length > 1 && (
            <label>
              Submission
              <select value={id} onChange={(e) => choose(Number(e.target.value))}>
                {r.submissions.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.model} · {v.hits}/{r.n} · #{v.id}
                  </option>
                ))}
              </select>
            </label>
          )}
          <Summary trial={r} s={s} />
          <Evidence key={s.id} r={r} s={s} />
        </>
      )}
      {tab === 'Test model' && (
        <RunTest r={r} connected={hub.connected} action={action} reload={reload} busy={busy} start={start} />
      )}
      {tab === 'Economics' && <Economics r={r} action={action} busy={busy} reload={reload} />}
    </>
  )
}
function Summary({ trial: r, s, evidence }: { trial: Trial; s: Report; evidence?: () => void }) {
  const diff = s.hits - best(r)
  const controls = r.control != null
  const matched = s.details.filter((d) => d.guess.toUpperCase().trim() !== 'NONE')
  return (
    <>
      <div className="summary-stat">
        <div>
          <small>Model</small>
          <strong>
            {s.hits}/{r.n}
          </strong>
        </div>
        <div>
          <small>Baseline</small>
          <strong>
            {r.base}/{r.n}
          </strong>
        </div>
        {controls && (
          <div>
            <small>Other test</small>
            <strong>
              {r.control}/{r.n}
            </strong>
          </div>
        )}
        <div>
          <small>Lead</small>
          <strong className={diff > 0 ? 'lead' : ''}>
            {diff > 0 ? '+' : ''}
            {Math.round((100 * diff) / r.n)} pp
          </strong>
        </div>
      </div>
      <p className="hint">
        {s.model} ·{' '}
        {r.sources
          ? 'Community duplicate links'
          : r.source === 'Synthetic'
            ? 'Generated evidence'
            : r.source === 'Generated'
              ? 'Model-generated key, verify independently'
              : 'User-supplied key'}
      </p>
      {evidence ? (
        <div className="callout">
          <Radar size={18} />
          <div>
            <b>
              {diff > 0
                ? 'The model won this test'
                : diff === 0
                  ? 'A simpler method tied the model'
                  : 'The alternative did better'}
            </b>
            <p>
              {r.idea.kind === 'archive'
                ? matched.filter((m) => m.ok).length +
                  ' of ' +
                  matched.length +
                  ' proposed links were correct. Route suggestions to a support agent for review.'
                : diff === 0
                  ? 'Check how much manual work the other method needs to prepare its inputs. That step may be worth automating.'
                  : diff > 0
                    ? 'Repeat with independent examples and the buyer’s existing workflow before quoting a price.'
                    : 'Look at the misses before investing more time in this idea.'}
            </p>
            <button className="link" onClick={evidence}>
              Inspect the evidence <ArrowRight size={15} />
            </button>
          </div>
        </div>
      ) : (
        <div className="explain">
          <p>
            <b>Baseline</b> · {r.idea.baseline}
          </p>
          {controls && (
            <p>
              <b>Other test</b> · {r.controlName}
            </p>
          )}
          {r.idea.kind === 'witness' && (
            <p>
              The boundary test uses structured numeric limits. A person or parser would still have to extract
              them from text.
            </p>
          )}
          {r.sources && (
            <p>
              32 Blender questions, 24 available originals and 8 intentionally missing answers. Each question
              is scored against the community link using only the titles. No-match decisions count too. Search
              thresholds were set after model answers were recorded, before grading.
            </p>
          )}
          <p>
            The lead is the difference in percentage points against the best included alternative. These
            results describe this sample only.
          </p>
        </div>
      )}
    </>
  )
}
function Citation({ source }: { source: Source }) {
  const version = source.license.split(' ').pop()
  return (
    <div className="citation">
      <a target="_blank" rel="noreferrer" href={source.url}>
        {source.title} <ExternalLink size={12} />
      </a>
      <small>
        {source.author} · Blender Stack Exchange ·{' '}
        <a
          target="_blank"
          rel="noreferrer"
          href={'https://creativecommons.org/licenses/by-sa/' + version + '/'}
        >
          {source.license}
        </a>
      </small>
    </div>
  )
}
function Evidence({ r, s }: { r: Trial; s: Report }) {
  const [miss, filter] = useState(false),
    [idx, set] = useState(0)
  const available = s.details.map((_, i) => i).filter((i) => !miss || !s.details[i].ok)
  const i = available[idx],
    d = s.details[i]
  const bank = r.sources?.bank
  return (
    <>
      <div className="spread trial-bar">
        <div className="actions">
          <button className="icon" aria-label="Previous case" disabled={!idx} onClick={() => set(idx - 1)}>
            <ChevronLeft />
          </button>
          <select value={idx} aria-label="Case" onChange={(e) => set(Number(e.target.value))}>
            {available.map((i, j) => (
              <option key={i} value={j}>
                Case {i + 1} of {r.n}
              </option>
            ))}
          </select>
          <button
            className="icon"
            aria-label="Next case"
            disabled={idx === available.length - 1}
            onClick={() => set(idx + 1)}
          >
            <ChevronRight />
          </button>
        </div>
        <label className="check">
          <input
            type="checkbox"
            disabled={s.hits === r.n}
            checked={miss}
            onChange={(e) => {
              filter(e.target.checked)
              set(0)
            }}
          />
          Misses ({r.n - s.hits})
        </label>
      </div>
      <div className="case-card">
        <small>Input</small>
        {r.sources ? <Citation source={r.sources.queries[i]} /> : <p className="pre">{d.evidence}</p>}
        <div className="answers">
          {[
            ['Model', d.guess],
            ['Valid answer', d.answer],
            ['Baseline', d.baseline],
            ...(d.control ? [['Other test', d.control]] : []),
          ].map(([label, v]) => (
            <div key={label}>
              <small>{label}</small>
              <b>{v}</b>
            </div>
          ))}
        </div>
        <span className={'badge ' + (d.ok ? 'tag1' : 'tag3')}>{d.ok ? 'Correct' : 'Miss'}</span>
        {bank?.[d.answer] ? <Citation source={bank[d.answer]} /> : <p>{d.proof}</p>}
        {bank && !d.ok && bank[d.guess.toUpperCase()] && (
          <>
            <small>Model suggestion</small>
            <Citation source={bank[d.guess.toUpperCase()]} />
          </>
        )}
      </div>
      {bank && (
        <details>
          <summary>Archive titles and attribution</summary>
          {Object.entries(bank).map(([k, v]) => (
            <div key={k} className="archive-row">
              <b>{k}</b>
              <Citation source={v} />
            </div>
          ))}
        </details>
      )}
      <div className="end">
        <button
          className="btn"
          onClick={() =>
            download('experiment-' + r.id + '.json', {
              idea: r.idea,
              source: r.source,
              sources: r.sources,
              prompt: r.prompt,
              result: s,
            })
          }
        >
          <Download size={16} />
          Export evidence
        </button>
      </div>
    </>
  )
}
function RunTest({
  r,
  action,
  connected,
  reload,
  busy,
  start,
}: {
  r: Trial
  action: Action
  connected: string
  reload: (t: Tabs) => void
  busy: boolean
  start: (s?: Start) => void
}) {
  const [error, fail] = useState('')
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const fd = new FormData(e.currentTarget)
    try {
      const answers = parse(String(fd.get('answers')))
      if (!Array.isArray(answers)) throw Error()
      fail('')
      action('ideas/' + r.id + '/submit', { model: fd.get('model'), answers }, () => reload('Evidence'))
    } catch {
      fail('Paste a JSON array of quoted strings, one for each case.')
    }
  }
  return (
    <>
      <p>
        Copy the prompt into a fresh chat with the model you want to test. The answer key stays in Latent.
        Only use evidence you have permission to share.
      </p>
      <Prompt text={r.prompt} />
      {connected && (
        <button
          className="btn"
          disabled={busy}
          onClick={() => action('ideas/' + r.id + '/solve', {}, () => reload('Evidence'))}
        >
          Send prompt to {connected}
        </button>
      )}
      <form onSubmit={submit}>
        <label>
          Model name
          <input name="model" required maxLength={80} placeholder="Model and version" />
        </label>
        <label>
          Model response · {r.n} answers
          <textarea
            name="answers"
            className="code"
            required
            placeholder={'["first answer", "second answer", …]'}
          />
        </label>
        {error && (
          <div className="warn" role="alert">
            {error}
          </div>
        )}
        <div className="end">
          {r.idea.kind !== 'archive' && r.idea.kind !== 'custom' && (
            <button type="button" className="btn" onClick={() => start(r.idea)}>
              Fresh cases
            </button>
          )}
          <button className="btn primary" disabled={busy}>
            Grade answers <ArrowRight size={15} />
          </button>
        </div>
      </form>
      {r.submissions.length > 0 && (
        <p className="hint">
          This adds a comparison on the same cases. Prior submissions stay in Evidence. Use a fresh chat that
          has never seen the answer key.
        </p>
      )}
    </>
  )
}
function Economics({
  r,
  action,
  busy,
  reload,
}: {
  r: Trial
  action: Action
  busy: boolean
  reload: (t: Tabs) => void
}) {
  const [v, change] = useState<Rates>(() =>
      Object.assign({ savedTime: 15, wrongTime: 3, buyerRate: 60 }, r.assumptions),
    ),
    [saved, toggle] = useState(false)
  const cost = (v.minutes / 60) * v.hourly + v.compute
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        action(
          'ideas/' + r.id + '/cost',
          v,
          () => {
            toggle(true)
            reload('Economics')
          },
          'PUT',
        )
      }}
    >
      <p>
        Estimate the economics of one pilot. Prices are assumptions in USD. Replace them with buyer quotes and
        measured costs.
      </p>
      <div className="rate-grid">
        {(
          [
            ['price', 'Pilot price ($)'],
            ['compute', 'Model and tool cost ($)'],
            ['minutes', 'Total labor (minutes)'],
            ['hourly', 'Labor cost ($/hour)'],
          ] as const
        ).map(([key, label]) => (
          <label key={key}>
            {label}
            <input
              type="number"
              min={0}
              step=".01"
              value={v[key]}
              onChange={(e) => {
                change({ ...v, [key]: Number(e.target.value) })
                toggle(false)
              }}
              required
            />
          </label>
        ))}
      </div>
      <div className="summary-stat">
        <div>
          <small>Cost</small>
          <strong>{dollars(cost)}</strong>
        </div>
        <div>
          <small>Net before overhead</small>
          <strong className={cost < v.price ? 'lead' : ''}>{dollars(v.price - cost)}</strong>
        </div>
        <div>
          <small>Margin</small>
          <strong>{v.price ? pct((v.price - cost) / v.price) : '—'}</strong>
        </div>
      </div>
      {r.idea.kind === 'archive' && r.submissions[0] && (
        <BuyerValue
          r={r}
          v={v}
          update={(data) => {
            change(data)
            toggle(false)
          }}
        />
      )}
      <label>
        Field notes
        <textarea
          maxLength={3000}
          value={v.notes}
          onChange={(e) => {
            change({ ...v, notes: e.target.value })
            toggle(false)
          }}
          placeholder="What did the buyer confirm? What would rule this out?"
        />
      </label>
      <div className="end">
        <button className="btn primary" disabled={busy}>
          {saved ? 'Saved' : 'Save assumptions'}
        </button>
      </div>
    </form>
  )
}

function BuyerValue({ r, v, update }: { r: Trial; v: Rates; update: (data: Rates) => void }) {
  const rows = r.submissions[0].details
  function counts(fn: (d: Details) => string) {
    let good = 0,
      bad = 0
    for (const row of rows) {
      const guess = fn(row).trim().toUpperCase()
      if (guess === 'NONE') continue
      if (guess === row.answer) good++
      else bad++
    }
    return { good, bad }
  }
  const model = counts((d) => d.guess),
    ref = counts((d) => (r.control! > r.base! ? d.control! : d.baseline))
  const extra = model.good - ref.good,
    fewer = ref.bad - model.bad
  const value = (((extra * v.savedTime + fewer * v.wrongTime) / r.n) * v.buyerRate) / 60
  return (
    <section className="buyer-value">
      <h3>Would the buyer break even?</h3>
      <p>
        Across {r.n} tickets the model suggested {model.good} correct and {model.bad} wrong links. The best
        comparison suggested {ref.good} correct and {ref.bad} wrong links. Abstentions count as zero time
        saved.
      </p>
      <div className="rate-grid">
        {(
          [
            ['savedTime', 'Net minutes saved per correct link'],
            ['wrongTime', 'Minutes lost per wrong link'],
            ['buyerRate', 'Buyer labor cost ($/hour)'],
          ] as const
        ).map(([key, label]) => (
          <label key={key}>
            {label}
            <input
              type="number"
              min={0}
              step=".01"
              value={v[key]}
              onChange={(e) => update({ ...v, [key]: Number(e.target.value) })}
              required
            />
          </label>
        ))}
      </div>
      <div className="callout">
        <Clock size={17} />
        <div>
          <b>
            {value > 0
              ? dollars(Math.round(value * 100) / 100) + ' estimated savings per ticket'
              : 'No positive savings under these assumptions'}
          </b>
          <p>
            {value > 0
              ? 'At this performance and price the buyer would need ' +
                Math.ceil(v.price / value).toLocaleString('en-US') +
                ' similar tickets to recover the pilot fee.'
              : 'Check the time assumptions and compare with the current workflow.'}{' '}
            This extrapolates from a small sample. Include verification time in the estimates.
          </p>
        </div>
      </div>
    </section>
  )
}
function TicketImport({ action, busy, load }: { action: Action; busy: boolean; load: (id: number) => void }) {
  const [error, fail] = useState('')
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const fd = new FormData(e.currentTarget)
    const file = fd.get('ticket') as File
    if (!file || file.size > 100000) {
      fail('Choose a CSV file up to 100 KB.')
      return
    }
    try {
      action('tickets', { title: fd.get('title'), csv: await file.text() }, (v) => load(v.id))
    } catch {
      fail('Unable to read this file.')
    }
  }
  return (
    <form onSubmit={submit}>
      <h3>Replay solved tickets</h3>
      <p>
        Use a redacted CSV with the columns <b>ticket</b> and <b>original</b>. Pair each incoming question
        with the title of a past issue that solved it. Leave the second column empty for a genuine no-match
        case.
      </p>
      <a className="link" href="/tickets.csv" download>
        <Download size={15} />
        Example CSV
      </a>
      <label>
        Experiment name
        <input name="title" defaultValue="Support archive replay" required minLength={2} maxLength={80} />
      </label>
      <label>
        Ticket history
        <input type="file" name="ticket" accept=".csv,text/csv" required />
      </label>
      <p className="hint">
        Use 4–100 unique tickets with 2–26 distinct original titles. Only import records you are allowed to
        use. They persist in this workspace. A blind prompt includes the titles and omits their links.
      </p>
      {error && <div className="warn">{error}</div>}
      <div className="end">
        <button className="btn primary" disabled={busy}>
          Build ticket test
        </button>
      </div>
    </form>
  )
}
