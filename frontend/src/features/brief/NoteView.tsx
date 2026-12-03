import { Markdown } from '../../lib/Markdown'

/** The seven SAOIECL headings, matched on the model's heading lines whatever their markup ("### 1. SITUATION", "**1. SITUATION :**"). */
const SECTIONS: { key: string; label: string; short: string }[] = [
  { key: 'SITUATION', label: 'Situation', short: 'Situation' },
  { key: 'ANTICIPATION', label: 'Anticipation', short: 'Anticipation' },
  { key: 'OBJECTIFS', label: 'Objectifs', short: 'Objectifs' },
  { key: 'IDEE DE MANOEUVRE', label: 'Idée de manœuvre', short: 'Manœuvre' },
  { key: 'EXECUTION', label: 'Exécution', short: 'Exécution' },
  { key: 'COMMANDEMENT', label: 'Commandement et transmissions', short: 'Commandement' },
  { key: 'LOGISTIQUE', label: 'Logistique', short: 'Logistique' },
]

const plain = (s: string) =>
  s
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/Œ|œ/g, 'OE')
    .replace(/[#*_:]/g, '')
    .trim()
    .toUpperCase()

/** Index of the SAOIECL section a heading line opens, or -1. */
function sectionOf(line: string): number {
  const t = plain(line).replace(/^\d+\s*[.)]?\s*/, '')
  if (!t || t.length > 48) return -1
  return SECTIONS.findIndex((s) => t.startsWith(s.key))
}

/** The SAOIECL note as a document: section chips to jump, then numbered sections; plain Markdown when the model used no known heading. */
export function NoteView({ text, streaming }: { text: string; streaming: boolean }) {
  const preamble: string[] = []
  const bodies: { idx: number; lines: string[] }[] = []
  for (const line of text.replace(/\r\n/g, '\n').split('\n')) {
    const idx = sectionOf(line)
    if (idx >= 0) bodies.push({ idx, lines: [] })
    else if (bodies.length) bodies[bodies.length - 1].lines.push(line)
    else preamble.push(line)
  }
  if (!bodies.length) return <Markdown text={text} streaming={streaming} />
  const title = preamble.map((l) => l.replace(/[#*]/g, '').trim()).filter(Boolean)
  const jump = (i: number) => document.getElementById(`note-sec-${i}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  return (
    <article className="note-doc">
      <nav className="note-toc" aria-label="Sections de la note">
        {bodies.map(({ idx }, i) => (
          <button key={`${idx}-${i}`} onClick={() => jump(i)}>
            {idx + 1} {SECTIONS[idx].short}
          </button>
        ))}
      </nav>
      <header className="note-head">
        <h2>{title[0] ?? 'Note de situation SAOIECL'}</h2>
        {title.slice(1, 3).map((t) => (
          <p key={t}>{t}</p>
        ))}
      </header>
      {bodies.map(({ idx, lines }, i) => (
        <section key={`${idx}-${i}`} id={`note-sec-${i}`} className="note-sec">
          <h3>
            <span className="note-num">{idx + 1}</span>
            {SECTIONS[idx].label}
          </h3>
          <Markdown text={lines.join('\n')} streaming={streaming && i === bodies.length - 1} />
        </section>
      ))}
    </article>
  )
}
