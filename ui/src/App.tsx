import { BrowserRouter, Routes, Route, useLocation } from 'react-router-dom'
import { PipelineProvider } from '@/store/pipeline-context'
import { AppShell } from '@/components/layout/AppShell'
import { DashboardPage } from '@/pages/DashboardPage'
import { FlowGraphPage } from '@/pages/FlowGraphPage'
import { KnowledgeBasePage } from '@/pages/KnowledgeBasePage'
import { SettingsPage } from '@/pages/SettingsPage'
import { withErrorBoundary } from '@/hoc/withErrorBoundary'

// Wrap each page individually with an error boundary so errors in one page
// don't affect the rest of the app. The HOC composition keeps App clean.
const SafeDashboard = withErrorBoundary(DashboardPage)
const SafeFlowGraph = withErrorBoundary(FlowGraphPage)
const SafeKnowledgeBase = withErrorBoundary(KnowledgeBasePage)
const SafeSettings = withErrorBoundary(SettingsPage)

function AppContent() {
  // useLocation keeps error boundaries keyed per route so navigation resets them
  const location = useLocation()
  const key = location.pathname

  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<SafeDashboard key={key} />} />
        <Route path="/run/:runId" element={<SafeFlowGraph key={key} />} />
        <Route path="/kb" element={<SafeKnowledgeBase key={key} />} />
        <Route path="/settings" element={<SafeSettings key={key} />} />
      </Routes>
    </AppShell>
  )
}

export default function App() {
  return (
    <PipelineProvider>
      <BrowserRouter>
        <AppContent />
      </BrowserRouter>
    </PipelineProvider>
  )
}
