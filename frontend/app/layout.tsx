import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  title: 'BuzzScore - NHL Game Ratings',
  description: 'NHL game and player ratings',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body suppressHydrationWarning>{children}</body>
    </html>
  )
}

