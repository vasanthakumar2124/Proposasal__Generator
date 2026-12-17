import { useState, useEffect } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { authApi } from '../api/auth'
import { Button } from '../components/ui/Button'
import { AuthShell } from '../components/auth/AuthShell'

export default function VerifyEmail() {
  const [searchParams] = useSearchParams()
  const token = searchParams.get('token')
  const [status, setStatus] = useState<'loading' | 'success' | 'error'>('loading')

  useEffect(() => {
    if (!token) {
      setStatus('error')
      return
    }
    authApi.verifyEmail(token)
      .then(() => setStatus('success'))
      .catch(() => setStatus('error'))
  }, [token])

  const description =
    status === 'loading'
      ? 'Verifying your email...'
      : status === 'success'
      ? 'Your email has been verified!'
      : 'Verification failed'

  return (
    <AuthShell title="Email Verification" description={description}>
      <div className="text-center">
        {status === 'loading' && (
          <div className="flex justify-center py-4">
            <div className="h-8 w-8 animate-spin rounded-full border-2 border-border border-t-[#C8792C]" />
          </div>
        )}
        {status === 'success' && (
          <div className="space-y-4">
            <p className="text-sm text-muted-foreground">
              Your email address has been verified. You can now use all features of your account.
            </p>
            <Link to="/dashboard">
              <Button className="w-full">Go to Dashboard</Button>
            </Link>
          </div>
        )}
        {status === 'error' && (
          <div className="space-y-4">
            <p className="text-sm text-muted-foreground">
              This verification link is invalid or has expired.
            </p>
            <Link to="/login">
              <Button className="w-full">Back to Sign In</Button>
            </Link>
          </div>
        )}
      </div>
    </AuthShell>
  )
}
