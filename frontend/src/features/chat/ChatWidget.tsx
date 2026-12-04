import { useState } from 'react'
import { MessageCircle, X } from 'lucide-react'
import type { Focus } from '../../api/types'
import { ChatTab } from './ChatTab'

interface Props {
  incidentId: string
  focus: Focus | null
  horizon: number | null
  onClearFocus: () => void
}

/** Floating "Questions" bubble, bottom right. Stays mounted once opened so a streaming answer survives closing. */
export function ChatWidget(p: Props) {
  const [open, setOpen] = useState(false)
  const [seen, setSeen] = useState(false)
  const toggle = () => {
    setSeen(true)
    setOpen((o) => !o)
  }
  return (
    <>
      {seen && (
        <section className="chat-pop" hidden={!open} aria-label="Questions">
          <header>
            <b>Poser une question</b>
            <button className="icon-btn" onClick={toggle} aria-label="Fermer">
              <X size={16} />
            </button>
          </header>
          <ChatTab {...p} />
        </section>
      )}
      <button className="chat-fab" onClick={toggle} aria-label={open ? 'Fermer les questions' : 'Poser une question'} title="Poser une question">
        {open ? <X size={22} /> : <MessageCircle size={22} />}
      </button>
    </>
  )
}
