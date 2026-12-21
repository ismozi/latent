import { useEffect, useRef, useState, type ReactNode, type FormEvent } from 'react'
import {
  ArrowRight,
  BookOpen,
  Bookmark,
  ChevronLeft,
  ChevronRight,
  Download,
  ExternalLink,
  FileUp,
  Info,
  LoaderCircle,
  Pencil,
  Play,
  Plus,
  RotateCw,
  Search,
  Settings2,
  X,
} from 'lucide-react'
import {
  type Run,
  type Panel,
  type Market,
  pct,
  date,
  idText,
  gain,
  pending,
  request,
  dollars,
  marketsFor,
} from './api'
import { MarketIcon, MarketRow, Modality, Status, useLab } from './shared'
import { Tile } from './Art'

export function Overlay({ panel }: { panel: Panel }) {
  const { close, lab } = useLab()
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const el = ref.current!
    el.showModal()
    document.body.style.overflow = 'hidden'
    return () => {
      el.close()
      document.body.style.overflow = ''
    }
  }, [])
  let heading = '',
    content: ReactNode
  switch (panel.type) {
    case 'create':
      heading = 'New experiment'
      content = <Create code={panel.code} run={panel.run} />
      break
    case 'settings':
      heading = 'Engine settings'
      content = <Settings />
      break
    case 'guide':
      heading = 'Lab guide'
      content = <Guide />
      break
    case 'activity':
      heading = 'Activity'
      content = <Activity />
      break
    case 'experiment':
      heading = 'Experiment ' + idText(panel.id)
      content = <Details id={panel.id} />
      break
    case 'template':
      heading = 'Problem overview'
      content = <Template code={panel.code} />
      break
    case 'market':
      heading = 'Market opportunity'
      content = <MarketDetail m={marketsFor(lab).find((m) => m.id === panel.id)!} />
      break
    case 'editMarket':
      heading = panel.market ? 'Edit market' : 'Add market'
      content = <EditMarket market={panel.market} />
      break
  }
  return (
    <dialog
      aria-label={heading}
      ref={ref}
      className={panel.type === 'experiment' ? 'wide' : ''}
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
        <div className="panel-body">{content}</div>
      </div>
    </dialog>
  )
}
const ErrorBox = ({ msg }: { msg: string }) =>
  msg ? (
    <div className="warn" role="alert">
      {msg}
    </div>
  ) : null
