import { useEffect, useState } from 'react'
import { Check, Copy, Eraser, GitCompareArrows, ListFilter, Sparkles } from 'lucide-react'
import ToolPageHeader from '../components/ToolPageHeader'
import { postForJson } from '../services/api'
import { useToast } from '../context/ToastContext'

function CopyBtn({ text }) {
  const [ok, setOk] = useState(false)
  return (
    <button
      type="button"
      onClick={async () => {
        await navigator.clipboard.writeText(text)
        setOk(true)
        setTimeout(() => setOk(false), 1800)
      }}
      className="btn-secondary py-1.5 text-xs"
    >
      {ok ? <Check className="h-3.5 w-3.5 text-emerald-500" /> : <Copy className="h-3.5 w-3.5" />}
      {ok ? 'Copied' : 'Copy'}
    </button>
  )
}

export function WordCounterTool({ tool }) {
  const [text, setText] = useState('')
  const [stats, setStats] = useState({
    words: 0,
    unique_words: 0,
    characters: 0,
    characters_no_spaces: 0,
    sentences: 0,
    paragraphs: 0,
    lines: 0,
    reading_time_minutes: 0,
    speaking_time_minutes: 0,
    avg_word_length: 0,
    top_keywords: [],
  })

  useEffect(() => {
    const t = setTimeout(async () => {
      try {
        const data = await postForJson('/text/word-count', { text })
        setStats(data)
      } catch {
        // silent for typing
      }
    }, 180)
    return () => clearTimeout(t)
  }, [text])

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <ToolPageHeader tool={tool} />

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {[
          { label: 'Words', value: stats.words },
          { label: 'Unique Words', value: stats.unique_words },
          { label: 'Characters', value: stats.characters },
          { label: 'Sentences', value: stats.sentences },
          { label: 'Paragraphs', value: stats.paragraphs },
          { label: 'Read Time', value: `${stats.reading_time_minutes} min` },
        ].map((c) => (
          <div key={c.label} className="card-surface p-4 text-center">
            <div className="text-2xl font-extrabold text-navy-800 dark:text-brand-300">{c.value}</div>
            <div className="mt-1 text-[11px] font-semibold uppercase tracking-wide text-slate-400">{c.label}</div>
          </div>
        ))}
      </div>

      <div className="card-surface space-y-4 p-6">
        <div className="flex items-center justify-between">
          <label className="label-text mb-0">Enter or Paste Text</label>
          <div className="flex gap-2">
            {text && <CopyBtn text={text} />}
            <button type="button" onClick={() => setText('')} className="btn-secondary py-1.5 text-xs">
              Clear
            </button>
          </div>
        </div>
        <textarea
          rows={10}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Start typing or paste an article, essay, or document..."
          className="input-field text-sm leading-relaxed"
        />

        <div className="flex flex-wrap gap-6 text-xs text-slate-500 dark:text-slate-400">
          <span>Without spaces: <strong className="text-slate-800 dark:text-white">{stats.characters_no_spaces}</strong></span>
          <span>Lines: <strong className="text-slate-800 dark:text-white">{stats.lines}</strong></span>
          <span>Speaking time: <strong className="text-slate-800 dark:text-white">{stats.speaking_time_minutes} min</strong></span>
          <span>Avg word length: <strong className="text-slate-800 dark:text-white">{stats.avg_word_length} chars</strong></span>
        </div>

        {stats.top_keywords.length > 0 && (
          <div className="border-t border-slate-100 pt-4 dark:border-slate-800">
            <div className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-400">Top Keywords</div>
            <div className="flex flex-wrap gap-2">
              {stats.top_keywords.map((kw) => (
                <span key={kw.word} className="rounded-full bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-700 dark:bg-brand-500/15 dark:text-brand-300">
                  {kw.word} <span className="opacity-60">×{kw.count}</span>
                </span>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

export function CharacterCounterTool({ tool }) {
  const [text, setText] = useState('')
  const [stats, setStats] = useState({
    characters: 0,
    characters_no_spaces: 0,
    letters: 0,
    digits: 0,
    spaces: 0,
    symbols: 0,
    words: 0,
    lines: 0,
    utf8_bytes: 0,
  })

  useEffect(() => {
    const t = setTimeout(async () => {
      try {
        const data = await postForJson('/text/char-count', { text })
        setStats(data)
      } catch {
        // silent
      }
    }, 150)
    return () => clearTimeout(t)
  }, [text])

  const limits = [
    { name: 'SMS Segment', max: 160 },
    { name: 'Meta Description', max: 160 },
    { name: 'X / Twitter Post', max: 280 },
    { name: 'LinkedIn Post', max: 3000 },
  ]

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <ToolPageHeader tool={tool} />
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
        {[
          { label: 'Characters', value: stats.characters },
          { label: 'No Spaces', value: stats.characters_no_spaces },
          { label: 'Letters', value: stats.letters },
          { label: 'Digits', value: stats.digits },
          { label: 'Spaces', value: stats.spaces },
          { label: 'Symbols', value: stats.symbols },
          { label: 'UTF-8 Bytes', value: stats.utf8_bytes },
        ].map((item) => (
          <div key={item.label} className="card-surface p-3.5 text-center">
            <div className="text-xl font-extrabold text-brand-700 dark:text-brand-300">{item.value}</div>
            <div className="mt-0.5 text-[10px] font-semibold uppercase text-slate-400">{item.label}</div>
          </div>
        ))}
      </div>

      <div className="card-surface space-y-5 p-6">
        <textarea
          rows={9}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Type or paste text to measure character counts..."
          className="input-field"
        />
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {limits.map((l) => {
            const pct = Math.min(100, (stats.characters / l.max) * 100)
            const over = stats.characters > l.max
            return (
              <div key={l.name} className="rounded-xl border border-slate-200/80 p-3 dark:border-slate-800">
                <div className="flex justify-between text-xs font-medium">
                  <span className="text-slate-600 dark:text-slate-300">{l.name}</span>
                  <span className={over ? 'font-bold text-rose-600' : 'text-slate-500'}>
                    {stats.characters} / {l.max}
                  </span>
                </div>
                <div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                  <div
                    className={`h-full transition-all ${over ? 'bg-rose-500' : 'bg-gradient-to-r from-navy-800 to-brand-600'}`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}

export function CaseConverterTool({ tool }) {
  const toast = useToast()
  const [text, setText] = useState('')
  const [result, setResult] = useState('')

  const modes = [
    { id: 'upper', label: 'UPPERCASE' },
    { id: 'lower', label: 'lowercase' },
    { id: 'title', label: 'Title Case' },
    { id: 'sentence', label: 'Sentence case' },
    { id: 'camel', label: 'camelCase' },
    { id: 'pascal', label: 'PascalCase' },
    { id: 'snake', label: 'snake_case' },
    { id: 'kebab', label: 'kebab-case' },
    { id: 'constant', label: 'CONSTANT_CASE' },
    { id: 'alternating', label: 'aLtErNaTiNg' },
    { id: 'inverse', label: 'iNVERSE cASE' },
  ]

  const convert = async (mode) => {
    if (!text.trim()) return toast.error('Enter some text first.')
    try {
      const data = await postForJson('/text/case-convert', { text, mode })
      setResult(data.result)
    } catch (err) {
      toast.error(err.message)
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <ToolPageHeader tool={tool} />
      <div className="card-surface space-y-5 p-6">
        <div>
          <label className="label-text">Input Text</label>
          <textarea rows={6} value={text} onChange={(e) => setText(e.target.value)} placeholder="Type or paste text to transform..." className="input-field" />
        </div>

        <div className="flex flex-wrap gap-2">
          {modes.map((m) => (
            <button key={m.id} type="button" onClick={() => convert(m.id)} className="btn-secondary py-2 text-xs font-semibold">
              {m.label}
            </button>
          ))}
        </div>

        {result && (
          <div>
            <div className="mb-1.5 flex items-center justify-between">
              <label className="label-text mb-0">Converted Result</label>
              <CopyBtn text={result} />
            </div>
            <textarea rows={6} readOnly value={result} className="input-field bg-slate-50 font-mono text-sm dark:bg-navy-950" />
          </div>
        )}
      </div>
    </div>
  )
}

export function TextComparisonTool({ tool }) {
  const toast = useToast()
  const [textA, setTextA] = useState('')
  const [textB, setTextB] = useState('')
  const [ignoreCase, setIgnoreCase] = useState(false)
  const [ignoreWhitespace, setIgnoreWhitespace] = useState(false)
  const [diff, setDiff] = useState(null)

  const handleCompare = async () => {
    try {
      const data = await postForJson('/text/compare', {
        text_a: textA,
        text_b: textB,
        ignore_case: ignoreCase,
        ignore_whitespace: ignoreWhitespace,
      })
      setDiff(data)
    } catch (err) {
      toast.error(err.message)
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <ToolPageHeader tool={tool} />
      <div className="card-surface space-y-5 p-6">
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div>
            <label className="label-text">Original Text</label>
            <textarea rows={8} value={textA} onChange={(e) => setTextA(e.target.value)} placeholder="Paste original text..." className="input-field font-mono text-xs" />
          </div>
          <div>
            <label className="label-text">Modified Text</label>
            <textarea rows={8} value={textB} onChange={(e) => setTextB(e.target.value)} placeholder="Paste modified text..." className="input-field font-mono text-xs" />
          </div>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-4 text-xs text-slate-600 dark:text-slate-300">
            <label className="flex cursor-pointer items-center gap-2">
              <input type="checkbox" checked={ignoreCase} onChange={(e) => setIgnoreCase(e.target.checked)} className="h-4 w-4 rounded text-brand-600" />
              Ignore case
            </label>
            <label className="flex cursor-pointer items-center gap-2">
              <input type="checkbox" checked={ignoreWhitespace} onChange={(e) => setIgnoreWhitespace(e.target.checked)} className="h-4 w-4 rounded text-brand-600" />
              Ignore whitespace
            </label>
          </div>
          <button type="button" onClick={handleCompare} className="btn-primary">
            <GitCompareArrows className="h-4 w-4" /> Compare Texts
          </button>
        </div>
      </div>

      {diff && (
        <div className="card-surface space-y-4 p-6">
          <div className="flex flex-wrap items-center gap-3 text-xs font-semibold">
            <span className="rounded-full bg-indigo-100 px-3 py-1 text-navy-800 dark:bg-indigo-500/20 dark:text-indigo-300">
              Similarity: {diff.similarity_percent}%
            </span>
            <span className="rounded-full bg-emerald-100 px-3 py-1 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300">
              +{diff.added_lines} added
            </span>
            <span className="rounded-full bg-rose-100 px-3 py-1 text-rose-700 dark:bg-rose-500/20 dark:text-rose-300">
              -{diff.removed_lines} removed
            </span>
            <span className="rounded-full bg-slate-100 px-3 py-1 text-slate-600 dark:bg-slate-800 dark:text-slate-300">
              {diff.unchanged_lines} unchanged
            </span>
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-700">
            <table className="w-full font-mono text-xs">
              <tbody>
                {diff.rows.map((r, i) => {
                  const rowBg =
                    r.type === 'add'
                      ? 'bg-emerald-50 dark:bg-emerald-500/10'
                      : r.type === 'remove'
                      ? 'bg-rose-50 dark:bg-rose-500/10'
                      : r.type === 'modify'
                      ? 'bg-amber-50 dark:bg-amber-500/10'
                      : ''
                  return (
                    <tr key={i} className={`border-b border-slate-100 dark:border-slate-800 ${rowBg}`}>
                      <td className="w-10 select-none px-2 py-1 text-right text-slate-400">{r.line_a ?? ''}</td>
                      <td className="w-1/2 whitespace-pre-wrap break-all border-r border-slate-200 px-3 py-1 dark:border-slate-700">
                        {r.text_a}
                      </td>
                      <td className="w-10 select-none px-2 py-1 text-right text-slate-400">{r.line_b ?? ''}</td>
                      <td className="w-1/2 whitespace-pre-wrap break-all px-3 py-1">{r.text_b}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}

export function RemoveDuplicatesTool({ tool }) {
  const toast = useToast()
  const [text, setText] = useState('')
  const [opts, setOpts] = useState({
    case_sensitive: true,
    trim_whitespace: true,
    remove_empty: false,
    sort_result: false,
  })
  const [res, setRes] = useState(null)

  const handleRun = async () => {
    if (!text.trim()) return toast.error('Paste lines of text first.')
    try {
      const data = await postForJson('/text/remove-duplicates', { text, ...opts })
      setRes(data)
      toast.success(`Removed ${data.removed_lines} duplicate line(s).`)
    } catch (err) {
      toast.error(err.message)
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <ToolPageHeader tool={tool} />
      <div className="card-surface space-y-5 p-6">
        <textarea rows={8} value={text} onChange={(e) => setText(e.target.value)} placeholder="Paste one item per line..." className="input-field font-mono text-xs" />
        <div className="flex flex-wrap gap-4 text-xs text-slate-600 dark:text-slate-300">
          {[
            { k: 'case_sensitive', l: 'Case sensitive' },
            { k: 'trim_whitespace', l: 'Trim whitespace' },
            { k: 'remove_empty', l: 'Remove empty lines' },
            { k: 'sort_result', l: 'Sort alphabetically' },
          ].map((item) => (
            <label key={item.k} className="flex cursor-pointer items-center gap-2">
              <input type="checkbox" checked={opts[item.k]} onChange={(e) => setOpts({ ...opts, [item.k]: e.target.checked })} className="h-4 w-4 rounded text-brand-600" />
              {item.l}
            </label>
          ))}
        </div>
        <div className="flex justify-end">
          <button type="button" onClick={handleRun} className="btn-primary">
            <ListFilter className="h-4 w-4" /> Remove Duplicates
          </button>
        </div>

        {res && (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="text-slate-500">
                {res.original_lines} lines → <strong className="text-emerald-600">{res.unique_lines} unique</strong> ({res.removed_lines} removed)
              </span>
              <CopyBtn text={res.result} />
            </div>
            <textarea rows={8} readOnly value={res.result} className="input-field bg-slate-50 font-mono text-xs dark:bg-navy-950" />
          </div>
        )}
      </div>
    </div>
  )
}

export function TextCleanerTool({ tool }) {
  const toast = useToast()
  const [text, setText] = useState('')
  const [opts, setOpts] = useState({
    remove_extra_spaces: true,
    trim_lines: true,
    remove_empty_lines: true,
    strip_html: false,
    remove_urls: false,
    remove_emails: false,
    remove_numbers: false,
    remove_punctuation: false,
    remove_line_breaks: false,
  })
  const [res, setRes] = useState(null)

  const handleClean = async () => {
    if (!text) return toast.error('Enter text to clean.')
    try {
      const data = await postForJson('/text/clean', { text, ...opts })
      setRes(data)
      toast.success(`Cleaned! Removed ${data.chars_removed} character(s).`)
    } catch (err) {
      toast.error(err.message)
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <ToolPageHeader tool={tool} />
      <div className="card-surface space-y-5 p-6">
        <textarea rows={7} value={text} onChange={(e) => setText(e.target.value)} placeholder="Paste messy text, HTML snippets, or copied notes..." className="input-field text-sm" />
        <div className="grid grid-cols-2 gap-3 text-xs text-slate-600 dark:text-slate-300 sm:grid-cols-3">
          {[
            { k: 'remove_extra_spaces', l: 'Collapse extra spaces' },
            { k: 'trim_lines', l: 'Trim each line' },
            { k: 'remove_empty_lines', l: 'Remove empty lines' },
            { k: 'strip_html', l: 'Strip HTML tags' },
            { k: 'remove_urls', l: 'Remove URLs' },
            { k: 'remove_emails', l: 'Remove emails' },
            { k: 'remove_numbers', l: 'Remove numbers' },
            { k: 'remove_punctuation', l: 'Remove punctuation' },
            { k: 'remove_line_breaks', l: 'Join into single line' },
          ].map((item) => (
            <label key={item.k} className="flex cursor-pointer items-center gap-2 rounded-lg border border-slate-200/80 px-3 py-2 dark:border-slate-800">
              <input type="checkbox" checked={opts[item.k]} onChange={(e) => setOpts({ ...opts, [item.k]: e.target.checked })} className="h-4 w-4 rounded text-brand-600" />
              {item.l}
            </label>
          ))}
        </div>
        <div className="flex justify-end">
          <button type="button" onClick={handleClean} className="btn-primary">
            <Eraser className="h-4 w-4" /> Clean Text
          </button>
        </div>

        {res && (
          <div className="space-y-3">
            <div className="flex items-center justify-between text-xs">
              <span className="text-slate-500">
                {res.original_length} chars → <strong className="text-emerald-600">{res.cleaned_length} chars</strong>
              </span>
              <CopyBtn text={res.result} />
            </div>
            <textarea rows={7} readOnly value={res.result} className="input-field bg-slate-50 text-sm dark:bg-navy-950" />
          </div>
        )}
      </div>
    </div>
  )
}

export function LoremIpsumTool({ tool }) {
  const toast = useToast()
  const [count, setCount] = useState(3)
  const [unit, setUnit] = useState('paragraphs')
  const [startWithLorem, setStartWithLorem] = useState(true)
  const [htmlWrap, setHtmlWrap] = useState(false)
  const [res, setRes] = useState(null)

  const handleGenerate = async () => {
    try {
      const data = await postForJson('/text/lorem-ipsum', {
        count,
        unit,
        start_with_lorem: startWithLorem,
        html_wrap: htmlWrap,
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
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label className="label-text">Amount</label>
            <input type="number" min={1} max={100} value={count} onChange={(e) => setCount(Number(e.target.value) || 1)} className="input-field" />
          </div>
          <div>
            <label className="label-text">Unit</label>
            <select value={unit} onChange={(e) => setUnit(e.target.value)} className="input-field">
              <option value="paragraphs">Paragraphs</option>
              <option value="sentences">Sentences</option>
              <option value="words">Words</option>
            </select>
          </div>
          <div className="flex items-end pb-2">
            <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
              <input type="checkbox" checked={startWithLorem} onChange={(e) => setStartWithLorem(e.target.checked)} className="h-4 w-4 rounded text-brand-600" />
              Start with “Lorem ipsum...”
            </label>
          </div>
          <div className="flex items-end pb-2">
            <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
              <input type="checkbox" checked={htmlWrap} onChange={(e) => setHtmlWrap(e.target.checked)} className="h-4 w-4 rounded text-brand-600" />
              Wrap in &lt;p&gt; tags
            </label>
          </div>
        </div>
        <div className="flex justify-end">
          <button type="button" onClick={handleGenerate} className="btn-primary">
            <Sparkles className="h-4 w-4" /> Generate Text
          </button>
        </div>

        {res && (
          <div className="space-y-3">
            <div className="flex items-center justify-between text-xs">
              <span className="text-slate-500">Generated {res.word_count} words</span>
              <CopyBtn text={res.text} />
            </div>
            <textarea rows={9} readOnly value={res.text} className="input-field bg-slate-50 text-sm leading-relaxed dark:bg-navy-950" />
          </div>
        )}
      </div>
    </div>
  )
}
