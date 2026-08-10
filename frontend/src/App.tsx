import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { lazy, Suspense } from 'react'
import { Provider } from 'react-redux'
import { store } from './store'
import { ThemeProvider } from './providers/ThemeProvider'
import { AuthProvider } from './providers/AuthProvider'
import { QueryProvider } from './providers/QueryProvider'
import { ProtectedRoute } from './components/auth/ProtectedRoute'
import { PublicRoute } from './components/auth/PublicRoute'
import { AppLayout } from './components/layout/AppLayout'
import Login from './pages/Login'
import Register from './pages/Register'

const Dashboard = lazy(() => import('./pages/Dashboard'))
const WorkspacePage = lazy(() => import('./pages/Workspace'))
const Clients = lazy(() => import('./pages/Clients'))
const Projects = lazy(() => import('./pages/Projects'))
const ProjectHub = lazy(() => import('./pages/ProjectHub'))
const GenerateProposal = lazy(() => import('./pages/GenerateProposal'))
const ProposalDetail = lazy(() => import('./pages/ProposalDetail'))
const ProposalHistory = lazy(() => import('./pages/ProposalHistory'))
const BillingPage = lazy(() => import('./pages/Billing'))
const AnalyticsPage = lazy(() => import('./pages/Analytics'))
const ActivityPage = lazy(() => import('./pages/Activity'))
const KnowledgeBase = lazy(() => import('./pages/KnowledgeBase'))
const PublicShareView = lazy(() => import('./pages/PublicShareView'))

function PageLoader() {
  return (
    <div className="flex items-center justify-center py-24">
      <div className="h-8 w-8 animate-spin rounded-full border-2 border-gray-300 border-t-blue-600" />
    </div>
  )
}

function App() {
  return (
    <Provider store={store}>
      <QueryProvider>
        <ThemeProvider>
          <BrowserRouter>
            <AuthProvider>
              <Routes>
                <Route path="/login" element={<PublicRoute><Login /></PublicRoute>} />
                <Route path="/register" element={<PublicRoute><Register /></PublicRoute>} />

                <Route element={<ProtectedRoute><AppLayout /></ProtectedRoute>}>
                  <Route path="/dashboard" element={<Suspense fallback={<PageLoader />}><Dashboard /></Suspense>} />
                  <Route path="/workspace" element={<Suspense fallback={<PageLoader />}><WorkspacePage /></Suspense>} />
                  <Route path="/clients" element={<Suspense fallback={<PageLoader />}><Clients /></Suspense>} />
                  <Route path="/projects" element={<Suspense fallback={<PageLoader />}><Projects /></Suspense>} />
                  <Route path="/projects/:id" element={<Navigate to="/projects/:id/hub" replace />} />
                  <Route path="/projects/:id/hub" element={<Suspense fallback={<PageLoader />}><ProjectHub /></Suspense>} />
                  <Route path="/generate" element={<Suspense fallback={<PageLoader />}><GenerateProposal /></Suspense>} />
                  <Route path="/proposals/:id" element={<Suspense fallback={<PageLoader />}><ProposalDetail /></Suspense>} />
                  <Route path="/history" element={<Suspense fallback={<PageLoader />}><ProposalHistory /></Suspense>} />
                  <Route path="/billing" element={<Suspense fallback={<PageLoader />}><BillingPage /></Suspense>} />
                  <Route path="/analytics" element={<Suspense fallback={<PageLoader />}><AnalyticsPage /></Suspense>} />
                  <Route path="/activity" element={<Suspense fallback={<PageLoader />}><ActivityPage /></Suspense>} />
                  <Route path="/knowledge" element={<Suspense fallback={<PageLoader />}><KnowledgeBase /></Suspense>} />
                  <Route path="/" element={<Navigate to="/dashboard" replace />} />
                </Route>

                <Route path="/shared/:token" element={<Suspense fallback={<PageLoader />}><PublicShareView /></Suspense>} />

                <Route path="*" element={<Navigate to="/dashboard" replace />} />
              </Routes>
            </AuthProvider>
          </BrowserRouter>
        </ThemeProvider>
      </QueryProvider>
    </Provider>
  )
}

export default App
