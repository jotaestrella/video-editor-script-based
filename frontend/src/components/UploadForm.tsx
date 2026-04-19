'use client'

import { useRef, useState } from 'react'

interface Props {
  onSubmit: (video: File, roteiro: File, autoMode: boolean) => void
  disabled: boolean
}

function FileInput({
  label,
  accept,
  file,
  onChange,
}: {
  label: string
  accept: string
  file: File | null
  onChange: (f: File) => void
}) {
  const ref = useRef<HTMLInputElement>(null)
  return (
    <div
      onClick={() => ref.current?.click()}
      className="flex flex-col gap-1 border border-zinc-700 rounded-lg p-4 cursor-pointer hover:border-indigo-500 transition-colors"
    >
      <span className="text-xs text-zinc-500 uppercase tracking-wider">{label}</span>
      <span className="text-sm text-zinc-300 truncate">
        {file ? file.name : <span className="text-zinc-600">Selecionar arquivo...</span>}
      </span>
      <input
        ref={ref}
        type="file"
        accept={accept}
        className="hidden"
        onChange={(e) => e.target.files?.[0] && onChange(e.target.files[0])}
      />
    </div>
  )
}

export default function UploadForm({ onSubmit, disabled }: Props) {
  const [video, setVideo] = useState<File | null>(null)
  const [roteiro, setRoteiro] = useState<File | null>(null)
  const [autoMode, setAutoMode] = useState(true)

  const ready = video && roteiro

  return (
    <div className="flex flex-col gap-4">
      <FileInput label="Vídeo bruto" accept="video/*" file={video} onChange={setVideo} />
      <FileInput label="Roteiro (.docx)" accept=".docx" file={roteiro} onChange={setRoteiro} />

      <label className="flex items-start gap-3 cursor-pointer bg-zinc-900 border border-zinc-800 rounded-lg p-4 hover:border-zinc-700 transition-colors">
        <input
          type="checkbox"
          checked={autoMode}
          onChange={(e) => setAutoMode(e.target.checked)}
          className="mt-0.5 accent-indigo-500"
        />
        <div className="flex-1">
          <p className="text-sm text-zinc-200 font-medium">Modo automático</p>
          <p className="text-xs text-zinc-500 mt-0.5">
            Transcreve, identifica erros, corta e entrega o vídeo pronto. Sem etapa de revisão.
          </p>
        </div>
      </label>

      <button
        disabled={!ready || disabled}
        onClick={() => ready && onSubmit(video, roteiro, autoMode)}
        className="mt-2 py-3 rounded-lg font-medium text-sm transition-colors
          bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 disabled:cursor-not-allowed"
      >
        {autoMode ? 'Processar e montar vídeo' : 'Analisar para revisão'}
      </button>
    </div>
  )
}
