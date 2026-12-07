import { useState } from 'react'
import { MessageCircle, X } from 'lucide-react'
import type { Focus } from '../../api/types'
import { ChatTab } from './ChatTab'

interface Props {
  incidentId: string
  focus: Focus | null
  horizon: number | null
  onClearFocus: () => void
  open: boolean
  onToggle: () => void
}

/** "Questions": a bubble bottom right opens a column that replaces the right panel (grid cell of the board).
 *  Once opened it stays mounted, so a streaming answer survives closing. */
export function ChatWidget({ open, onToggle, ...p }: Props) {
  const [seen, setSeen] = useState(false)
  if (open && !seen) setSeen(true)
  return (
    <>
      {seen && (
        <section className="chat-col card" hidden={!open} aria-label="Questions">
          <header>
            <b>Poser une question</b>
            <button className="icon-btn" onClick={onToggle} aria-label="Fermer">
              <X size={16} />
            </button>
          </header>
          <ChatTab {...p} />
        </section>
      )}
      {!open && (
        <button className="chat-fab" onClick={onToggle} aria-label="Poser une question" title="Poser une question">
          <MessageCircle size={22} />
        </button>
      )}
    </>
  )
}
