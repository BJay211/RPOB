import { FormEvent, useState } from 'react'
import { Link } from 'react-router-dom'
import { login, SessionUser } from '../services/api'
import { PasswordInput } from '../ui/PasswordInput'

export function LoginPage({ onLogin }: { onLogin: (user: SessionUser) => void }) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setBusy(true)
    const data = new FormData(event.currentTarget)
    try {
      onLogin(await login(String(data.get('username')), String(data.get('password'))))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not sign in')
    } finally { setBusy(false) }
  }
  return <main className="login-page">
    <section className="login-art-panel">
      <img src="/school-campus.svg" alt="Students studying together in a bright secondary-school classroom" />
      <div className="login-art-caption"><span>LEARN · GROW · ACHIEVE</span><h2>Every student’s progress starts with a great school team.</h2><p>A welcoming space for the people who help students thrive.</p></div>
    </section>
    <section className="login-shell">
      <div className="brand-mark">SR</div><p className="eyebrow">School Results</p>
      <h1>Welcome back</h1><p className="muted">Sign in to your school workspace.</p>
      <form onSubmit={submit} className="stack"><label>Username or email<input name="username" autoComplete="username" required /></label>
        <label>Password<PasswordInput name="password" autoComplete="current-password" required /></label>
        {error && <p className="error" role="alert">{error}</p>}<button disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
      </form>
      <p className="auth-links">New staff member? <Link to="/register">Create an account</Link></p>
    </section>
  </main>
}
