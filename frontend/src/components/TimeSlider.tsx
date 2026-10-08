import React, { useEffect, useState } from 'react'
import { Play, Pause, ChevronLeft, ChevronRight } from 'lucide-react'

interface TimeSliderProps {
  durationMin: number
  currentMin: number
  onChange: (val: number) => void
}

export const TimeSlider: React.FC<TimeSliderProps> = ({
  durationMin,
  currentMin,
  onChange,
}) => {
  const [isPlaying, setIsPlaying] = useState(false)
  const [speed, setSpeed] = useState<number>(1)

  // Auto-play interval
  useEffect(() => {
    if (!isPlaying) return

    const interval = setInterval(() => {
      onChange(Math.min(currentMin + 5 * speed, durationMin))
    }, 400)

    return () => clearInterval(interval)
  }, [isPlaying, currentMin, durationMin, speed, onChange])

  // Stop if reached end
  useEffect(() => {
    if (currentMin >= durationMin) {
      setIsPlaying(false)
    }
  }, [currentMin, durationMin])

  // Keyboard shortcut listener
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'ArrowRight') {
        onChange(Math.min(currentMin + 15, durationMin))
      } else if (e.key === 'ArrowLeft') {
        onChange(Math.max(currentMin - 15, 0))
      } else if (e.code === 'Space') {
        setIsPlaying((p) => !p)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [currentMin, durationMin, onChange])

  const hours = Math.floor(currentMin / 60)
  const mins = Math.floor(currentMin % 60)
  const formattedTime = `H+${hours}h${mins < 10 ? '0' : ''}${mins}`

  return (
    <div
      style={{
        position: 'absolute',
        bottom: 24,
        left: '50%',
        transform: 'translateX(-50%)',
        background: 'var(--bg-secondary)',
        padding: '10px 20px',
        borderRadius: 30,
        boxShadow: '0 8px 24px rgba(0,0,0,0.4)',
        border: '1px solid var(--border-color)',
        display: 'flex',
        alignItems: 'center',
        gap: 16,
        zIndex: 10,
        width: '60%',
        maxWidth: 700,
      }}
    >
      {/* Play/Pause Button */}
      <button
        onClick={() => setIsPlaying(!isPlaying)}
        style={{
          background: 'var(--accent-blue)',
          border: 'none',
          color: '#fff',
          width: 36,
          height: 36,
          borderRadius: '50%',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          cursor: 'pointer',
        }}
      >
        {isPlaying ? <Pause size={18} /> : <Play size={18} />}
      </button>

      {/* Step buttons */}
      <button
        onClick={() => onChange(Math.max(currentMin - 15, 0))}
        style={{ background: 'none', border: 'none', color: 'var(--text-secondary)', cursor: 'pointer' }}
      >
        <ChevronLeft size={20} />
      </button>

      {/* Slider Track */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 4 }}>
        <input
          type="range"
          min={0}
          max={durationMin || 720}
          value={currentMin}
          onChange={(e) => onChange(Number(e.target.value))}
          style={{ width: '100%', accentColor: 'var(--fire-orange)', cursor: 'pointer' }}
        />
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11, color: 'var(--text-muted)' }}>
          <span>H+0</span>
          <span>{Math.round((durationMin || 720) / 60)}h</span>
        </div>
      </div>

      <button
        onClick={() => onChange(Math.min(currentMin + 15, durationMin))}
        style={{ background: 'none', border: 'none', color: 'var(--text-secondary)', cursor: 'pointer' }}
      >
        <ChevronRight size={20} />
      </button>

      {/* Current Hour Display */}
      <div
        style={{
          fontFamily: 'var(--font-mono)',
          fontWeight: 700,
          fontSize: 14,
          color: 'var(--fire-orange)',
          minWidth: 80,
          textAlign: 'right',
        }}
      >
        {formattedTime}
      </div>

      {/* Speed multiplier */}
      <button
        onClick={() => setSpeed((s) => (s === 1 ? 2 : s === 2 ? 4 : 1))}
        style={{
          background: 'var(--bg-tertiary)',
          border: 'none',
          color: 'var(--text-primary)',
          padding: '4px 8px',
          borderRadius: 6,
          fontSize: 11,
          fontFamily: 'var(--font-mono)',
          cursor: 'pointer',
        }}
      >
        {speed}x
      </button>
    </div>
  )
}
