import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  title: 'Video Editor',
  description: 'Edição automática de vídeo baseada em roteiro',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR">
      <body className="bg-zinc-950 text-zinc-100 min-h-screen antialiased">
        {children}
      </body>
    </html>
  )
}
