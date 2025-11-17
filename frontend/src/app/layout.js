import './globals.css'

export const metadata = {
  title: 'AI Appointment Chat',
  description: 'WhatsApp-like chat interface for AI appointment booking',
}

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  )
}

