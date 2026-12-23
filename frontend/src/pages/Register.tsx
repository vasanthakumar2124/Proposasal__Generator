import { Link } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { useAppDispatch, useAppSelector } from '../store/hooks'
import { register as registerUser, clearError } from '../store/slices/authSlice'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { AuthShell } from '../components/auth/AuthShell'

const registerSchema = z.object({
  name: z
    .string()
    .trim()
    .min(2, 'Name must be at least 2 characters')
    .refine((v) => /[A-Za-z]/.test(v), 'Name must contain letters'),
  email: z.string().email('Invalid email address'),
  password: z.string().min(8, 'Password must be at least 8 characters'),
  company_name: z
    .string()
    .trim()
    .min(1, 'Company name is required')
    .refine((v) => /[A-Za-z]/.test(v), 'Company name must contain letters'),
})

type RegisterFormData = z.infer<typeof registerSchema>

export default function Register() {
  const dispatch = useAppDispatch()
  const { loading, error } = useAppSelector((state) => state.auth)

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<RegisterFormData>({
    resolver: zodResolver(registerSchema),
  })

  const onSubmit = async (data: RegisterFormData) => {
    dispatch(clearError())
    dispatch(registerUser(data))
  }

  return (
    <AuthShell
      title="Create your account"
      description="Start generating winning proposals with Proposiq"
    >
      <form noValidate onSubmit={handleSubmit(onSubmit)} className="space-y-3.5">
        {error && (
          <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </div>
        )}
        <div className="space-y-1">
          <label className="text-xs font-semibold text-[#3A2B1D]" htmlFor="name">
            Your Name
          </label>
          <Input
            id="name"
            placeholder="John Doe"
            className="h-10 rounded-xl border-[#E5D7C3] bg-white text-[#241A12] placeholder:text-[#9A8978]"
            {...register('name')}
          />
          {errors.name && (
            <p className="text-xs text-red-600">{errors.name.message}</p>
          )}
        </div>
        <div className="space-y-1">
          <label className="text-xs font-semibold text-[#3A2B1D]" htmlFor="company_name">
            Company Name
          </label>
          <Input
            id="company_name"
            placeholder="Acme Corp"
            className="h-10 rounded-xl border-[#E5D7C3] bg-white text-[#241A12] placeholder:text-[#9A8978]"
            {...register('company_name')}
          />
          {errors.company_name && (
            <p className="text-xs text-red-600">{errors.company_name.message}</p>
          )}
        </div>
        <div className="space-y-1">
          <label className="text-xs font-semibold text-[#3A2B1D]" htmlFor="email">
            Email
          </label>
          <Input
            id="email"
            type="email"
            placeholder="name@company.com"
            className="h-10 rounded-xl border-[#E5D7C3] bg-white text-[#241A12] placeholder:text-[#9A8978]"
            {...register('email')}
          />
          {errors.email && (
            <p className="text-xs text-red-600">{errors.email.message}</p>
          )}
        </div>
        <div className="space-y-1">
          <label className="text-xs font-semibold text-[#3A2B1D]" htmlFor="password">
            Password
          </label>
          <Input
            id="password"
            type="password"
            placeholder="At least 8 characters"
            className="h-10 rounded-xl border-[#E5D7C3] bg-white text-[#241A12] placeholder:text-[#9A8978]"
            {...register('password')}
          />
          {errors.password && (
            <p className="text-xs text-red-600">{errors.password.message}</p>
          )}
        </div>
        <Button
          type="submit"
          className="h-10 w-full rounded-xl bg-gradient-to-r from-[#D99543] via-[#C8792C] to-[#B8681E] text-sm font-semibold text-white shadow-md shadow-[#C8792C]/25 hover:brightness-105"
          disabled={loading}
        >
          {loading ? 'Creating account...' : 'Create account'}
        </Button>
      </form>
      <p className="mt-5 text-center text-xs text-[#6B5A49]">
        Already have an account?{' '}
        <Link to="/login" className="font-semibold text-[#A8601E] hover:underline">
          Sign in
        </Link>
      </p>
    </AuthShell>
  )
}
