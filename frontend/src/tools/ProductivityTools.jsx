import { useEffect, useState } from 'react'
import { ArrowLeftRight, Calculator, Check, Copy, KeyRound, RefreshCw } from 'lucide-react'
import ToolPageHeader from '../components/ToolPageHeader'
import { api, postForJson } from '../services/api'
import { useToast } from '../context/ToastContext'

function CopyIconBtn({ text }) {
  const [ok, setOk] = useState(false)
  return (
    <button
      type="button"
      onClick={async () => {
        await navigator.clipboard.writeText(text)
        setOk(true)
        setTimeout(() => setOk(false), 1800)
      }}
      className="rounded-lg p-2 text-slate-400 transition hover:bg-slate-200/70 hover:text-navy-800 dark:hover:bg-slate-700"
      title="Copy"
    >
      {ok ? <Check className="h-4 w-4 text-emerald-500" /> : <Copy className="h-4 w-4" />}
    </button>
  )
}

export function PasswordGeneratorTool({ tool }) {
  const toast = useToast()
  const [opts, setOpts] = useState({
    length: 18,
    uppercase: true,
    lowercase: true,
    numbers: true,
    symbols: true,
    exclude_ambiguous: false,
    quantity: 3,
  })
  const [res, setRes] = useState(null)

  const generate = async () => {
    try {
      const data = await postForJson('/productivity/password', opts)
      setRes(data)
    } catch (err) {
      toast.error(err.message)
    }
  }

  useEffect(() => {
    generate()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const strengthColor = {
    Weak: 'bg-rose-500 text-rose-700 dark:text-rose-300',
    Fair: 'bg-amber-500 text-amber-700 dark:text-amber-300',
    Strong: 'bg-indigo-500 text-indigo-700 dark:text-indigo-300',
    'Very Strong': 'bg-emerald-500 text-emerald-700 dark:text-emerald-300',
  }[res?.strength || 'Strong']

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <ToolPageHeader tool={tool} />
      <div className="card-surface space-y-5 p-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="label-text">Length: {opts.length} characters</label>
            <input
              type="range"
              min={6}
              max={64}
              value={opts.length}
              onChange={(e) => setOpts({ ...opts, length: Number(e.target.value) })}
              className="mt-2 w-full accent-brand-600"
            />
          </div>
          <div>
            <label className="label-text">How many passwords?</label>
            <input
              type="number"
              min={1}
              max={20}
              value={opts.quantity}
              onChange={(e) => setOpts({ ...opts, quantity: Number(e.target.value) || 1 })}
              className="input-field"
            />
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-3 lg:grid-cols-5">
          {[
            { k: 'uppercase', l: 'Uppercase (A-Z)' },
            { k: 'lowercase', l: 'Lowercase (a-z)' },
            { k: 'numbers', l: 'Numbers (0-9)' },
            { k: 'symbols', l: 'Symbols (!@#$)' },
            { k: 'exclude_ambiguous', l: 'No ambiguous (l,1,O,0)' },
          ].map((item) => (
            <label key={item.k} className="flex cursor-pointer items-center gap-2 rounded-xl border border-slate-200 px-3 py-2.5 dark:border-slate-700">
              <input type="checkbox" checked={opts[item.k]} onChange={(e) => setOpts({ ...opts, [item.k]: e.target.checked })} className="h-4 w-4 rounded text-brand-600" />
              <span>{item.l}</span>
            </label>
          ))}
        </div>

        <div className="flex items-center justify-between gap-3">
          {res && (
            <div className="flex items-center gap-3 text-xs font-semibold">
              <span className={`h-2.5 w-2.5 rounded-full ${strengthColor.split(' ')[0]}`} />
              <span>{res.strength}</span>
              <span className="text-slate-400">({res.entropy_bits} bits entropy)</span>
            </div>
          )}
          <button type="button" onClick={generate} className="btn-primary ml-auto">
            <KeyRound className="h-4 w-4" /> Generate Passwords
          </button>
        </div>

        {res && (
          <ul className="space-y-2">
            {res.passwords.map((pw, i) => (
              <li key={i} className="flex items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 dark:border-slate-700 dark:bg-navy-950">
                <code className="break-all font-mono text-sm font-semibold text-navy-900 dark:text-brand-200">{pw}</code>
                <CopyIconBtn text={pw} />
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}

export function AgeCalculatorTool({ tool }) {
  const toast = useToast()
  const today = new Date().toISOString().split('T')[0]
  const [birthDate, setBirthDate] = useState('2000-01-01')
  const [refDate, setRefDate] = useState(today)
  const [res, setRes] = useState(null)

  const handleCalc = async () => {
    try {
      const data = await postForJson('/productivity/age', {
        birth_date: birthDate,
        reference_date: refDate,
      })
      setRes(data)
    } catch (err) {
      toast.error(err.message)
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <ToolPageHeader tool={tool} />
      <div className="card-surface space-y-5 p-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="label-text">Date of Birth</label>
            <input type="date" value={birthDate} onChange={(e) => setBirthDate(e.target.value)} className="input-field" />
          </div>
          <div>
            <label className="label-text">Age as of Date</label>
            <input type="date" value={refDate} onChange={(e) => setRefDate(e.target.value)} className="input-field" />
          </div>
        </div>
        <div className="flex justify-end">
          <button type="button" onClick={handleCalc} className="btn-primary">
            <Calculator className="h-4 w-4" /> Calculate Age
          </button>
        </div>
      </div>

      {res && (
        <div className="card-surface space-y-5 p-6">
          <div className="rounded-2xl bg-gradient-to-br from-navy-900 to-brand-700 p-6 text-center text-white">
            <div className="text-xs font-semibold uppercase tracking-widest text-brand-200">Exact Age</div>
            <div className="mt-2 text-3xl font-extrabold sm:text-4xl">
              {res.years} years, {res.months} months, {res.days} days
            </div>
            <div className="mt-2 text-xs text-indigo-100">
              Born on a <strong>{res.born_weekday}</strong> · Zodiac: <strong>{res.zodiac}</strong>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              { label: 'Total Months', value: res.total_months.toLocaleString() },
              { label: 'Total Weeks', value: res.total_weeks.toLocaleString() },
              { label: 'Total Days', value: res.total_days.toLocaleString() },
              { label: 'Next Birthday In', value: `${res.days_until_next_birthday} days` },
            ].map((item) => (
              <div key={item.label} className="rounded-xl border border-slate-200/80 p-3.5 text-center dark:border-slate-800">
                <div className="text-lg font-extrabold text-slate-900 dark:text-white">{item.value}</div>
                <div className="text-[11px] text-slate-400">{item.label}</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

export function DateCalculatorTool({ tool }) {
  const toast = useToast()
  const today = new Date().toISOString().split('T')[0]
  const [tab, setTab] = useState('diff')
  const [startDate, setStartDate] = useState(today)
  const [endDate, setEndDate] = useState(today)
  const [includeEnd, setIncludeEnd] = useState(false)
  const [diffRes, setDiffRes] = useState(null)

  const [op, setOp] = useState('add')
  const [dur, setDur] = useState({ years: 0, months: 0, weeks: 0, days: 30 })
  const [addRes, setAddRes] = useState(null)

  const runDiff = async () => {
    try {
      const data = await postForJson('/productivity/date-diff', {
        start_date: startDate,
        end_date: endDate,
        include_end_day: includeEnd,
      })
      setDiffRes(data)
    } catch (err) {
      toast.error(err.message)
    }
  }

  const runAdd = async () => {
    try {
      const data = await postForJson('/productivity/date-add', {
        start_date: startDate,
        operation: op,
        ...dur,
      })
      setAddRes(data)
    } catch (err) {
      toast.error(err.message)
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <ToolPageHeader tool={tool} />
      <div className="card-surface space-y-5 p-6">
        <div className="flex gap-2">
          {[
            { id: 'diff', l: 'Difference Between Dates' },
            { id: 'add', l: 'Add / Subtract Duration' },
          ].map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`rounded-xl px-4 py-2 text-xs font-semibold transition ${
                tab === t.id ? 'bg-navy-800 text-white dark:bg-brand-600' : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
              }`}
            >
              {t.l}
            </button>
          ))}
        </div>

        {tab === 'diff' ? (
          <>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="label-text">Start Date</label>
                <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} className="input-field" />
              </div>
              <div>
                <label className="label-text">End Date</label>
                <input type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} className="input-field" />
              </div>
            </div>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
                <input type="checkbox" checked={includeEnd} onChange={(e) => setIncludeEnd(e.target.checked)} className="h-4 w-4 rounded text-brand-600" />
                Include end date (+1 day)
              </label>
              <button type="button" onClick={runDiff} className="btn-primary">Calculate Difference</button>
            </div>
            {diffRes && (
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {[
                  { label: 'Duration', value: `${diffRes.years}y ${diffRes.months}m ${diffRes.days}d` },
                  { label: 'Total Days', value: diffRes.total_days.toLocaleString() },
                  { label: 'Business Days', value: diffRes.weekdays.toLocaleString() },
                  { label: 'Weekend Days', value: diffRes.weekends.toLocaleString() },
                ].map((c) => (
                  <div key={c.label} className="rounded-xl bg-slate-50 p-4 text-center dark:bg-navy-950">
                    <div className="text-lg font-extrabold text-brand-700 dark:text-brand-300">{c.value}</div>
                    <div className="text-[11px] text-slate-400">{c.label}</div>
                  </div>
                ))}
              </div>
            )}
          </>
        ) : (
          <>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="label-text">Starting Date</label>
                <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} className="input-field" />
              </div>
              <div>
                <label className="label-text">Operation</label>
                <select value={op} onChange={(e) => setOp(e.target.value)} className="input-field">
                  <option value="add">Add (+)</option>
                  <option value="subtract">Subtract (−)</option>
                </select>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {['years', 'months', 'weeks', 'days'].map((k) => (
                <div key={k}>
                  <label className="label-text">{k}</label>
                  <input type="number" min={0} value={dur[k]} onChange={(e) => setDur({ ...dur, [k]: Number(e.target.value) || 0 })} className="input-field" />
                </div>
              ))}
            </div>
            <div className="flex justify-end">
              <button type="button" onClick={runAdd} className="btn-primary">Calculate Date</button>
            </div>
            {addRes && (
              <div className="rounded-2xl bg-gradient-to-br from-navy-900 to-brand-700 p-5 text-center text-white">
                <div className="text-xs uppercase tracking-widest text-brand-200">{addRes.weekday}</div>
                <div className="mt-1 text-2xl font-extrabold">{addRes.formatted}</div>
                <div className="mt-1 text-xs text-indigo-100">Week #{addRes.week_number} · Day {addRes.day_of_year} of year</div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}

export function PercentageCalculatorTool({ tool }) {
  const toast = useToast()
  const [mode, setMode] = useState('of')
  const [a, setA] = useState(15)
  const [b, setB] = useState(200)
  const [res, setRes] = useState(null)

  const calc = async () => {
    try {
      const data = await postForJson('/productivity/percentage', {
        mode,
        value_a: Number(a),
        value_b: Number(b),
      })
      setRes(data)
    } catch (err) {
      toast.error(err.message)
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <ToolPageHeader tool={tool} />
      <div className="card-surface space-y-5 p-6">
        <div>
          <label className="label-text">Calculation Type</label>
          <select value={mode} onChange={(e) => setMode(e.target.value)} className="input-field">
            <option value="of">What is X% of Y?</option>
            <option value="what_percent">X is what % of Y?</option>
            <option value="change">Percentage change from X to Y</option>
            <option value="increase">Increase Y by X%</option>
            <option value="decrease">Decrease Y by X%</option>
          </select>
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="label-text">Value X</label>
            <input type="number" step="any" value={a} onChange={(e) => setA(e.target.value)} className="input-field" />
          </div>
          <div>
            <label className="label-text">Value Y</label>
            <input type="number" step="any" value={b} onChange={(e) => setB(e.target.value)} className="input-field" />
          </div>
        </div>
        <div className="flex justify-end">
          <button type="button" onClick={calc} className="btn-primary">Calculate</button>
        </div>

        {res && (
          <div className="rounded-2xl border border-brand-200 bg-brand-50/70 p-6 text-center dark:border-brand-500/30 dark:bg-brand-500/10">
            <div className="text-xs font-semibold uppercase tracking-wide text-brand-700 dark:text-brand-300">
              {res.label}
            </div>
            <div className="mt-2 text-4xl font-extrabold text-navy-900 dark:text-white">
              {res.result}{mode === 'what_percent' || mode === 'change' ? '%' : ''}
            </div>
            <div className="mt-2 font-mono text-xs text-slate-500">{res.formula}</div>
          </div>
        )}
      </div>
    </div>
  )
}

export function GstCalculatorTool({ tool }) {
  const toast = useToast()
  const [amount, setAmount] = useState(1000)
  const [rate, setRate] = useState(18)
  const [mode, setMode] = useState('exclusive')
  const [res, setRes] = useState(null)

  const calc = async () => {
    try {
      const data = await postForJson('/productivity/gst', {
        amount: Number(amount),
        rate: Number(rate),
        mode,
      })
      setRes(data)
    } catch (err) {
      toast.error(err.message)
    }
  }

  useEffect(() => {
    calc()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [amount, rate, mode])

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <ToolPageHeader tool={tool} />
      <div className="card-surface space-y-5 p-6">
        <div className="flex gap-2">
          {['exclusive', 'inclusive'].map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => setMode(m)}
              className={`rounded-xl px-4 py-2 text-xs font-semibold transition ${
                mode === m ? 'bg-navy-800 text-white dark:bg-brand-600' : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
              }`}
            >
              {m === 'exclusive' ? 'Add GST (Exclusive)' : 'Remove GST (Inclusive)'}
            </button>
          ))}
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="label-text">Amount (₹)</label>
            <input type="number" min={0} step="any" value={amount} onChange={(e) => setAmount(e.target.value)} className="input-field" />
          </div>
          <div>
            <label className="label-text">GST Rate (%)</label>
            <div className="flex flex-wrap gap-2">
              {[5, 12, 18, 28].map((r) => (
                <button
                  key={r}
                  type="button"
                  onClick={() => setRate(r)}
                  className={`rounded-xl px-3.5 py-2 text-xs font-bold transition ${
                    Number(rate) === r ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
                  }`}
                >
                  {r}%
                </button>
              ))}
              <input type="number" min={0} max={100} step="0.1" value={rate} onChange={(e) => setRate(e.target.value)} className="input-field w-24 py-1.5" />
            </div>
          </div>
        </div>

        {res && (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              { label: 'Base Amount', value: `₹ ${res.base_amount.toLocaleString('en-IN', { minimumFractionDigits: 2 })}` },
              { label: `Total GST (${res.rate}%)`, value: `₹ ${res.gst_amount.toLocaleString('en-IN', { minimumFractionDigits: 2 })}` },
              { label: `CGST / SGST (${res.rate / 2}% each)`, value: `₹ ${res.cgst.toLocaleString('en-IN', { minimumFractionDigits: 2 })}` },
              { label: 'Total Amount', value: `₹ ${res.total_amount.toLocaleString('en-IN', { minimumFractionDigits: 2 })}`, hi: true },
            ].map((item) => (
              <div
                key={item.label}
                className={`rounded-xl p-4 ${
                  item.hi
                    ? 'bg-gradient-to-br from-navy-900 to-brand-700 text-white'
                    : 'border border-slate-200/80 bg-slate-50/70 dark:border-slate-800 dark:bg-navy-950/60'
                }`}
              >
                <div className={`text-[11px] font-medium ${item.hi ? 'text-brand-200' : 'text-slate-400'}`}>
                  {item.label}
                </div>
                <div className="mt-1 text-lg font-extrabold">{item.value}</div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

export function UnitConverterTool({ tool }) {
  const toast = useToast()
  const [categories, setCategories] = useState({})
  const [category, setCategory] = useState('length')
  const [value, setValue] = useState(1)
  const [fromUnit, setFromUnit] = useState('km')
  const [toUnit, setToUnit] = useState('mi')
  const [res, setRes] = useState(null)

  useEffect(() => {
    api.get('/productivity/units').then(({ data }) => {
      setCategories(data)
    }).catch(() => {})
  }, [])

  const currentUnits = categories[category]?.units || []

  useEffect(() => {
    if (!currentUnits.length) return
    if (!currentUnits.some((u) => u.key === fromUnit)) {
      setFromUnit(currentUnits[0].key)
    }
    if (!currentUnits.some((u) => u.key === toUnit)) {
      setToUnit(currentUnits[1]?.key || currentUnits[0].key)
    }
  }, [category, currentUnits, fromUnit, toUnit])

  const convert = async () => {
    try {
      const data = await postForJson('/productivity/unit-convert', {
        category,
        value: Number(value),
        from_unit: fromUnit,
        to_unit: toUnit,
      })
      setRes(data)
    } catch (err) {
      toast.error(err.message)
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <ToolPageHeader tool={tool} />
      <div className="card-surface space-y-5 p-6">
        <div className="flex flex-wrap gap-2">
          {Object.entries(categories).map(([key, info]) => (
            <button
              key={key}
              type="button"
              onClick={() => {
                setCategory(key)
                setRes(null)
              }}
              className={`rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
                category === key ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
              }`}
            >
              {info.label}
            </button>
          ))}
        </div>

        <div className="grid grid-cols-1 items-end gap-3 sm:grid-cols-[1fr_1fr_auto_1fr]">
          <div>
            <label className="label-text">Value</label>
            <input type="number" step="any" value={value} onChange={(e) => setValue(e.target.value)} className="input-field" />
          </div>
          <div>
            <label className="label-text">From</label>
            <select value={fromUnit} onChange={(e) => setFromUnit(e.target.value)} className="input-field">
              {currentUnits.map((u) => (
                <option key={u.key} value={u.key}>{u.label}</option>
              ))}
            </select>
          </div>
          <button
            type="button"
            onClick={() => {
              setFromUnit(toUnit)
              setToUnit(fromUnit)
            }}
            className="btn-secondary h-10 px-3"
            title="Swap units"
          >
            <ArrowLeftRight className="h-4 w-4" />
          </button>
          <div>
            <label className="label-text">To</label>
            <select value={toUnit} onChange={(e) => setToUnit(e.target.value)} className="input-field">
              {currentUnits.map((u) => (
                <option key={u.key} value={u.key}>{u.label}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex justify-end">
          <button type="button" onClick={convert} className="btn-primary">
            <RefreshCw className="h-4 w-4" /> Convert
          </button>
        </div>

        {res && (
          <div className="rounded-2xl bg-gradient-to-br from-navy-900 to-brand-700 p-6 text-center text-white">
            <div className="text-xs text-brand-200">{res.value} {res.from_label} =</div>
            <div className="mt-1 text-3xl font-extrabold sm:text-4xl">{res.result}</div>
            <div className="mt-1 text-sm font-medium text-indigo-100">{res.to_label}</div>
          </div>
        )}
      </div>
    </div>
  )
}
