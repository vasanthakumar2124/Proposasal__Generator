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
const WorkspacePage = lazy(() => import('./pages/Workspace'))
const Clients = lazy(() => import('./pages/Clients'))
const Projects = lazy(() => import('./pages/Projects'))
const ProjectHub = lazy(() => import('./pages/ProjectHub'))
const GenerateProposal = lazy(() => import('./pages/GenerateProposal'))
const ProposalDetail = lazy(() => import('./pages/ProposalDetail'))
const ProposalEditor = lazy(() => import('./pages/ProposalEditor'))
const ProposalHistory = lazy(() => import('./pages/ProposalHistory'))
const BillingPage = lazy(() => import('./pages/Billing'))
const AnalyticsPage = lazy(() => import('./pages/Analytics'))
const ActivityPage = lazy(() => import('./pages/Activity'))
const KnowledgeBase = lazy(() => import('./pages/KnowledgeBase'))
const RfpLibrary = lazy(() => import('./pages/RfpLibrary'))
const Templates = lazy(() => import('./pages/Templates'))
const TemplateEditor = lazy(() => import('./pages/TemplateEditor'))
const Team = lazy(() => import('./pages/Team'))
const SettingsPage = lazy(() => import('./pages/Settings'))
const ProfilePage = lazy(() => import('./pages/Profile'))
const SearchPage = lazy(() => import('./pages/Search'))
const PublicShareView = lazy(() => import('./pages/PublicShareView'))
const CompanyProfilePage = lazy(() => import('./pages/CompanyProfile'))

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
                  <Route path="/dashboard" element={<Suspense fallback={<PageLoader />}><Dashboard /></Suspense>} />
                  <Route path="/workspace" element={<Suspense fallback={<PageLoader />}><WorkspacePage /></Suspense>} />
                  <Route path="/clients" element={<Suspense fallback={<PageLoader />}><Clients /></Suspense>} />
                  <Route path="/projects" element={<Suspense fallback={<PageLoader />}><Projects /></Suspense>} />
                  <Route path="/projects/:id" element={<RedirectToHub />} />
                  <Route path="/projects/:id/hub" element={<Suspense fallback={<PageLoader />}><ProjectHub /></Suspense>} />
                  <Route path="/generate" element={<Suspense fallback={<PageLoader />}><GenerateProposal /></Suspense>} />
                  <Route path="/proposals/:id" element={<Suspense fallback={<PageLoader />}><ProposalDetail /></Suspense>} />
                  <Route path="/proposals/:id/edit" element={<Suspense fallback={<PageLoader />}><ProposalEditor /></Suspense>} />
                  <Route path="/history" element={<Suspense fallback={<PageLoader />}><ProposalHistory /></Suspense>} />
                  <Route path="/billing" element={<Suspense fallback={<PageLoader />}><BillingPage /></Suspense>} />
                  <Route path="/analytics" element={<Suspense fallback={<PageLoader />}><AnalyticsPage /></Suspense>} />
                  <Route path="/activity" element={<Suspense fallback={<PageLoader />}><ActivityPage /></Suspense>} />
                  <Route path="/knowledge" element={<Suspense fallback={<PageLoader />}><KnowledgeBase /></Suspense>} />
                  <Route path="/rfps" element={<Suspense fallback={<PageLoader />}><RfpLibrary /></Suspense>} />
                  <Route path="/templates" element={<Suspense fallback={<PageLoader />}><Templates /></Suspense>} />
                  <Route path="/templates/:id/edit" element={<Suspense fallback={<PageLoader />}><TemplateEditor /></Suspense>} />
                  <Route path="/team" element={<Suspense fallback={<PageLoader />}><Team /></Suspense>} />
                  <Route path="/company-profile" element={<Suspense fallback={<PageLoader />}><CompanyProfilePage /></Suspense>} />
                  <Route path="/settings" element={<Suspense fallback={<PageLoader />}><SettingsPage /></Suspense>} />
                  <Route path="/profile" element={<Suspense fallback={<PageLoader />}><ProfilePage /></Suspense>} />
                  <Route path="/search" element={<Suspense fallback={<PageLoader />}><SearchPage /></Suspense>} />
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
