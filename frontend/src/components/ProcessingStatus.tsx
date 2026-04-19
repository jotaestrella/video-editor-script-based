interface Props {
  step: string
}

export default function ProcessingStatus({ step }: Props) {
  return (
    <div className="flex flex-col items-center gap-4 py-16">
      <div className="w-10 h-10 border-4 border-indigo-500 border-t-transparent rounded-full animate-spin" />
      <p className="text-zinc-400 text-sm">{step}</p>
    </div>
  )
}
