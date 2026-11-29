import { useState, type FormEvent } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { homeFor, useAuth } from '../auth'
import { asApiError } from '../components/common'

// Synthetic seed accounts from northstar_api/db/seed.sql (local demo only).
const DEMO = [
  { name: 'Kavya Rao', role: 'Procurement', email: 'kavya.rao@northstar.test' },
  { name: 'Rahul Verma', role: 'Procurement', email: 'rahul.verma@northstar.test' },
  { name: 'Priya Nair', role: 'Finance', email: 'priya.nair@northstar.test' },
  { name: 'Sanjay Mehta', role: 'Legal', email: 'sanjay.mehta@northstar.test' },
  { name: 'Anita Desai', role: 'Approver', email: 'anita.desai@northstar.test' },
]
const DEMO_PASSWORD = 'Northstar@123'

export default function LoginPage() {
  const { user, signIn, notice } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to={homeFor(user.role)} replace />

  async function login(e: string, p: string) {
    setBusy(true)
    setError(null)
    try {
      const u = await signIn(e, p)
      navigate(homeFor(u.role), { replace: true })
    } catch (err) {
      setError(asApiError(err).message)
    } finally {
      setBusy(false)
    }
  }

  function onSubmit(ev: FormEvent) {
    ev.preventDefault()
    login(email, password)
  }

  return (
    <div className="login">
      <div className="login-card">
      <section className="login-panel">
        <p className="wordmark">Northstar <span>renewals</span></p>
        <h1>Sign in</h1>
        <p className="muted">Renew supplier contracts before their notice deadline, with Finance and Legal review built in.</p>
        {notice && <div className="note" role="status"><p>{notice}</p></div>}
        <form onSubmit={onSubmit}>
          <label><span>Work email</span>
            <input type="email" autoComplete="username" value={email} onChange={e => setEmail(e.target.value)} required />
          </label>
          <label><span>Password</span>
            <input type="password" autoComplete="current-password" value={password}
                   onChange={e => setPassword(e.target.value)} required />
          </label>
          {error && <div className="note note-error" role="alert"><p>{error}</p></div>}
          <button className="btn-primary" type="submit" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
        </form>
      </section>
      <aside className="login-demo" aria-labelledby="demo-title">
        <h2 id="demo-title">Demo accounts</h2>
        <p className="muted small">Synthetic users from the seed data. Password for all: <code>{DEMO_PASSWORD}</code></p>
        <ul>
          {DEMO.map(d => (
            <li key={d.email}>
              <button className="demo-user" disabled={busy} onClick={() => login(d.email, DEMO_PASSWORD)}>
                <strong>{d.name}</strong><span>{d.role}</span>
              </button>
            </li>
          ))}
        </ul>
      </aside>
      </div>
    </div>
  )
}
