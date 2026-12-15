import { proposalsApi } from '../api/proposals'

export interface GenerationOutcome {
  status: string
  error?: string
}

function listenSse(
  id: string,
  timeoutMs: number,
  onStage?: (stage: string) => void
): Promise<GenerationOutcome | null> {
  if (typeof EventSource === 'undefined') {
    return Promise.resolve(null)
  }
  return new Promise((resolve) => {
    const token = localStorage.getItem('access_token')
    const base = import.meta.env.VITE_API_URL || '/api/v1'
    const es = new EventSource(
      `${base}/realtime/proposals/${id}/events?token=${encodeURIComponent(token || '')}`
    )
    const timer = setTimeout(() => {
      es.close()
      resolve(null)
    }, Math.max(0, timeoutMs))

    const done = (status: string, error?: string) => {
      clearTimeout(timer)
      es.close()
      resolve({ status, error })
    }

    const handleEvent = (ev: Event) => {
      try {
        const data = JSON.parse((ev as MessageEvent).data)
        if (typeof data.stage === 'string' && onStage) {
          onStage(data.stage)
        }
        if (data.status && data.status !== 'processing') {
          done(data.status, data.error)
        }
      } catch {
        /* ignore malformed frame */
      }
    }

    es.addEventListener('connected', handleEvent)
    es.addEventListener('status', handleEvent)
    es.addEventListener('progress', handleEvent)
    es.onerror = () => {
      clearTimeout(timer)
      es.close()
      resolve(null)
    }
  })
}

export async function waitForProposalGeneration(
  id: string,
  timeoutMs = 15 * 60 * 1000,
  onStage?: (stage: string) => void
): Promise<GenerationOutcome> {
  const deadline = Date.now() + timeoutMs
  let outcome = await listenSse(id, timeoutMs, onStage)

  while (!outcome && Date.now() < deadline) {
    const p = await proposalsApi.get(id)
    const status = p.data.status
    const error =
      p.data.error ??
      (p.data as { generation_metadata?: { error?: string } }).generation_metadata?.error
    if (status !== 'processing') {
      outcome = { status, error: error ?? undefined }
      break
    }
    await new Promise((r) => setTimeout(r, 3000))
  }

  if (!outcome || outcome.status === 'processing') {
    throw new Error('Generation timed out after 15 minutes')
  }
  if (outcome.status === 'error') {
    throw new Error(outcome.error || 'Generation failed')
  }
  return outcome
}