function Template({ code }: { code: string }) {
  const { lab, open } = useLab()
  const task = lab.problems[code]
  return (
    <>
      <div className="detail-title">
        <Tile code={code} />
        <div>
          <Modality kind={task.kind} />
          <h2>{task.title}</h2>
        </div>
      </div>
      <h3>Blind question</h3>
      <p>{task.question}</p>
      <div className="tags">
        {task.labels.map((l) => (
          <span key={l}>{l}</span>
        ))}
      </div>
      <h3>Evidence generator</h3>
      <p>{task.description}</p>
      <h3>Scoring</h3>
      <p>
        The engine compares methods on 80 practice examples, then tests a frozen model on fresh evidence. Each
        exact match counts as one correct answer.
      </p>
      <div className="end">
        <button className="btn primary" onClick={() => open({ type: 'create', code })}>
          <Plus size={17} />
          New experiment
        </button>
      </div>
    </>
  )
}
function Create({ code, run }: { code?: string; run?: Run }) {
  const { lab, open, refresh, close } = useLab()
  const [key, change] = useState(code || 'synth'),
    [n, setN] = useState(run?.n || 64)
  const [level, noise] = useState(run?.level || 'Mixed'),
    [busy, setBusy] = useState(false),
    [error, fail] = useState('')
  const [file, csv] = useState<File>()
  const task = lab.problems[key],
    custom = key === 'custom'
  const [name, setName] = useState(run?.task.title ?? task?.title ?? '')
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    setBusy(true)
    fail('')
    try {
      if (custom && (!file || file.size > 2_000_000)) throw Error('Choose a CSV file up to 2 MB.')
      const data = custom
        ? { contents: await file!.text(), question: form.get('question'), tags: form.get('tags') }
        : { level, n }
      const { id } = await request<{ id: number }>('runs', { title: name, code: key, ...data })
      await refresh()
      open({ type: 'experiment', id })
    } catch (e) {
      fail((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <form onSubmit={submit}>
      <div className="switch stretch">
        <button
          type="button"
          className={!custom ? 'selected' : ''}
          onClick={() => {
            change('synth')
            setName(lab.problems.synth.title)
            fail('')
          }}
        >
          Simulated evidence
        </button>
        <button
          type="button"
          className={custom ? 'selected' : ''}
          onClick={() => {
            change('custom')
            setName('')
            fail('')
          }}
        >
          Import CSV
        </button>
      </div>
      {!custom && (
        <>
          <label>
            Problem
            <select
              value={key}
              onChange={(e) => {
                const c = e.target.value
                change(c)
                setName(lab.problems[c].title)
              }}
            >
              {Object.entries(lab.problems).map(([c, t]) => (
                <option key={c} value={c}>
                  {t.title}
                </option>
              ))}
            </select>
          </label>
          <div className="notice">
            <Tile code={key} />
            <span>{task.question}</span>
          </div>
        </>
      )}
      <label>
        Experiment name
        <input
          required
          maxLength={64}
          value={name}
          placeholder="e.g. Bearing wear from vibration"
          onChange={(e) => setName(e.target.value)}
        />
      </label>
      {custom ? (
        <>
          <label>
            Blind question
            <input name="question" required maxLength={200} placeholder="Which bearing needs replacing?" />
          </label>
          <label>
            Market keywords
            <input name="tags" maxLength={180} placeholder="Industrial, motor, vibration, maintenance" />
          </label>
          <label>
            Labeled measurements
            <input type="file" accept=".csv,text/csv" required onChange={(e) => csv(e.target.files?.[0])} />
          </label>
          <p className="hint">
            Use 48–3,000 unique rows, up to 256 numeric columns and an <b>answer</b> column at the end.
            Include at least 6 rows per class. Omit IDs and clues that reveal the label. The engine reserves
            40% for testing. Data stays in this workspace.
          </p>
          <a className="link" href="/example.csv" download>
            <Download size={15} />
            Example CSV
          </a>
        </>
      ) : (
        <>
          <label>
            Blind trials
            <input
              type="number"
              min={20}
              max={500}
              required
              value={n || ''}
              onChange={(e) => setN(Number(e.target.value))}
            />
          </label>
          <span className="hint">20 to 500 trials, plus 80 separate practice cases.</span>
          <fieldset>
            <legend>Conditions</legend>
            <div className="switch stretch">
              {['Clean', 'Mixed', 'Stress'].map((l) => (
                <button
                  type="button"
                  key={l}
                  onClick={() => noise(l)}
                  className={level === l ? 'selected' : ''}
                >
                  {l}
                </button>
              ))}
            </div>
            <p className="hint">
              {level === 'Clean'
                ? 'Minimal noise for a controlled test.'
                : level === 'Mixed'
                  ? 'Moderate noise and variation across the evidence.'
                  : 'Heavy noise, interference or measurement errors.'}
            </p>
          </fieldset>
        </>
      )}
      <ErrorBox msg={error} />
      <div className="end">
        <button type="button" className="btn" onClick={close}>
          Cancel
        </button>
        <button className="btn primary" disabled={busy}>
          {busy ? <LoaderCircle className="spin" size={16} /> : <Play size={16} />}Run experiment
        </button>
      </div>
    </form>
  )
}

function Details({ id }: { id: number }) {
  const { lab, open, refresh } = useLab()
  const run = lab.runs.find((r) => r.id === id)
  const [data, show] = useState<Run>()
  const [tab, change] = useState('Results'),
    [error, fail] = useState('')
  useEffect(() => {
    if (run?.status === 'Complete')
      request<Run>('runs/' + id)
        .then(show)
        .catch((e) => fail(e.message))
  }, [id, run?.status])
  const r = data || run
  if (!r) return <p>Loading…</p>
  const m = lab.matches.filter((v) => v.run === r.id)
  const tabs = ['Results', 'Blind trials', 'Methods']
  if (['synth', 'motor', 'custom'].includes(r.code)) tabs.push(r.code === 'custom' ? 'Try data' : 'Try WAV')
  const cancel = async () => {
    try {
      await request('runs/' + id + '/cancel', {})
      await refresh()
    } catch (e) {
      fail((e as Error).message)
    }
  }
  return (
    <>
      <div className="detail-title">
        <Tile code={r.code} />
        <div>
          <h2>{r.task.title}</h2>
          <small>
            {r.task.kind} · {r.level} · {r.origin} · {date(r.created)}
          </small>
        </div>
        <Status r={r} />
      </div>
      <p>{r.task.question}</p>
      <ErrorBox msg={error || r.error || ''} />
      {pending(r) && (
        <div className="progress">
          <div className="spread">
            <strong>{r.phase}</strong>
            <span>
              {r.done} / {r.n} trials
            </span>
          </div>
          <progress max={r.n} value={r.done || undefined} />
          <button className="btn" onClick={cancel}>
            Cancel run
          </button>
        </div>
      )}
      {r.status === 'Complete' && !data && !error && <LoaderCircle className="spin" />}
      {data && (
        <>
          <div className="totals">
            <div>
              <small>Accuracy</small>
              <b>{pct(data.accuracy)}</b>
            </div>
            <div>
              <small>Correct</small>
              <b>
                {data.correct} / {data.n}
              </b>
            </div>
            <div>
              <small>Baseline</small>
              <b>{pct(data.baseline)}</b>
            </div>
            <div>
              <small>Lift</small>
              <b>{gain(data)}</b>
            </div>
          </div>
          <div className="switch stretch tabs">
            {tabs.map((t) => (
              <button className={tab === t ? 'selected' : ''} onClick={() => change(t)} key={t}>
                {t}
              </button>
            ))}
          </div>
          {tab === 'Results' ? (
            <>
              <div className="callout">
                <Info size={17} />
                <div>
                  <b>{r.code === 'custom' ? 'Imported measurements' : 'Synthetic evidence'}</b>
                  <p>{r.task.description}</p>
                </div>
              </div>
              <h3>{data.qualified ? 'Cleared the discovery threshold' : 'Below the discovery threshold'}</h3>
              <p>
                The selected method used <b>{data.methods[0].signal.toLowerCase()}</b> with a{' '}
                {data.methods[0].model.toLowerCase()} classifier. The 95% Wilson interval is {pct(data.lower)}
                –{pct(data.upper)}. Always predicting “{data.task.labels[data.majority]}” scored{' '}
                {pct(data.baseline)}.
              </p>
              <button className="link" onClick={() => change('Blind trials')}>
                Inspect trial evidence
                <ArrowRight size={15} />
              </button>
              <h3>Market matches</h3>
              {m.length ? (
                m.map((m) => <MarketRow key={m.id} m={m} />)
              ) : (
                <p>
                  {data.qualified
                    ? 'No market ranks this run first. Matches favor strong evidence and shared keywords.'
                    : 'This run did not meet the minimum accuracy and lift criteria.'}
                </p>
              )}
            </>
          ) : tab === 'Blind trials' ? (
            <Trials r={data} />
          ) : tab.startsWith('Try') ? (
            <Transfer r={data} />
          ) : (
            <>
              <p>
                Three-fold cross-validation on {data.practice} practice cases selected the highest-scoring
                method. It was refit on all practice data and frozen before the {data.n} blind trials. Seed{' '}
                {data.seed}.
              </p>
              <div className="methods">
                <div>
                  <b>Signal</b>
                  <b>Classifier</b>
                  <b>Practice</b>
                </div>
                {data.methods.map((item, i) => (
                  <div key={i}>
                    <span>{item.signal}</span>
                    <span>{item.model}</span>
                    <b>{pct(item.score)}</b>
                  </div>
                ))}
              </div>
            </>
          )}
        </>
      )}
      {!pending(r) && (
        <div className="end">
          {data && (
            <a className="btn" href={'/api/runs/' + id + '/export'} download>
              <Download size={16} />
              Export CSV
            </a>
          )}
          <button
            className="btn primary"
            onClick={() => open({ type: 'create', code: r.code, run: r.code === 'custom' ? undefined : r })}
          >
            {r.code === 'custom' ? <FileUp size={16} /> : <RotateCw size={16} />}
            {r.code === 'custom' ? 'Import dataset' : 'Run again'}
          </button>
        </div>
      )}
    </>
  )
}

function Evidence({ r, i }: { r: Run; i: number }) {
  const path = 'runs/' + r.id + '/evidence/' + i
  const audio = r.task.kind === 'Audio' || r.code === 'echo'
  const [table, set] = useState<{ columns: string[]; measurements: number[] }>()
  const [error, fail] = useState('')
  useEffect(() => {
    if (r.code === 'custom')
      request<NonNullable<typeof table>>(path)
        .then(set)
        .catch((e) => fail(e.message))
  }, [path])
  if (error) return <ErrorBox msg={error} />
  if (r.code === 'custom')
    return (
      <div className="data-list">
        {table?.columns.map((v, j) => (
          <div className="spread" key={j}>
            <span>{v}</span>
            <b>{table.measurements[j]}</b>
          </div>
        ))}
      </div>
    )
  return (
    <div className="evidence">
      {audio ? (
        <audio controls src={'/api/' + path} />
      ) : (
        <img
          src={'/api/' + path}
          alt="Observed trial evidence"
          onError={() => fail('Unable to display this trial.')}
        />
      )}
      {r.code === 'touch' && <small>The green indicator marks a logged touch.</small>}
      {r.code === 'light' && <small>Playback is approximate. Original capture rate is 24 fps.</small>}
    </div>
  )
}
function Trials({ r }: { r: Run }) {
  const [index, setIndex] = useState(0),
    [misses, toggle] = useState(false),
    [reveal, answer] = useState(false)
  const list = r.answers.map((_, i) => i).filter((i) => !misses || r.answers[i] !== r.guesses[i])
  const i = list[index],
    correct = r.guesses[i] === r.answers[i]
  function jump(v: number) {
    setIndex(v)
    answer(false)
  }
  return (
    <>
      <div className="spread trial-bar">
        <div className="actions">
          <button
            className="icon"
            aria-label="Previous trial"
            disabled={index === 0}
            onClick={() => jump(index - 1)}
          >
            <ChevronLeft />
          </button>
          <select aria-label="Trial" value={index} onChange={(e) => jump(Number(e.target.value))}>
            {list.map((i, j) => (
              <option key={i} value={j}>
                Trial {i + 1} of {r.n}
              </option>
            ))}
          </select>
          <button
            className="icon"
            aria-label="Next trial"
            disabled={index === list.length - 1}
            onClick={() => jump(index + 1)}
          >
            <ChevronRight />
          </button>
        </div>
        <label className="check">
          <input
            type="checkbox"
            checked={misses}
            disabled={r.correct === r.n}
            onChange={(e) => {
              toggle(e.target.checked)
              jump(0)
            }}
          />
          Misses ({r.n - r.correct})
        </label>
      </div>
      <Evidence key={i} r={r} i={i} />
      <div className="answer-row">
        <div>
          <small>Prediction</small>
          <b>{r.task.labels[r.guesses[i]]}</b>
        </div>
        {reveal ? (
          <div>
            <small>Answer · {correct ? 'Correct' : 'Missed'}</small>
            <b>{r.task.labels[r.answers[i]]}</b>
          </div>
        ) : (
          <button className="btn" onClick={() => answer(true)}>
            Reveal answer
          </button>
        )}
      </div>
    </>
  )
}

function MarketDetail({ m }: { m: Market }) {
  const { lab, open, notify, refresh } = useLab()
  const [research, change] = useState(false)
  const run = lab.runs.find((r) => r.id === m.run)
  async function save() {
    try {
      await request('markets/' + m.id, { ...m, saved: !m.saved }, 'PUT')
      await refresh()
      notify(m.saved ? 'Removed from saved opportunities.' : 'Opportunity saved.')
    } catch (e) {
      notify((e as Error).message)
    }
  }
  const search =
    'https://www.google.com/search?q=' + encodeURIComponent(m.title + ' ' + m.buyer + ' services pricing')
  return (
    <>
      <div className="detail-title">
        <MarketIcon m={m} />
        <div>
          <h2>{m.title}</h2>
          <small>{m.buyer}</small>
        </div>
      </div>
      <div className="switch stretch tabs">
        <button onClick={() => change(false)} className={!research ? 'selected' : ''}>
          Overview
        </button>
        <button onClick={() => change(true)} className={research ? 'selected' : ''}>
          Buyer research
        </button>
      </div>
      {research ? (
        <References m={m} />
      ) : (
        <>
          <p>{m.use}</p>
          <div className="callout">
            <Info size={17} />
            <div>
              <b>{dollars(m.price)} USD estimated pilot value</b>
              <p>This is a pricing hypothesis. Verify buyer demand, costs and willingness to pay.</p>
            </div>
          </div>
          <h3>Best supporting evidence</h3>
          {run ? (
            <>
              <button className="support" onClick={() => open({ type: 'experiment', id: run.id })}>
                <Tile code={run.code} />
                <span className="row-text">
                  <strong>{run.task.title}</strong>
                  <small>
                    {pct(run.accuracy)} accuracy · {run.n} {run.code === 'custom' ? 'imported' : 'synthetic'}{' '}
                    trials
                  </small>
                </span>
                <ChevronRight size={17} />
              </button>
              <p className="hint">
                Shared terms include {m.terms?.join(', ')}. Evidence is ranked by keyword coverage and the
                lower confidence bound above baseline.
              </p>
            </>
          ) : (
            <p>No qualifying experiments matched these keywords.</p>
          )}
          <h3>Next field test</h3>
          <p>{m.validate}</p>
          <div className="actions">
            <a className="link" href={search} target="_blank" rel="noreferrer">
              <Search size={15} />
              Research prices
              <ExternalLink size={13} />
            </a>
            {m.source && (
              <a className="link" target="_blank" href={m.source} rel="noreferrer">
                Reference
                <ExternalLink size={13} />
              </a>
            )}
          </div>
        </>
      )}
      <div className="end">
        <button className="btn" onClick={() => open({ type: 'editMarket', market: m })}>
          <Pencil size={15} />
          Edit market
        </button>
        <button className="btn primary" onClick={save}>
          <Bookmark size={16} fill={m.saved ? 'currentColor' : 'none'} />
          {m.saved ? 'Saved' : 'Save opportunity'}
        </button>
      </div>
    </>
  )
}

function EditMarket({ market: m }: { market?: Market }) {
  const { open, refresh, notify, close } = useLab()
  const [error, fail] = useState(''),
    [busy, setBusy] = useState(false)
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setBusy(true)
    const fields = Object.fromEntries(new FormData(e.currentTarget))
    try {
      const { id } = await request<{ id: string }>(
        m ? 'markets/' + m.id : 'markets',
        { ...fields, saved: m?.saved },
        m ? 'PUT' : 'POST',
      )
      await refresh()
      open({ type: 'market', id })
      notify('Market saved and matching updated.')
    } catch (e) {
      fail((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <form onSubmit={submit} className="tight">
      <p>
        Match any qualifying run with a shared keyword. Use specific terms from the signal or buyer’s field.
      </p>
      <label>
        Opportunity
        <input
          name="title"
          required
          minLength={2}
          maxLength={72}
          defaultValue={m?.title}
          placeholder="e.g. Conveyor belt inspections"
        />
      </label>
      <label>
        Potential buyer
        <input name="buyer" required minLength={2} maxLength={100} defaultValue={m?.buyer} />
      </label>
      <label>
        Estimated pilot value (USD)
        <input name="price" type="number" required min={0} max={10000000} defaultValue={m?.price} />
      </label>
      <label>
        Matching keywords
        <input
          name="keywords"
          required
          minLength={3}
          maxLength={220}
          defaultValue={m?.keywords}
          placeholder="motor, maintenance, machinery"
        />
      </label>
      <label>
        What would the buyer pay to learn?
        <textarea name="use" required minLength={3} maxLength={600} defaultValue={m?.use} />
      </label>
      <label>
        Next field test
        <textarea name="validate" required minLength={3} maxLength={600} defaultValue={m?.validate} />
      </label>
      <label>
        Reference URL (optional)
        <input type="url" name="source" maxLength={500} defaultValue={m?.source} placeholder="https://" />
      </label>
      <ErrorBox msg={error} />
      <div className="end">
        <button
          type="button"
          className="btn"
          onClick={() => (m ? open({ type: 'market', id: m.id }) : close())}
        >
          Cancel
        </button>
        <button className="btn primary" disabled={busy}>
          Save market
        </button>
      </div>
    </form>
  )
}
function Settings() {
  const { lab, refresh, close, notify } = useLab()
  const [enabled, toggle] = useState(!!lab.settings.enabled),
    [minutes, set] = useState(lab.settings.minutes)
  const [error, fail] = useState(''),
    [busy, setBusy] = useState(false)
  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    try {
      await request('settings', { enabled, minutes }, 'PUT')
      await refresh()
      close()
      notify('Engine settings updated.')
    } catch (e) {
      fail((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <form onSubmit={submit}>
      <div className="spread">
        <h2>Autopilot</h2>
        <button
          type="button"
          role="switch"
          aria-label="Autopilot"
          aria-checked={enabled}
          className="toggle"
          onClick={() => toggle(!enabled)}
        >
          <i />
        </button>
      </div>
      <p>
        Automatically run 80 fresh blind trials at each interval while this server is awake. Pausing leaves
        manual and queued work intact.
      </p>
      <label>
        Run frequency
        <select disabled={!enabled} value={minutes} onChange={(e) => set(Number(e.target.value))}>
          {Object.entries({
            5: 'Every 5 minutes',
            15: 'Every 15 minutes',
            30: 'Every 30 minutes',
            60: 'Every hour',
            180: 'Every 3 hours',
            360: 'Every 6 hours',
            720: 'Every 12 hours',
            1440: 'Daily',
          }).map(([v, t]) => (
            <option key={v} value={v}>
              {t}
            </option>
          ))}
        </select>
      </label>
      {enabled && !!lab.settings.enabled && (
        <p className="hint">
          Currently scheduled for {date(lab.settings.next)}. Saving restarts the interval.
        </p>
      )}
      <div className="callout">
        <Settings2 size={18} />
        <div>
          <b>How problems are chosen</b>
          <p>
            The engine tests the least explored combinations of simulator and conditions first. When tied, it
            favors results closest to the 70% threshold. Imported data is excluded.
          </p>
        </div>
      </div>
      <ErrorBox msg={error} />
      <div className="end">
        <button className="btn" type="button" onClick={close}>
          Cancel
        </button>
        <button className="btn primary" disabled={busy}>
          Save settings
        </button>
      </div>
    </form>
  )
}
function Activity() {
  const { lab, open } = useLab()
  return (
    <>
      <p>
        {lab.settings.enabled ? 'Next automatic run · ' + date(lab.settings.next) : 'Automatic runs paused'}
      </p>
      {lab.runs.slice(0, 30).map((r) => (
        <button className="support" key={r.id} onClick={() => open({ type: 'experiment', id: r.id })}>
          <span className="row-text">
            <strong>{r.task.title}</strong>
            <small>
              {idText(r.id)} · {r.origin} · {date(r.finished ?? r.created)}
            </small>
          </span>
          <Status r={r} />
        </button>
      ))}
    </>
  )
}
function Guide() {
  const { go } = useLab()
  return (
    <>
      <div className="callout">
        <BookOpen size={17} />
        <div>
          <b>What can the evidence tell us?</b>
          <p>Latent tests whether a measurement can answer a question with a known ground truth.</p>
        </div>
      </div>
      <h3>1. Start a blind experiment</h3>
      <p>
        Choose a synthetic problem or import labeled numeric data. The starter suite runs all nine simulators
        twice, in mixed and stress conditions. These are controlled benchmarks. Real devices may behave
        differently.
      </p>
      <h3>2. Compare candidate methods</h3>
      <p>
        The local search tests signal features and classifiers using three-fold cross-validation. The best
        practice method is locked before the solver receives new measurements. Only the grader uses hidden
        answers.
      </p>
      <h3>3. Check the result</h3>
      <p>
        Accuracy counts exact answers. Lift is the percentage point difference from always predicting the most
        frequent practice label. A discovery requires 20+ blind trials, 70% accuracy and a lower 95% Wilson
        bound more than 10 points above baseline.
      </p>
      <h3>4. Find a buyer</h3>
      <p>
        Qualified runs are matched to the editable market catalog by shared terms. The overview ranks these
        opportunities by estimated pilot value. Use the proposed field test and price research to check each
        hypothesis. Repeat promising tests on independent data before making decisions.
      </p>
      <div className="end">
        <button className="btn primary" onClick={() => go('Library')}>
          Browse library <ArrowRight size={16} />
        </button>
      </div>
    </>
  )
}

type Output = { prediction: string; energy?: number[]; missing?: number[] }

function Transfer({ r }: { r: Run }) {
  const [output, result] = useState<Output>(),
    [busy, setBusy] = useState(false),
    [error, fail] = useState('')
  const csv = r.code === 'custom',
    synth = r.code === 'synth'
  async function send(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    fail('')
    result(undefined)
    setBusy(true)
    const body = new FormData(e.currentTarget).get('evidence')!
    try {
      if (body instanceof File && body.size > 12_000_000) throw Error('Choose a WAV up to 12 MB.')
      const res = await fetch('/api/runs/' + r.id + '/predict', {
        method: 'POST',
        headers: { 'X-Latent': '1' },
        body,
      })
      const data = await res.json()
      if (!res.ok) throw Error(data.detail || 'Could not analyze this observation.')
      result(data)
    } catch (e) {
      fail((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <form onSubmit={send}>
      <h3>Try a new {csv ? 'measurement' : 'recording'}</h3>
      <p>
        {csv
          ? 'Enter one comma-separated row in the original measurement order. Leave out the answer.'
          : synth
            ? 'Play seven consecutive keys six times at an even pace on a six-voice synth in rotating mode. Trim to exactly 42 beats, including any silent beats.'
            : 'Record a steady motor at a single speed. The model uses the first two seconds and only considers 1,800, 2,400, 3,000 or 3,600 rpm.'}
      </p>
      {csv ? (
        <label>
          {r.columns?.join(', ')}
          <input name="evidence" required maxLength={9999} onChange={() => result(undefined)} />
        </label>
      ) : (
        <>
          <label>
            16-bit PCM WAV · 2–30 seconds · up to 12 MB
            <input
              type="file"
              name="evidence"
              accept=".wav,audio/wav"
              required
              onChange={() => result(undefined)}
            />
          </label>
          <a className="link" href={'/api/runs/' + r.id + '/evidence/0'} download="trial-1.wav">
            <Download size={15} />
            Download an example
          </a>
        </>
      )}
      <p className="hint">
        Runs locally in this workspace. The input is discarded after prediction. This test does not affect the
        benchmark.
      </p>
      <button className="btn primary" disabled={busy}>
        {busy ? <LoaderCircle size={16} className="spin" /> : <Play size={16} />}Analyze{' '}
        {csv ? 'row' : 'recording'}
      </button>
      <ErrorBox msg={error} />
      {output && (
        <div className="callout">
          <Info size={17} />
          <div className="prediction">
            <b>Prediction · {output.prediction}</b>
            {output.energy && (
              <>
                <div className="energy">
                  {output.energy.map((v, i) => (
                    <span
                      key={i}
                      style={{
                        height: Math.max(4, 100 * v) + '%',
                        background: output.missing?.includes(i + 1) ? '#ea9130' : 'var(--violet)',
                      }}
                    />
                  ))}
                </div>
                <p>Low-energy beats · {output.missing?.join(', ') || 'None detected'}</p>
              </>
            )}
            <p>
              {csv
                ? 'Check the result against a known outcome.'
                : 'The model was trained on simulations. Confirm with an independent measurement before acting.'}
            </p>
          </div>
        </div>
      )}
    </form>
  )
}

type Research = {
  term: string
  asof: string
  awards: { title: string; buyer: string; date: string; amount: number; url: string }[]
}
// USAspending permits cross-origin queries. This keeps live search usable when
// the hosted server only has access to the bundled procurement records.
async function publicContracts(term: string): Promise<Research> {
  const endpoint = 'https://api.usaspending.gov/api/v2/search/spending_by_award/'
  const response = await fetch(endpoint, {
    method: 'POST',
    credentials: 'omit',
    referrerPolicy: 'no-referrer',
    headers: { 'Content-Type': 'application/json' },
    signal: AbortSignal.timeout(16000),
    body: JSON.stringify({
      filters: { keywords: [term], award_type_codes: ['A', 'B', 'C', 'D'] },
      fields: ['Award ID', 'Awarding Agency', 'Start Date', 'Description', 'Award Amount', 'Recipient Name'],
      limit: 20,
      page: 1,
      sort: 'Start Date',
      order: 'desc',
    }),
  })
  if (!response.ok) throw Error('USAspending search failed')
  const { results } = await response.json()
  const awards: Research['awards'] = []
  const seen = new Set<string>()
  for (const row of results) {
    const title = String(row.Description || '').trim()
    const key = title.slice(0, 90).toLowerCase()
    const id = row.generated_internal_id
    if (!id || !title || seen.has(key)) continue
    seen.add(key)
    awards.push({
      title: title.slice(0, 240),
      buyer: row['Awarding Agency'],
      date: row['Start Date'],
      amount: row['Award Amount'],
      url: 'https://www.usaspending.gov/award/' + encodeURIComponent(id) + '/',
    })
    if (awards.length >= 4) break
  }
  return { term, asof: new Date().toISOString().slice(0, 10), awards }
}

function References({ m }: { m: Market }) {
  const [data, set] = useState<Research>(),
    [term, change] = useState(m.title),
    [busy, searching] = useState(false),
    [error, fail] = useState('')
  useEffect(() => {
    request<Research | null>('references/' + m.id)
      .then((r) => {
        if (r) {
          set(r)
          change(r.term)
        }
      })
      .catch(() => fail('No snapshot available. Try a live search.'))
  }, [m.id])
  async function find(e: FormEvent) {
    e.preventDefault()
    searching(true)
    fail('')
    try {
      if (term.trim().length < 3) throw Error('Enter at least three characters.')
      const research = await publicContracts(term.trim()).catch(() => request<Research>('awards', { term }))
      set(research)
    } catch (e) {
      fail((e as Error).message)
    } finally {
      searching(false)
    }
  }
  return (
    <>
      <p>
        Find public contracts for adjacent products and services. Award totals cover the full contract and do
        not establish a price for this pilot.
      </p>
      <form className="actions reference-search" onSubmit={find}>
        <input
          aria-label="Contract keywords"
          required
          minLength={3}
          maxLength={100}
          value={term}
          onChange={(e) => change(e.target.value)}
        />
        <button className="btn" disabled={busy}>
          {busy ? <LoaderCircle className="spin" size={16} /> : <Search size={16} />}Search
        </button>
      </form>
      <p className="hint">Search sends these keywords to USAspending.gov.</p>
      <ErrorBox msg={error} />
      {data && (
        <>
          <h3>“{data.term}”</h3>
          <p className="hint">USAspending.gov · Retrieved {data.asof}</p>
          {data.awards.length ? (
            data.awards.map((item) => (
              <a className="award" key={item.url} href={item.url} target="_blank" rel="noreferrer">
                <span className="spread">
                  <strong>{item.buyer}</strong>
                  <ExternalLink size={15} />
                </span>
                <p>{item.title}</p>
                <small>
                  {item.date} ·{' '}
                  {item.amount != null ? dollars(item.amount) + ' awarded' : 'Amount unavailable'}
                </small>
              </a>
            ))
          ) : (
            <p>No contracts found. Try a broader phrase.</p>
          )}
        </>
      )}
    </>
  )
}
