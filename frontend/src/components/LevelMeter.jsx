import { useEffect, useRef } from 'react'

/** Real microphone loudness, drawn without re-rendering React. */
export default function LevelMeter({ mic }) {
  const bar = useRef(null)
  useEffect(() => {
    let frame
    const draw = () => {
      const level = Math.min(1, Math.max(0, 1.5 + Math.log10(mic.level() + 1e-6) / 2)) // From -60 to -20 dB, so a quiet microphone shows too.
      if (bar.current) bar.current.style.transform = `scaleX(${level})`
      frame = requestAnimationFrame(draw)
    }
    draw()
    return () => cancelAnimationFrame(frame)
  }, [mic])
  return (
    <div className="meter" aria-hidden="true">
      <div ref={bar} />
    </div>
  )
}
