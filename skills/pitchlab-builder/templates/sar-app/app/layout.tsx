import type { Metadata } from "next"
import "./globals.css"

export const metadata: Metadata = {
  title: "__APP_TITLE__",
  description: "__APP_DESCRIPTION__",
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-GB" className="dark">
      <body className="min-h-screen">{children}</body>
    </html>
  )
}
