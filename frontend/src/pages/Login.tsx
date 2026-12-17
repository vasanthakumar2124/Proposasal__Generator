import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Eye, EyeOff } from 'lucide-react'
import { useAppDispatch, useAppSelector } from '../store/hooks'
import { login, clearError } from '../store/slices/authSlice'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { AuthShell } from '../components/auth/AuthShell'

const loginSchema = z.object({
  email: z.string().email('Invalid email address'),
  password: z.string().min(1, 'Password is required'),
})

type LoginFormData = z.infer<typeof loginSchema>

export default function Login() {
  const dispatch = useAppDispatch()
  const { loading, error } = useAppSelector((state) => state.auth)
  const [showPassword, setShowPassword] = useState(false)
  const [rememberMe, setRememberMe] = useState(true)

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LoginFormData>({
    resolver: zodResolver(loginSchema),
  })

  const onSubmit = async (data: LoginFormData) => {
    dispatch(clearError())
    dispatch(login(data))
  }

  return (
    <AuthShell title="Sign In">
      <form noValidate onSubmit={handleSubmit(onSubmit)} className="space-y-4">
        {error && (
          <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </div>
        )}
        <div className="space-y-1.5">
          <label className="text-xs font-semibold text-[#3A2B1D]" htmlFor="email">
            Email
          </label>
          <Input
            id="email"
            type="email"
            placeholder="name@company.com"
            className="h-10 rounded-xl border-[#E5D7C3] bg-white text-[#241A12] placeholder:text-[#9A8978] focus-visible:border-[#C8792C] focus-visible:ring-[#C8792C]/30"
            {...register('email')}
          />
          {errors.email && (
            <p className="text-xs text-red-600">{errors.email.message}</p>
          )}
        </div>
        <div className="space-y-1.5">
          <label className="text-xs font-semibold text-[#3A2B1D]" htmlFor="password">
            Password
          </label>
          <div className="relative">
            <Input
              id="password"
              type={showPassword ? 'text' : 'password'}
              placeholder="Enter your password"
              className="h-10 rounded-xl border-[#E5D7C3] bg-white pr-10 text-[#241A12] placeholder:text-[#9A8978] focus-visible:border-[#C8792C] focus-visible:ring-[#C8792C]/30"
              {...register('password')}
            />
            <button
              type="button"
              aria-label={showPassword ? 'Hide password' : 'Show password'}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-[#8C7A68] transition-colors hover:text-[#241A12]"
              onClick={() => setShowPassword(!showPassword)}
            >
              {showPassword ? <Eye className="h-4 w-4" /> : <EyeOff className="h-4 w-4" />}
            </button>
          </div>
          {errors.password && (
            <p className="text-xs text-red-600">{errors.password.message}</p>
          )}
        </div>

        <div className="flex items-center justify-between pt-0.5 text-xs">
          <label className="inline-flex cursor-pointer items-center gap-2 text-[#5B4632]">
            <input
              type="checkbox"
              checked={rememberMe}
              onChange={(e) => setRememberMe(e.target.checked)}
              className="h-4 w-4 rounded border-[#D4C3AD] accent-[#C8792C]"
            />
            <span>Remember me</span>
          </label>
          <Link to="/forgot-password" className="font-medium text-[#A8601E] hover:underline">
            Forgot Password?
          </Link>
        </div>

        <Button
          type="submit"
          className="h-10 w-full rounded-xl bg-gradient-to-r from-[#D99543] via-[#C8792C] to-[#B8681E] text-sm font-semibold text-white shadow-md shadow-[#C8792C]/25 hover:brightness-105"
          disabled={loading}
        >
          {loading ? 'Signing in...' : 'Sign In'}
        </Button>
      </form>

      <p className="mt-6 text-center text-xs text-[#6B5A49]">
        Don&apos;t have an account?{' '}
        <Link to="/register" className="font-semibold text-[#A8601E] hover:underline">
          Sign up
        </Link>
      </p>
    </AuthShell>
  )
}
