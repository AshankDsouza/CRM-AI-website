import { useState, type ChangeEvent, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate, type Location } from 'react-router-dom'
import { useAuth } from '../auth/useAuth.ts'

export type AuthMode = 'login' | 'signup'

interface AuthPageProps {
  mode: AuthMode
}

interface AuthFormState {
  full_name: string
  email: string
  password: string
  confirm: string
}

interface RedirectState {
  from?: Location
}

const EMPTY_FORM: AuthFormState = { full_name: '', email: '', password: '', confirm: '' }

function isRedirectState(value: unknown): value is RedirectState {
  return typeof value === 'object' && value !== null && 'from' in value
}

export default function AuthPage({ mode }: AuthPageProps) {
  const isSignup = mode === 'signup'
  const { user, login, signup } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const state: unknown = location.state
  const redirectTo = isRedirectState(state) && state.from ? state.from.pathname : '/'

  const [form, setForm] = useState<AuthFormState>(EMPTY_FORM)
  const [error, setError] = useState<string>('')
  const [submitting, setSubmitting] = useState<boolean>(false)

  if (user) return <Navigate to={redirectTo} replace />

  const update = (e: ChangeEvent<HTMLInputElement>): void => {
    const { name, value } = e.target
    setForm((prev) => ({ ...prev, [name]: value }))
  }

  async function handleSubmit(e: FormEvent<HTMLFormElement>): Promise<void> {
    e.preventDefault()
    setError('')
    if (isSignup && form.password !== form.confirm) {
      setError('Passwords do not match')
      return
    }
    setSubmitting(true)
    try {
      if (isSignup) await signup(form.full_name, form.email, form.password)
      else await login(form.email, form.password)
      void navigate(redirectTo, { replace: true })
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Something went wrong')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="auth-shell">
      <div className="auth-card">
        <div className="brand">Claims CRM</div>
        <h1>{isSignup ? 'Create your account' : 'Welcome back'}</h1>
        <p className="muted">
          {isSignup ? 'Start managing your customers in minutes.' : 'Sign in to continue to your workspace.'}
        </p>

        <form onSubmit={(e) => void handleSubmit(e)}>
          {isSignup && (
            <label>
              Full name
              <input name="full_name" value={form.full_name} onChange={update} required autoComplete="name" />
            </label>
          )}
          <label>
            Email
            <input type="email" name="email" value={form.email} onChange={update} required autoComplete="email" />
          </label>
          <label>
            Password
            <input
              type="password"
              name="password"
              value={form.password}
              onChange={update}
              required
              {...(isSignup ? { minLength: 8 } : {})}
              autoComplete={isSignup ? 'new-password' : 'current-password'}
            />
          </label>
          {isSignup && (
            <label>
              Confirm password
              <input
                type="password"
                name="confirm"
                value={form.confirm}
                onChange={update}
                required
                autoComplete="new-password"
              />
            </label>
          )}

          {error && (
            <div className="error" role="alert">
              {error}
            </div>
          )}

          <button type="submit" disabled={submitting}>
            {submitting ? 'Please wait…' : isSignup ? 'Create account' : 'Sign in'}
          </button>
        </form>

        <p className="switch">
          {isSignup ? (
            <>
              Already have an account? <Link to="/login">Sign in</Link>
            </>
          ) : (
            <>
              New here? <Link to="/signup">Create an account</Link>
            </>
          )}
        </p>
      </div>
    </div>
  )
}
