import type { ReactNode } from 'react'

/** Inline: **bold**, `code`, and [D3] doctrine citations rendered as chips. */
function inline(text: string, key: string): ReactNode[] {
  const out: ReactNode[] = []
  const re = /(\*\*[^*]+\*\*|`[^`]+`|\[D\d+\])/g
  let last = 0
  let i = 0
  for (const m of text.matchAll(re)) {
    if (m.index > last) out.push(text.slice(last, m.index))
    const tok = m[0]
    const k = `${key}-${i++}`
    if (tok.startsWith('**')) out.push(<strong key={k}>{tok.slice(2, -2)}</strong>)
    else if (tok.startsWith('`')) out.push(<code key={k}>{tok.slice(1, -1)}</code>)
    else out.push(<span key={k} className="cite">{tok.slice(1, -1)}</span>)
    last = m.index + tok.length
  }
  if (last < text.length) out.push(text.slice(last))
  return out
}

/** Small Markdown subset: headings (# to ######, and a lone **bold** line), bullet/numbered lists, paragraphs. */
export function Markdown({ text, streaming = false }: { text: string; streaming?: boolean }) {
  const blocks: ReactNode[] = []
  const lines = text.replace(/\r\n/g, '\n').split('\n')
  let list: { ordered: boolean; items: string[] } | null = null
  const flush = () => {
    if (!list) return
    const Tag = list.ordered ? 'ol' : 'ul'
    const k = `l${blocks.length}`
    blocks.push(<Tag key={k}>{list.items.map((it, i) => <li key={i}>{inline(it, `${k}-${i}`)}</li>)}</Tag>)
    list = null
  }
  lines.forEach((line, idx) => {
    // models write "#### Titre" or a bold line on its own as a sub-heading: both become real headings (h4 at most)
    const hx = /^(#{1,6})\s+(.*?)\s*#*$/.exec(line)
    const hb = /^\s*\*\*([^*]+?)\s*:?\s*\*\*\s*:?\s*$/.exec(line)
    const h = hx ? { level: hx[1].length, text: hx[2] } : hb ? { level: 4, text: hb[1] } : null
    const ul = /^\s*[-*•]\s+(.*)$/.exec(line)
    const ol = /^\s*\d+[.)]\s+(.*)$/.exec(line)
    if (h) {
      flush()
      const Tag = `h${Math.min(h.level, 4)}` as 'h1' | 'h2' | 'h3' | 'h4'
      blocks.push(<Tag key={`h${idx}`}>{inline(h.text, `h${idx}`)}</Tag>)
    } else if (ul || ol) {
      const ordered = !!ol
      if (!list || list.ordered !== ordered) {
        flush()
        list = { ordered, items: [] }
      }
      list.items.push((ul ?? ol)![1])
    } else if (line.trim() === '') {
      flush()
    } else {
      flush()
      blocks.push(<p key={`p${idx}`}>{inline(line, `p${idx}`)}</p>)
    }
  })
  flush()
  return <div className={`md${streaming ? ' typing' : ''}`}>{blocks}</div>
}
