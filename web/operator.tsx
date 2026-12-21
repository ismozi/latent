import { useEffect, useState, type ReactNode } from 'react'
import {
  ArrowUpRight,
  ArrowRight,
  Aperture,
  ChevronDown,
  Compass,
  CirclePlay,
  Database,
  Download,
  FileText,
  FlaskConical,
  LoaderCircle,
  RefreshCw,
  SlidersHorizontal,
  Sparkles,
} from 'lucide-react'
import { Wave } from './Art'
import './operator.css'

type Quote = [string, number]
type Offer = {
  ownBy?: string
  ticker: string
  filed: string
  expiry: string
  low: number
  high: number
  offer: string
  history: string
  excerpt: string
  window: Quote[]
  final?: number
  result?: string
  resolved?: string
  exit?: Quote
  fill?: number
}
type Edition = {
  seed: number
  stats: { tried: number; kept: number; disconnected: number }
  baseline: { inverse: number; random: number; trials: number }
  levels: { par: number }[]
  proof: { states: number }[]
}
type Market = {
  total: number
  median: number
  zero: number
  sample: { title: string; url: string; price: number; reviews: number }[]
}
type Prize = {
  original: number
  archive: number
  plain: number
  best: { codec: string }
  record: number
  ceiling: number
  trials: { codec: string; bytes: number }[]
  blocks: number[][]
  source: string
  rules: string
  dataset: string
}
const base = '/operator/'
const money = (n: number) => n.toLocaleString('en-US', { style: 'currency', currency: 'USD' })
const signed = (n: number) => (n > 0 ? '+' : '') + money(n)
const whole = (n: number) => n.toLocaleString('en-US')
const short = (d: string) =>
  new Date(d + 'T12:00:00Z').toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' })
