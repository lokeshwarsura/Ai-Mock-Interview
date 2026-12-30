import { useEffect, useRef, useState } from 'react'

const HIDDEN_LOOKS = 12 // About four seconds. A cough or a glance aside needs no remark.

/** The person's own camera, as in a video call. What is read from it goes into the report, not here. */
export default function Preview({ camera, helpful }) {
  const video = useRef(null)
  const [hidden, setHidden] = useState(false)
  useEffect(() => {
    video.current.srcObject = camera.stream
    let missed = 0
    return camera.watch((look) => {
      missed = look.inFrame ? 0 : missed + 1
      setHidden(missed >= HIDDEN_LOOKS)
    })
  }, [camera])
  return (
    <div className="preview">
      <video ref={video} autoPlay muted playsInline aria-label="Your camera" />
      <p role="status">{helpful && hidden && "We can't see your face. Sit in good light, facing the camera."}</p>
    </div>
  )
}
