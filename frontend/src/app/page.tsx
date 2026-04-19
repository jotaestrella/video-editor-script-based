'use client'

import { useState } from 'react'
import CutList, { SegmentItem } from '@/components/CutList'
import ProcessingStatus from '@/components/ProcessingStatus'
import UploadForm from '@/components/UploadForm'

type Stage = 'upload' | 'analyzing' | 'review' | 'rendering' | 'done'

interface AnalyzeStats {
  total: number
  cortar: number
  manter: number
  total_cut_s: number
}

interface RenderStats {
  duracao_original_s: number
  duracao_final_s: number
  removido_s: number
}

interface AnalyzeResponse {
  job_id: string
  segments: SegmentItem[]
  stats: AnalyzeStats
}

interface AutoResponse extends AnalyzeResponse {
  download_url: string
  stats: AnalyzeStats
}

interface RenderResponse {
  download_url: string
  stats: RenderStats
}

export default function Home() {
  const [stage, setStage] = useState<Stage>('upload')
  const [jobId, setJobId] = useState('')
  const [segments, setSegments] = useState<SegmentItem[]>([])
  const [analyzeStats, setAnalyzeStats] = useState<AnalyzeStats | null>(null)
  const [renderStats, setRenderStats] = useState<RenderStats | null>(null)
  const [downloadUrl, setDownloadUrl] = useState('')
  const [error, setError] = useState('')
  const [processingStep, setProcessingStep] = useState('')

  async function handleSubmit(video: File, roteiro: File, autoMode: boolean) {
    setError('')
    const form = new FormData()
    form.append('video', video)
    form.append('roteiro', roteiro)

    if (autoMode) {
      setStage('analyzing')
      setProcessingStep('Transcrevendo vídeo, identificando erros e montando...')
      try {
        const res = await fetch('/api/auto', { method: 'POST', body: form })
        if (!res.ok) {
          const text = await res.text()
          let detail = text
          try { detail = JSON.parse(text).detail ?? text } catch {}
          throw new Error(`[${res.status}] ${detail.slice(0, 400)}`)
        }
        const data = (await res.json()) as AutoResponse & { stats: AnalyzeStats; duracao_original_s?: number }
        // /auto returns analyze stats + render stats merged; extract render stats from inner `stats` structure
        const full = data as unknown as {
          job_id: string
          segments: SegmentItem[]
          stats: AnalyzeStats & RenderStats
          download_url: string
        }
        setJobId(full.job_id)
        setSegments(full.segments)
        setAnalyzeStats(full.stats)
        setDownloadUrl(full.download_url)
        setRenderStats({
          duracao_original_s: full.stats.duracao_original_s,
          duracao_final_s: full.stats.duracao_final_s,
          removido_s: full.stats.removido_s,
        })
        setStage('done')
      } catch (e: unknown) {
        setError(e instanceof Error ? e.message : 'Erro desconhecido.')
        setStage('upload')
      }
      return
    }

    // Manual review flow
    setStage('analyzing')
    setProcessingStep('Transcrevendo vídeo e identificando cortes...')
    try {
      const res = await fetch('/api/analyze', { method: 'POST', body: form })
      if (!res.ok) {
        const text = await res.text()
        let detail = text
        try { detail = JSON.parse(text).detail ?? text } catch {}
        throw new Error(`[${res.status}] ${detail.slice(0, 400)}`)
      }
      const data: AnalyzeResponse = await res.json()
      setJobId(data.job_id)
      setSegments(data.segments)
      setAnalyzeStats(data.stats)
      setStage('review')
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Erro desconhecido.')
      setStage('upload')
    }
  }

  async function handleRender() {
    setStage('rendering')
    setProcessingStep('Renderizando vídeo final com FFmpeg...')
    setError('')

    const overrides = segments.map((s) => ({ id: s.id, action: s.action }))

    try {
      const res = await fetch('/api/render', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ job_id: jobId, overrides }),
      })
      if (!res.ok) {
        const text = await res.text()
        let detail = text
        try { detail = JSON.parse(text).detail ?? text } catch {}
        throw new Error(`[${res.status}] ${detail.slice(0, 400)}`)
      }
      const data: RenderResponse = await res.json()
      setDownloadUrl(data.download_url)
      setRenderStats(data.stats)
      setStage('done')
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Erro desconhecido.')
      setStage('review')
    }
  }

  function handleReset() {
    setStage('upload')
    setJobId('')
    setSegments([])
    setAnalyzeStats(null)
    setRenderStats(null)
    setDownloadUrl('')
    setError('')
  }

  return (
    <main className="max-w-2xl mx-auto px-4 py-12">
      <div className="mb-10">
        <h1 className="text-2xl font-bold tracking-tight">Video Editor</h1>
        <p className="text-zinc-500 text-sm mt-1">
          Transcreve, identifica erros e monta seu video automaticamente com base no roteiro.
        </p>
      </div>

      {error && (
        <div className="mb-6 bg-red-950/50 border border-red-800 rounded-lg px-4 py-3 text-sm text-red-300">
          {error}
        </div>
      )}

      {stage === 'upload' && <UploadForm onSubmit={handleSubmit} disabled={false} />}

      {stage === 'analyzing' && <ProcessingStatus step={processingStep} />}

      {stage === 'review' && (
        <div className="flex flex-col gap-6">
          {analyzeStats && (
            <div className="flex gap-4 text-sm bg-zinc-900 border border-zinc-800 rounded-lg p-4">
              <span className="text-zinc-400">
                Cortes identificados:{' '}
                <span className="text-white font-semibold">{analyzeStats.cortar}</span>
              </span>
              <span className="text-zinc-400">
                Tempo removido:{' '}
                <span className="text-white font-semibold">{analyzeStats.total_cut_s}s</span>
              </span>
            </div>
          )}

          <CutList segments={segments} onChange={setSegments} />

          <div className="flex gap-3 pt-2">
            <button
              onClick={handleReset}
              className="px-4 py-2.5 rounded-lg text-sm border border-zinc-700 hover:border-zinc-500 transition-colors"
            >
              Voltar
            </button>
            <button
              onClick={handleRender}
              className="flex-1 py-2.5 rounded-lg text-sm font-medium bg-indigo-600 hover:bg-indigo-500 transition-colors"
            >
              Renderizar video final
            </button>
          </div>
        </div>
      )}

      {stage === 'rendering' && <ProcessingStatus step={processingStep} />}

      {stage === 'done' && (
        <div className="flex flex-col gap-6">
          <div className="bg-green-950/40 border border-green-900/50 rounded-lg p-5">
            <p className="font-semibold text-green-300 mb-3">Video pronto!</p>
            {renderStats && (
              <div className="flex flex-col gap-1 text-sm text-zinc-400">
                <span>
                  Original:{' '}
                  <span className="text-zinc-200">{renderStats.duracao_original_s}s</span>
                </span>
                <span>
                  Final:{' '}
                  <span className="text-zinc-200">{renderStats.duracao_final_s}s</span>
                </span>
                <span>
                  Removido:{' '}
                  <span className="text-red-400">{renderStats.removido_s}s</span>
                </span>
              </div>
            )}
          </div>

          <div className="flex gap-3">
            <button
              onClick={handleReset}
              className="px-4 py-2.5 rounded-lg text-sm border border-zinc-700 hover:border-zinc-500 transition-colors"
            >
              Novo video
            </button>
            <a
              href={`/api${downloadUrl}`}
              download
              className="flex-1 text-center py-2.5 rounded-lg text-sm font-medium bg-indigo-600 hover:bg-indigo-500 transition-colors"
            >
              Baixar video editado
            </a>
          </div>
        </div>
      )}
    </main>
  )
}
