import { useEffect, useState, type ReactNode } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { REVIEWER_ROLES, ROLE_LABEL, useAuth } from '../auth'

const icon = (d: ReactNode) => (
  <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8"
       strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{d}</svg>
)
const ICONS = {
  due: icon(<><circle cx="12" cy="13" r="8" /><path d="M12 9v4l2.5 2.5M9 2h6" /></>),
  reviews: icon(<><path d="M9 11l2 2 4-4" /><rect x="4" y="3" width="16" height="18" rx="2" /></>),
  renewals: icon(<><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z" /><path d="M14 3v5h5M9 13h6M9 17h4" /></>),
  menu: icon(<path d="M4 6h16M4 12h16M4 18h10" />),
}

/** Breadcrumb from the current path, e.g. /renewals/7 → Home / All renewals / Request 7 */
function crumbs(path: string): { label: string; to?: string }[] {
  const [first, second] = path.split('/').filter(Boolean)
  const section: Record<string, { label: string; to: string }> = {
    due: { label: 'Due for renewal', to: '/due' },
    reviews: { label: 'My reviews', to: '/reviews' },
    renewals: { label: 'All renewals', to: '/renewals' },
    contracts: { label: 'Contracts', to: '/due' },
  }
  const out: { label: string; to?: string }[] = [{ label: 'Home', to: '/' }]
  if (section[first]) out.push(second ? section[first] : { label: section[first].label })
  if (second === 'new') out.push({ label: 'Start renewal' })
  else if (second && first === 'contracts') out.push({ label: `Contract ${second}` })
  else if (second) out.push({ label: `Request ${second}` })
  return out
}

export default function Layout() {
  const { user, signOut } = useAuth()
  const { pathname } = useLocation()
  const [collapsed, setCollapsed] = useState(false)     // desktop: icons only
  const [open, setOpen] = useState(false)               // mobile: drawer

  useEffect(() => { setOpen(false) }, [pathname])
  if (!user) return null

  const nav = [
    user.role === 'PROCUREMENT' && { to: '/due', label: 'Due for renewal', icon: ICONS.due },
    REVIEWER_ROLES.includes(user.role) && { to: '/reviews', label: 'My reviews', icon: ICONS.reviews },
    { to: '/renewals', label: 'All renewals', icon: ICONS.renewals },
  ].filter(Boolean) as { to: string; label: string; icon: ReactNode }[]

  function toggle() {
    if (window.matchMedia('(max-width: 820px)').matches) setOpen(o => !o)
    else setCollapsed(c => !c)
  }

  const trail = crumbs(pathname)
  return (
    <div className={`app ${collapsed ? 'is-collapsed' : ''} ${open ? 'is-open' : ''}`}>
      <aside className="sidebar" aria-label="Sidebar">
        <Link to="/" className="brand">
          <span className="brand-mark" aria-hidden="true">N</span>
          <span className="brand-text">Northstar CLM<small>Contract renewals</small></span>
        </Link>
        <p className="sidebar-label">Workspace</p>
        <nav aria-label="Main">
          {nav.map(n => (
            <NavLink key={n.to} to={n.to} title={collapsed ? n.label : undefined}>
              {n.icon}<span>{n.label}</span>
            </NavLink>
          ))}
        </nav>
      </aside>
      {open && <div className="scrim" onClick={() => setOpen(false)} aria-hidden="true" />}

      <div className="main">
        <header className="topbar">
          <button className="icon-btn" onClick={toggle} aria-label="Toggle navigation"
                  aria-expanded={open || !collapsed}>{ICONS.menu}</button>
          <nav className="breadcrumb" aria-label="Breadcrumb">
            <ol>
              {trail.map((c, i) => (
                <li key={i}>{c.to && i < trail.length - 1 ? <Link to={c.to}>{c.label}</Link> : <span aria-current="page">{c.label}</span>}</li>
              ))}
            </ol>
          </nav>
          <div className="whoami">
            <span className="user-chip">
              <span className="avatar" aria-hidden="true">{user.full_name.split(' ').map(p => p[0]).join('')}</span>
              <span>{user.full_name}<small>{ROLE_LABEL[user.role]}</small></span>
            </span>
            <button className="btn-quiet" onClick={() => signOut()}>Sign out</button>
          </div>
        </header>
        <main className="page">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