const mb = (n: number) => (n / 1e6).toFixed(2) + ' MB'
const read = async <T,>(url: string): Promise<T> => {
  const response = await fetch(url)
  if (!response.ok) throw Error('Could not read ' + url)
  return response.json()
}
function Source({ url, children }: { url: string; children: ReactNode }) {
  return (
    <a href={url} target="_blank" rel="noopener noreferrer" className="op-source">
      {children}
      <ArrowUpRight size={14} />
    </a>
  )
}
function Stat({ name, value, detail }: { name: string; value: string; detail: string }) {
  return (
    <div className="op-stat">
      <small>{name}</small>
      <b>{value}</b>
      <span>{detail}</span>
    </div>
  )
}
function Figure({ rank }: { rank: number }) {
  return (
    <svg className="op-figure" viewBox="0 0 110 64" fill="none" aria-hidden="true">
      {rank === 1 ? (
        <>
          <defs>
            <linearGradient id="chartTop" x1="0" y1="0" x2="0" y2="1">
              <stop stopColor="currentColor" stopOpacity=".3" />
              <stop offset="1" stopColor="currentColor" stopOpacity="0" />
            </linearGradient>
          </defs>
          <path d="M5 47L16 38 24 41 36 24 49 31 62 17 74 24 87 11 99 14V60H5Z" fill="url(#chartTop)" />
          <path d="M5 28H104" stroke="currentColor" strokeDasharray="4 4" opacity=".45" />
          <path
            d="M5 47L16 38 24 41 36 24 49 31 62 17 74 24 87 11 99 14"
            stroke="currentColor"
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <circle cx="99" cy="14" r="7" fill="currentColor" opacity=".18" />
          <circle cx="99" cy="14" r="3.6" fill="currentColor" />
        </>
      ) : rank === 0 ? (
        <>
          {Array.from({ length: 24 }, (_, i) => (
            <rect
              key={i}
              x={(i % 6) * 16 + 8}
              y={Math.floor(i / 6) * 15 + 3}
              height="12"
              width="13"
              rx="3"
              fill="currentColor"
              opacity={[5, 8, 9, 12, 17, 20, 22].includes(i) ? 0.34 : 0.09}
            />
          ))}
          <path d="M15 9H30V39H62V54H94" stroke="currentColor" strokeDasharray="3 3" strokeWidth="2" />
          <circle cx="15" cy="9" r="5" fill="currentColor" />
          <rect
            x="89"
            y="49"
            width="10"
            height="10"
            transform="rotate(45 94 54)"
            rx="2"
            fill="currentColor"
          />
        </>
      ) : (
        Array.from({ length: 23 }, (_, i) => (
          <rect
            key={i}
            x={5 + i * 4.5}
            y={32 - (1 - i / 28) * (19 + 8 * Math.sin(i * 2.25))}
            width="2.7"
            height={(1 - i / 28) * (38 + 16 * Math.sin(i * 2.25))}
            rx="1.35"
            fill="currentColor"
            opacity={0.48 + i * 0.022}
          />
        ))
      )}
    </svg>
  )
}
const cases = [
  ['Puzzle factory', 'Digital products', '20 editions tested'],
  ['Tender replay', 'Own capital', '0 of 7 in base case'],
  ['Prize test', 'Cash competitions', '2.54× the size limit'],
]
const ids = ['factory', 'tenders', 'prize']
function Field({
  label,
  n,
  change,
  max = 100,
  step = 1,
}: {
  label: string
  n: number
  change: (n: number) => void
  max?: number
  step?: number
}) {
  return (
    <label>
      {label}
      <input
        type="number"
        min={0}
        max={max}
        step={step}
        value={n}
        onChange={(e) => change(Math.max(0, Math.min(max, Number(e.target.value))))}
      />
    </label>
  )
}
function Replay({ rows }: { rows: Offer[] }) {
  const [fee, setFee] = useState(25),
    [bps, setBps] = useState(10),
    [days, setDays] = useState(1),
    [chosen, select] = useState('YEXT')
  const table = rows.map((o) => {
    const cost = (at: number) => at * 99 * (1 + bps / 10000) + fee
    const quotes = o.window.slice(0, days)
    const fill = quotes.find(([d, v]) => (!o.ownBy || o.ownBy >= d) && cost(v) < o.low * 99)
    const [when, entry] = fill || quotes[0] || ['', 0]
    const floor = o.low * 99 - cost(entry)
    const net = o.final ? o.final * 99 - cost(entry) : 0
    return {
      ...o,
      entry,
      when,
      floor,
      net,
      pass: !!fill,
      all: o.final ? o.final * 99 - cost(o.window[0][1]) : 0,
    }
  })
  const done = table.filter((o) => o.final),
    qualified = done.filter((o) => o.pass),
    gross = qualified.reduce((s, t) => s + t.net, 0)
  const chosenRow = table.find((o) => o.ticker === chosen)!
  const r = chosenRow
  const all = done.reduce((s, t) => s + t.all, 0)
  const delta = r.fill && r.exit && r.final ? 99 * (1 - r.fill) * (r.final - r.exit[1]) : 0
  function csv() {
    const content = [
      'Ticker,Filed,Reference close date,Reference price,Floor,Final,Qualifies,Simulated net,Fee,Basis points,Window,Ownership cutoff,Offer,Result',
      ...table.map((t) =>
        [
          t.ticker,
          t.filed,
          t.when,
          t.entry || '',
          t.low,
          t.final || '',
          t.pass && t.final ? 'Yes' : !t.final ? 'Unresolved' : 'No',
          t.pass && t.final ? t.net.toFixed(2) : '',
          fee,
          bps,
          days,
          t.ownBy || '',
          t.offer,
          t.result,
        ].join(','),
      ),
    ].join('\n')
    const a = document.createElement('a')
    a.href = URL.createObjectURL(new Blob([content], { type: 'text/csv' }))
    a.download = 'tender-replay.csv'
    a.click()
    setTimeout(() => URL.revokeObjectURL(a.href), 5000)
  }
  return (
    <div className="op-replay">
      <div className="op-row op-heading">
        <div>
          <h2>Odd-lot tenders</h2>
          <p>Could a new 99-share holder get priority and cover costs at the lowest offer price?</p>
        </div>
        <button className="op-btn" onClick={csv}>
          <Download size={16} />
          Export CSV
        </button>
      </div>
      <div className="op-stats">
        <Stat
          name="Qualifying offers"
          value={qualified.length + ' of ' + done.length}
          detail={days === 1 ? 'First session after filing' : 'First qualifying close within 10 sessions'}
        />
        <Stat
          name="Simulated net"
          value={signed(gross)}
          detail={qualified.length ? 'After modeled fees, before tax' : 'No qualifying offers'}
        />
        <Stat
          name="Largest position"
          value={money(Math.max(0, ...qualified.map((t) => t.entry * 99)))}
          detail="Share cost before fees"
        />
        <Stat name="Enter all seven" value={signed(all)} detail="At the first post-filing close" />
      </div>
      <div className="op-controls">
        <span>
          <SlidersHorizontal size={17} />
          Replay settings
        </span>
        <Field label="Fee per tender ($)" n={fee} change={setFee} max={500} step={0.5} />
        <Field label="Entry cost (bps)" n={bps} change={setBps} max={500} />
        <label>
          Window
          <select value={days} onChange={(e) => setDays(+e.target.value)}>
            <option value={1}>First session</option>
            <option value={10}>Up to 10 sessions</option>
          </select>
        </label>
        <button
          className="op-source"
          onClick={() => {
            setFee(25)
            setBps(10)
            setDays(1)
            select('YEXT')
          }}
        >
          Reset
        </button>
      </div>
      {days > 1 && (
        <p className="op-note">
          Exploratory rule chosen after inspecting the sample. Stop at the first qualifying close or seven
          calendar days before the original deadline, whichever comes first.
        </p>
      )}
      <div className="op-split">
        <div className="op-list">
          <div className="op-trow op-th">
            <span>Issuer</span>
            <span>Close</span>
            <span>Floor</span>
            <span>Final</span>
            <span>Paper net</span>
          </div>
          {table.map((o) => (
            <button
              key={o.ticker}
              className={'op-trow ' + (chosen === o.ticker ? 'op-selected' : '')}
              aria-pressed={chosen === o.ticker}
              onClick={() => select(o.ticker)}
            >
              <b>{o.ticker}</b>
              <span>{o.entry ? money(o.entry) : '—'}</span>
              <span>{money(o.low)}</span>
              <span>{o.final ? money(o.final) : '—'}</span>
              <span className={o.pass && o.final ? 'op-good' : 'op-soft'}>
                {!o.final ? 'Pending' : o.ownBy ? 'Excluded' : o.pass ? signed(o.net) : 'Skipped'}
              </span>
            </button>
          ))}
          <small>
            Select an issuer to see its filing and outcome. Skipped offers show their first close. Pending
            offers are excluded from results.
          </small>
        </div>
        <aside className="op-record">
          <div className="op-row">
            <h3>
              {r.ticker} · {r.resolved ? 'Completed' : 'Unresolved'}
            </h3>
            <small>Filed {short(r.filed)}</small>
          </div>
          <p>
            {r.when
              ? 'On ' +
                short(r.when) +
                ', 99 shares at ' +
                money(r.entry) +
                ' cost ' +
                money(99 * r.entry) +
                '. The offer ' +
                (r.low === r.high
                  ? 'was fixed at ' + money(r.low)
                  : 'ranged from ' + money(r.low) + ' to ' + money(r.high)) +
                '.'
              : 'No trading session after this filing was available at the snapshot date.'}
          </p>
          {r.ownBy && (
            <p>
              <strong>Excluded from priority.</strong> The issuer required beneficial ownership by{' '}
              {short(r.ownBy)}, before this filing. The ordinary offer eventually filled in full.
            </p>
          )}
          {r.entry > 0 && (
            <div className="op-pair">
              <span>Net at the offer floor</span>
              <b>{signed(r.floor)}</b>
            </div>
          )}
          {r.exit && (
            <>
              <div className="op-pair">
                <span>General acceptance rate</span>
                <b>{(r.fill! * 100).toFixed(1).replace('.0', '')}%</b>
              </div>
              <div className="op-pair">
                <span>Estimated priority benefit</span>
                <b>{signed(delta)}</b>
              </div>
            </>
          )}
          <p>
            {r.fill === 1
              ? 'The issuer accepted all eligible shares. Odd-lot priority added no value here.'
              : r.exit
                ? 'Compare full acceptance with selling the unfilled portion at ' +
                  money(r.exit[1]) +
                  ' on ' +
                  short(r.exit[0]) +
                  ', the first close after final results. This is a proxy for the value of priority.'
                : 'No settlement is assumed. The original deadline was ' +
                  r.expiry +
                  '. Check for amendments.'}
          </p>
          {r.pass && r.final && (
            <p>
              A 10% decline after a canceled offer would lose about {money(99 * r.entry * 0.1)} before costs.
            </p>
          )}
          <details>
            <summary>
              Ownership clause <ChevronDown size={15} />
            </summary>
            <p>…{r.excerpt}…</p>
          </details>
          <div className="op-links">
            <Source url={r.offer}>SEC offer</Source>
            {r.result && <Source url={r.result}>Final filing</Source>}
            <Source url={'https://finance.yahoo.com/quote/' + r.ticker + '/history/'}>Price history</Source>
          </div>
        </aside>
      </div>
      <div className="op-notes">
        <h3>What the replay can establish</h3>
        <p>
          These ten handpicked 2026 filings include seven completed tenders and three unresolved cases. Assume
          one eligible owner with 99 shares in total who tenders all at the clearing price, meets broker
          deadlines and claims priority. Limit the purchase cost to the offer floor less fees. Closing prices
          approximate fills. They do not prove execution.
        </p>
        <p>
          Utah Medical required earlier ownership for priority. The unfiltered comparison counts it as an
          ordinary tender because the issuer accepted all valid tenders. Yext and Arbutus prorated ordinary
          tenders. Tax, FX, capital costs and changes or cancellations can erase the spread. No trades were
          made.
        </p>
        <div className="op-links">
          <Source url="https://www.sec.gov/edgar/search/">Search EDGAR</Source>
          <a className="op-source" href={base + 'tenders.json'} download>
            <Database size={14} />
            Download evidence
          </a>
        </div>
      </div>
    </div>
  )
}
function Factory({ initial, market }: { initial: Edition; market: Market }) {
  const [pack, setPack] = useState(initial),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(false)
  const [price, setPrice] = useState(2.99),
    [cut, setCut] = useState(30),
    [spend, setSpend] = useState(100)
  const original = initial.seed === pack.seed
  const path = original ? base : '/api/editions/' + pack.seed + '/'
  const net = price * (1 - cut / 100)
  async function generate() {
    setBusy(true)
    setError(false)
    try {
      const seed = crypto.getRandomValues(new Uint32Array(1))[0] >>> 1
      setPack(await read<Edition>('/api/editions/' + seed + '/report.json'))
    } catch {
      setError(true)
    } finally {
      setBusy(false)
    }
  }
  const b = pack.baseline
  return (
    <div>
      <div className="op-row op-heading">
        <div>
          <h2>Twinwake puzzle factory</h2>
          <p>Generate two mazes, solve them together and keep goals with one shortest route.</p>
        </div>
        <button className="op-btn" onClick={generate} disabled={busy}>
          {busy ? <LoaderCircle size={16} /> : <RefreshCw size={16} />}
          {busy ? 'Generating…' : 'Generate edition'}
        </button>
      </div>
      {error && (
        <p role="alert">
          Could not generate an edition. Check that the Python server is running and try again.
        </p>
      )}
      <div className="op-game">
        <div>
          <div className="op-eyebrow">OFFLINE GAME &nbsp; / &nbsp; EDITION {pack.seed}</div>
          <h2>Twinwake</h2>
          <p>
            One move guides two probes. Use walls to hold one still, then bring them home together. Four
            sectors, mirrored controls and hints from any position.
          </p>
          <div className="op-links">
            <a
              target="_blank"
              rel="noreferrer"
              href={path + (original ? 'twinwake.html' : 'play.html')}
              className="op-btn op-primary"
            >
              <CirclePlay size={17} />
              Play game
            </a>
            <a href={path + 'twinwake.zip'} className="op-btn" download>
              <Download size={16} />
              Download ZIP
            </a>
            {original && (
              <a className="op-btn" href={base + 'twinwake-demo.zip'} download>
                <Download size={16} />
                6-level demo
              </a>
            )}
          </div>
        </div>
        <div className="op-board" aria-hidden>
          {Array.from({ length: 25 }, (_, i) => (
            <i
              key={i}
              className={
                [0, 1, 4, 8, 12, 14, 16, 20, 21, 24].includes(i)
                  ? 'wall'
                  : i === 6
                    ? 'a'
                    : i === 18
                      ? 'b'
                      : i === 3
                        ? 'goal-a'
                        : i === 22
                          ? 'goal-b'
                          : ''
              }
            />
          ))}
        </div>
      </div>
      <div className="op-stats">
        <Stat
          name="Maze pairs sampled"
          value={whole(pack.stats.tried)}
          detail={whole(pack.stats.disconnected) + ' disconnected'}
        />
        <Stat name="Random goals" value={b.random + ' / ' + b.trials} detail="Met the route constraints" />
        <Stat
          name="Solver-selected goals"
          value={b.inverse + ' / ' + b.trials}
          detail="Same connected pairs"
        />
        <Stat name="Finished game" value={pack.levels.length + ' levels'} detail={'3–19 moves at par'} />
      </div>
      <div className="op-notes">
        <h3>What the solver adds</h3>
        <p>
          For each connected pair, the solver tries every reachable combination of positions. It looks for a
          unique shortest path at the desired length. The control picks one random goal per maze. Final checks
          require separate moves for the two probes and reject repeated routes. Player enjoyment still needs
          testing.
        </p>
        <p>
          Across 20 additional editions, solver-selected goals passed the route test on{' '}
          <strong>963 of 1,791</strong> connected pairs. Random placement passed on 35. A separate checker
          verified the minimum move count and unique solution at that length for all 960 retained levels.
        </p>
        <div className="op-links">
          <a className="op-source" href={path + (original ? 'levels.json' : 'report.json')} download>
            <FileText size={15} />
            Solutions and test data
          </a>
          <a className="op-source" href={base + 'validation.json'} download>
            20-edition results <Download size={14} />
          </a>
          {!original && (
            <button className="op-source" onClick={() => setPack(initial)}>
              Return to first edition
            </button>
          )}
        </div>
      </div>
      <div className="op-research">
        <div>
          <h3>Will anyone buy it?</h3>
          <p>
            Among {market.total} Steam games released in June 2026 with Puzzle, Minimalist and Logic tags and
            a US list price up to $4.99, the median was <strong>{market.median} visible review</strong>.{' '}
            {market.zero} had none. Review counts are a proxy for attention. Sales are unknown.
          </p>
          <details className="op-cohort">
            <summary>Inspect all {market.total} store pages</summary>
            {market.sample.map((g) => (
              <div key={g.url} className="op-pair">
                <Source url={g.url}>{g.title}</Source>
                <span>
                  {money(g.price)} · {g.reviews} review{g.reviews === 1 ? '' : 's'}
                </span>
              </div>
            ))}
            <a href={base + 'comparables.json'} className="op-source" download>
              <Download size={15} />
              Download snapshot
            </a>
          </details>
        </div>
        <div>
          <h3>Break-even calculator</h3>
          <p>No listing or sales yet. Set assumptions in USD.</p>
          <div className="op-econ">
            <Field label="Price ($)" n={price} change={setPrice} step={0.01} />
            <Field label="Fees (%)" n={cut} change={setCut} />
            <Field label="Fixed cost ($)" n={spend} change={setSpend} max={100000} />
          </div>
          <p>
            {net > 0 ? (
              <>
                <strong>{whole(Math.ceil(spend / net))} paid copies</strong> at {money(net)} each after the
                assumed fee. Excludes tax and refunds.
              </>
            ) : (
              'No proceeds at these settings.'
            )}
          </p>
        </div>
      </div>
    </div>
  )
}
function PrizeTest({ p }: { p: Prize }) {
  const methods = Array.from(new Set(p.trials.map((t) => t.codec)))
    .map((name) => ({ name, n: Math.min(...p.trials.filter((t) => t.codec === name).map((t) => t.bytes)) }))
    .sort((a, b) => a.n - b.n)
  return (
    <div>
      <div className="op-row op-heading">
        <div>
          <h2>Hutter Prize for lossless compression</h2>
          <p>Can an automated search shrink the official billion-byte file enough to win?</p>
        </div>
        <Source url={p.source}>Prize site</Source>
      </div>
      <div className="op-stats">
        <Stat name="Published minimum award" value="€5,000" detail="Requires at least 1% improvement" />
        <Stat name="Archive alone" value={mb(p.archive)} detail={whole(p.original) + ' bytes verified'} />
        <Stat
          name="Prize size budget"
          value={mb(p.ceiling)}
          detail="Compressor plus self-extracting archive"
        />
        <Stat name="Payout" value="€0" detail="Failed size test · no submission" />
      </div>
      <div className="op-research">
        <div>
          <h3>Search on the first megabyte</h3>
          <p>{p.trials.length} trials across five codec settings. Smallest output per setting, in bytes.</p>
          {methods.map((m, i) => (
            <div key={i} className="op-bar">
              <span>{m.name}</span>
              <i>
                <i style={{ width: m.n / 3600 + '%', background: i ? '#c4b5ff' : '#7042f6' }} />
              </i>
              <b>{whole(m.n)}</b>
            </div>
          ))}
        </div>
        <div>
          <h3>Full-file verification</h3>
          <p>
            The winning pipeline substitutes 15 common phrases and XML fragments with control bytes before{' '}
            {p.best.codec}. It decoded all {p.blocks.length} blocks byte for byte. The archive saved{' '}
            {whole(p.plain - p.archive)} bytes versus the same block codec without substitutions.
          </p>
          <p>
            The posted record was {whole(p.record)} bytes. This archive alone exceeds the test budget by{' '}
            {mb(p.archive - p.ceiling)}, even before adding the required executables. Stop this search unless
            the compression model changes.
          </p>
        </div>
      </div>
      <div className="op-notes">
        <h3>Independent checks</h3>
        <p>
          The contest also limits execution time, memory and disk. This experiment checks size and
          reversibility. Confirm current record claims with the organizers before any future attempt.
        </p>
        <div className="op-links">
          <Source url={p.rules}>Contest rules</Source>
          <Source url="https://mattmahoney.net/dc/text.html">Compression records</Source>
          <Source url={p.dataset}>enwik9 ZIP · 308 MiB</Source>
          <a className="op-source" href={base + 'prize.json'} download>
            Download trials <Download size={14} />
          </a>
        </div>
      </div>
    </div>
  )
}
export function Operator() {
  const [tab, setTab] = useState(Math.max(0, ids.indexOf(location.hash.slice(1))))
  const [data, load] = useState<[{ offers: Offer[] }, Edition, Prize, Market]>()
  const [failure, failed] = useState(false)
  useEffect(() => {
    Promise.all([
      read<{ offers: Offer[] }>(base + 'tenders.json'),
      read<Edition>(base + 'levels.json'),
      read<Prize>(base + 'prize.json'),
      read<Market>(base + 'comparables.json'),
    ])
      .then(load)
      .catch(() => failed(true))
    const change = () => setTab(Math.max(0, ids.indexOf(location.hash.slice(1))))
    window.addEventListener('hashchange', change)
    return () => window.removeEventListener('hashchange', change)
  }, [])
  function pick(i: number) {
    setTab(i)
    history.replaceState(null, '', '#' + ids[i])
    if (window.innerWidth < 740) document.querySelector('.op-detail')?.scrollIntoView({ block: 'start' })
  }
  return (
    <div className="operator">
      <header>
        <div className="wrap op-nav">
          <a href="/" className="brand">
            <img src="/mark.svg" alt="" />
            Latent
          </a>
          <nav>
            <a className="active" href="/">
              <Aperture size={17} />
              Operator lab
            </a>
            <a href="?lab=digital">
              <Compass size={17} />
              Discovery lab
            </a>
            <a href="?lab=signals">
              <FlaskConical size={17} />
              Signal lab
            </a>
          </nav>
          <a className="op-btn" href="/radar/">
            <ArrowUpRight size={16} />
            Tender radar
          </a>
        </div>
      </header>
      <main className="wrap">
        <section className="hero op-hero">
          <Wave />
          <div className="op-eyebrow">
            <Sparkles size={15} />
            OPERATOR LAB &nbsp; / &nbsp; DEC 20, 2026
          </div>
          <h1>Three ways to earn directly</h1>
          <p>
            Ranked by repeatability, cost of failure and evidence of a payout. These tests run without clients
            or model APIs. Revenue so far is $0.
          </p>
        </section>
        <div className="op-cards">
          {cases.map(([title, kind, verdict], i) => (
            <button
              key={title}
              className={'op-card op-' + i}
              aria-pressed={tab === i}
              onClick={() => pick(i)}
            >
              <div className="op-row">
                <div>
                  <div className="op-kind">
                    <span>0{i + 1}</span>
                    {kind}
                  </div>
                  <h2>{title}</h2>
                </div>
                <Figure rank={i} />
              </div>
              <div className="op-row op-verdict">
                {verdict}
                <ArrowRight size={17} />
              </div>
            </button>
          ))}
        </div>
        {data ? (
          <section className="op-detail">
            <div hidden={tab !== 1}>
              <Replay rows={data[0].offers} />
            </div>
            <div hidden={tab !== 0}>
              <Factory initial={data[1]} market={data[3]} />
            </div>
            <div hidden={tab !== 2}>
              <PrizeTest p={data[2]} />
            </div>
          </section>
        ) : (
          <p role="status">
            {failure
              ? 'The experiment files could not be loaded. Reload the page to retry.'
              : 'Reading experiment results…'}
          </p>
        )}
        <div className="op-foot">
          Evidence snapshot · December 20, 2026{' '}
          <a href={base + 'findings.md'} download>
            Download the research notes <Download size={13} />
          </a>
        </div>
      </main>
    </div>
  )
}
