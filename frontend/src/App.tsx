import { BrowserRouter, Routes, Route, Navigate, useParams } from 'react-router-dom'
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
import ForgotPassword from './pages/ForgotPassword'
import ResetPassword from './pages/ResetPassword'
import VerifyEmail from './pages/VerifyEmail'

const Dashboard = lazy(() => import('./pages/Dashboard'))
const Projects = lazy(() => import('./pages/Projects'))
const ProjectHub = lazy(() => import('./pages/ProjectHub'))
const GenerateProposal = lazy(() => import('./pages/GenerateProposal'))
const ProposalDetail = lazy(() => import('./pages/ProposalDetail'))
const ProposalEditor = lazy(() => import('./pages/ProposalEditor'))
const ProposalHistory = lazy(() => import('./pages/ProposalHistory'))
const KnowledgeBase = lazy(() => import('./pages/KnowledgeBase'))
const TemplateEditor = lazy(() => import('./pages/TemplateEditor'))
const SettingsPage = lazy(() => import('./pages/Settings'))
const SearchPage = lazy(() => import('./pages/Search'))
const PublicShareView = lazy(() => import('./pages/PublicShareView'))

function PageLoader() {
  return (
    <div className="flex items-center justify-center py-24">
      <div className="h-8 w-8 animate-spin rounded-full border-2 border-gray-300 border-t-blue-600" />
    </div>
  )
}

function RedirectToHub() {
  const { id } = useParams<{ id: string }>()
  return <Navigate to={`/projects/${id}/hub`} replace />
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
                <Route path="/forgot-password" element={<PublicRoute><ForgotPassword /></PublicRoute>} />
                <Route path="/reset-password" element={<PublicRoute><ResetPassword /></PublicRoute>} />
                <Route path="/verify-email" element={<VerifyEmail />} />

                <Route element={<ProtectedRoute><AppLayout /></ProtectedRoute>}>
                  {/* Core 5 navigation destinations */}
                  <Route path="/dashboard" element={<Suspense fallback={<PageLoader />}><Dashboard /></Suspense>} />
                  <Route path="/projects" element={<Suspense fallback={<PageLoader />}><Projects /></Suspense>} />
                  <Route path="/history" element={<Suspense fallback={<PageLoader />}><ProposalHistory /></Suspense>} />
                  <Route path="/knowledge" element={<Suspense fallback={<PageLoader />}><KnowledgeBase /></Suspense>} />
                  <Route path="/settings" element={<Suspense fallback={<PageLoader />}><SettingsPage /></Suspense>} />

                  {/* Focused workflow & detail routes */}
                  <Route path="/projects/:id" element={<RedirectToHub />} />
                  <Route path="/projects/:id/hub" element={<Suspense fallback={<PageLoader />}><ProjectHub /></Suspense>} />
                  <Route path="/generate" element={<Suspense fallback={<PageLoader />}><GenerateProposal /></Suspense>} />
                  <Route path="/proposals/:id" element={<Suspense fallback={<PageLoader />}><ProposalDetail /></Suspense>} />
                  <Route path="/proposals/:id/edit" element={<Suspense fallback={<PageLoader />}><ProposalEditor /></Suspense>} />
                  <Route path="/templates/:id/edit" element={<Suspense fallback={<PageLoader />}><TemplateEditor /></Suspense>} />
                  <Route path="/search" element={<Suspense fallback={<PageLoader />}><SearchPage /></Suspense>} />

                  {/* Legacy route redirects into consolidated tabbed hubs */}
                  <Route path="/analytics" element={<Navigate to="/dashboard?tab=analytics" replace />} />
                  <Route path="/rfps" element={<Navigate to="/projects?tab=rfps" replace />} />
                  <Route path="/clients" element={<Navigate to="/projects?tab=clients" replace />} />
                  <Route path="/company-profile" element={<Navigate to="/knowledge?tab=company" replace />} />
                  <Route path="/templates" element={<Navigate to="/knowledge?tab=templates" replace />} />
                  <Route path="/workspace" element={<Navigate to="/settings?tab=workspaces" replace />} />
                  <Route path="/team" element={<Navigate to="/settings?tab=team" replace />} />
                  <Route path="/billing" element={<Navigate to="/settings?tab=billing" replace />} />
                  <Route path="/activity" element={<Navigate to="/settings?tab=activity" replace />} />
                  <Route path="/profile" element={<Navigate to="/settings?tab=profile" replace />} />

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
