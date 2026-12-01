import { useEffect, useState } from 'react'

const API_URL = import.meta.env.VITE_API_URL as string

type Status = 'checking' | 'online' | 'offline'

export default function App() {
  const [status, setStatus] = useState<Status>('checking')
  const [cuda, setCuda] = useState<boolean | null>(null)

  useEffect(() => {
    let cancelled = false
    let attempts = 0

    const check = async () => {
      try {
        const res = await fetch(`${API_URL}/health`)
        const data = (await res.json()) as { status: string; cuda: boolean }
        if (!cancelled) {
          setStatus('online')
          setCuda(data.cuda)
        }
      } catch {
        attempts += 1
        if (cancelled) return
        if (attempts >= 12) setStatus('offline')
        else setTimeout(check, 5000)
      }
    }

    check()
    return () => {
      cancelled = true
    }
  }, [])

  return (
    <main className="min-h-screen bg-neutral-950 text-neutral-100 flex flex-col items-center justify-center gap-4 p-6">
      <h1 className="text-5xl font-bold tracking-tight">Vena</h1>
      <p className="text-neutral-400">Restore damaged historical images.</p>
      <div className="rounded-full border border-neutral-700 px-4 py-2 text-sm">
        {status === 'checking' && 'Waking up the server...'}
        {status === 'online' && `Server online (GPU: ${cuda ? 'yes' : 'no'})`}
        {status === 'offline' && 'Server unreachable. Please try again later.'}
      </div>
    </main>
  )
}