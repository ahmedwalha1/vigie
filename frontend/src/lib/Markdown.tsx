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

/** Small Markdown subset: headings, bullet/numbered lists, paragraphs. */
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
    const h = /^(#{1,3})\s+(.*)$/.exec(line)
    const ul = /^\s*[-*]\s+(.*)$/.exec(line)
    const ol = /^\s*\d+[.)]\s+(.*)$/.exec(line)
    if (h) {
      flush()
      const Tag = (`h${h[1].length}`) as 'h1' | 'h2' | 'h3'
      blocks.push(<Tag key={`h${idx}`}>{inline(h[2], `h${idx}`)}</Tag>)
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
