import type { ReactNode } from 'react'
import { Header } from './Header'
import { Sidebar } from './Sidebar'
import { useLocation } from 'react-router-dom'

export function AppShell({ children }: { children: ReactNode }) {
  const location = useLocation()
  const isRunPage = location.pathname.startsWith('/run/')

  return (
    <div className="flex h-screen flex-col bg-background text-foreground">
      <Header />
      <div className="flex flex-1 overflow-hidden">
        <Sidebar />
        <main className={`flex-1 overflow-auto ${isRunPage ? 'p-0' : 'p-6'}`}>{children}</main>
      </div>
    </div>
  )
}
