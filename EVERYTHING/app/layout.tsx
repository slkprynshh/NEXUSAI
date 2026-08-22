import { Analytics } from '@vercel/analytics/next'
import type { Metadata, Viewport } from 'next'
import './globals.css'

export const metadata: Metadata = {
  title: 'Nexus AI · Business work, reliably done',
  description: 'Nexus AI is the operating layer for reliable, verifiable business workflows.',
  generator: 'Nexus AI',
}

export const viewport: Viewport = {
  colorScheme: 'light',
  themeColor: '#fafaf9',
  userScalable: false,
}

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en" className="bg-background"><body className="antialiased">{children}{process.env.NODE_ENV === 'production' && <Analytics />}</body></html>
}
