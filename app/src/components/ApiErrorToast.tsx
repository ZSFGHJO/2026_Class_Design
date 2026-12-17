import { useEffect, useRef, useState } from 'react'

export default function ApiErrorToast() {
  const [message, setMessage] = useState<string | null>(null)
  const timerRef = useRef<number | null>(null)

  useEffect(() => {
    const handler = (event: Event) => {
      const detail = (event as CustomEvent<string>).detail
      if (!detail) return
      setMessage(detail)
      if (timerRef.current !== null) {
        window.clearTimeout(timerRef.current)
      }
      timerRef.current = window.setTimeout(() => {
        setMessage(null)
        timerRef.current = null
      }, 4000)
    }

    window.addEventListener('cg:api-error', handler)
    return () => {
      window.removeEventListener('cg:api-error', handler)
      if (timerRef.current !== null) {
        window.clearTimeout(timerRef.current)
        timerRef.current = null
      }
    }
  }, [])

  if (!message) return null

  return (
    <div
      role="alert"
      className="fixed top-4 right-4 z-50 max-w-sm rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-600 shadow-lg"
    >
      {message}
    </div>
  )
}
