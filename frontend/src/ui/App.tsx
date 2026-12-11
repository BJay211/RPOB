import { useEffect, useState } from 'react'
import {
  BrowserRouter,
  Link,
  NavLink,
  Navigate,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from 'react-router-dom'
import { AdminDashboard } from '../pages/AdminDashboard'
import { AdminAssignmentsPage } from '../pages/AdminAssignmentsPage'
import { LoginPage } from '../pages/LoginPage'
import { PrincipalDashboard } from '../pages/PrincipalDashboard'
import { RegistrationChoicePage, RegistrationPage } from '../pages/RegistrationPage'
import { ResultGenerationPage } from '../pages/ResultGenerationPage'
import { ResultsByClassPage } from '../pages/ResultsByClassPage'
import { StudentDirectoryPage } from '../pages/StudentDirectoryPage'
import { TeacherDashboard } from '../pages/TeacherDashboard'
import { request, SessionUser } from '../services/api'

function homeForRole(role: string) {
  if (role === 'admin') return '/admin'
  if (role === 'principal') return '/principal'
  return '/teacher'
}

export function App() {
  return <BrowserRouter><Routes>
    <Route path="/register" element={<RegistrationChoicePage />} />
    <Route path="/register/teacher" element={<RegistrationPage role="teacher" />} />
    <Route path="/register/principal" element={<RegistrationPage role="principal" />} />
    <Route path="*" element={<AuthenticatedPortal />} />
  </Routes></BrowserRouter>
}

function AuthenticatedPortal() {
  const [user, setUser] = useState<SessionUser | null>(null)
  const [loading, setLoading] = useState(true)
  const location = useLocation()
  const navigate = useNavigate()
  const [menuOpen, setMenuOpen] = useState(false)

  useEffect(() => {
    if (!sessionStorage.getItem('access_token')) {
      setLoading(false)
      return
    }
    void request<SessionUser>('/auth/me')
      .then(setUser)
      .catch(() => sessionStorage.removeItem('access_token'))
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => setMenuOpen(false), [location.pathname])

  useEffect(() => {
    if (!menuOpen) return
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMenuOpen(false)
    }
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [menuOpen])

  function signIn(nextUser: SessionUser) {
    setUser(nextUser)
    navigate(homeForRole(nextUser.role), { replace: true })
  }

  if (loading) return <main className="shell">Loading workspace…</main>
  if (!user) return <LoginPage onLogin={signIn} />

  const home = homeForRole(user.role)
  const path = location.pathname
  const roleMatches =
    (path.startsWith('/admin') && user.role === 'admin') ||
    (path.startsWith('/principal') && user.role === 'principal') ||
    (path.startsWith('/teacher') && user.role === 'teacher')
  if (!roleMatches && path !== '/login' && path !== '/') return <Navigate to={home} replace />

  const links = user.role === 'admin'
    ? [{ to: '/admin', label: 'Overview', icon: 'overview', end: true }, { to: '/admin/students', label: 'All students', icon: 'students' }, { to: '/admin/assignments', label: 'Teacher Allocation', icon: 'assignments' }, { to: '/admin/results', label: 'Results', icon: 'results' }]
    : user.role === 'principal'
      ? [{ to: '/principal', label: 'Principal portal', icon: 'overview', end: true }]
      : [{ to: '/teacher', label: 'Teacher portal', icon: 'overview', end: true }, { to: '/teacher/class-results', label: 'Class results', icon: 'results' }, { to: '/teacher/results', label: 'Generate results', icon: 'generate' }]
  const currentSection = links.find((link) => location.pathname === link.to || location.pathname.startsWith(`${link.to}/`))

  return <div className="portal-shell">
    <button className={`sidebar-backdrop ${menuOpen ? 'visible' : ''}`} aria-label="Close navigation menu" onClick={() => setMenuOpen(false)} tabIndex={menuOpen ? 0 : -1}/>
    <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`} id="primary-navigation">
      <Link className="sidebar-brand" to={home}><span className="brand-mini">SR</span><span><strong>School Results</strong><small>Management portal</small></span></Link>
      <div className="sidebar-section-label">WORKSPACE</div>
      <nav className="sidebar-links" aria-label="Main navigation">
        {links.map((link) => <NavLink key={link.to} to={link.to} end={'end' in link ? link.end : false} className={({ isActive }) => `sidebar-link ${isActive ? 'sidebar-link-active' : ''}`}>
          <span className="nav-icon" aria-hidden="true"><NavIcon name={link.icon}/></span><span>{link.label}</span><span className="nav-chevron" aria-hidden="true">›</span>
        </NavLink>)}
      </nav>
      <div className="sidebar-bottom"><div className="profile-card"><span className="profile-avatar">{user.full_name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase()}</span><span className="profile-copy"><strong>{user.full_name}</strong><small>{user.role.replace(/_/g, ' ')}</small></span></div>
        <button className="sign-out-button" onClick={() => { sessionStorage.removeItem('access_token'); setUser(null); navigate('/login') }}><span aria-hidden="true">↪</span> Sign out</button>
      </div>
    </aside>
    <div className="portal-main">
      <header className="app-topbar">
        <button className="menu-toggle" aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'} aria-controls="primary-navigation" aria-expanded={menuOpen} onClick={() => setMenuOpen((open) => !open)}><span/><span/><span/></button>
        <div className="topbar-title"><span className="topbar-kicker">{user.role.replace(/_/g, ' ')}</span><strong>{currentSection?.label ?? 'School workspace'}</strong></div>
        <span className="topbar-date">School Results Management</span>
      </header>
      <main className="page-content"><Routes>
        <Route path="/admin" element={user.role === 'admin' ? <AdminDashboard user={user}/> : <Navigate to={home} replace />} />
        <Route path="/admin/students" element={user.role === 'admin' ? <StudentDirectoryPage/> : <Navigate to={home} replace />} />
        <Route path="/admin/assignments" element={user.role === 'admin' ? <AdminAssignmentsPage/> : <Navigate to={home} replace />} />
        <Route path="/admin/results" element={user.role === 'admin' ? <ResultsByClassPage/> : <Navigate to={home} replace />} />
        <Route path="/admin/results/:studentId" element={user.role === 'admin' ? <ResultsByClassPage/> : <Navigate to={home} replace />} />
        <Route path="/teacher/class-results" element={user.role === 'teacher' ? <ResultsByClassPage audience="teacher" teacherId={user.id}/> : <Navigate to={home} replace />} />
        <Route path="/teacher/class-results/:studentId" element={user.role === 'teacher' ? <ResultsByClassPage audience="teacher" teacherId={user.id}/> : <Navigate to={home} replace />} />
        <Route path="/principal" element={user.role === 'principal' ? <PrincipalDashboard user={user}/> : <Navigate to={home} replace />} />
        <Route path="/teacher" element={user.role === 'teacher' ? <TeacherDashboard user={user}/> : <Navigate to={home} replace />} />
        <Route path="/teacher/results" element={user.role === 'teacher' ? <ResultGenerationPage/> : <Navigate to={home} replace />} />
        <Route path="/login" element={<Navigate to={home} replace />} />
        <Route path="/" element={<Navigate to={home} replace />} />
        <Route path="*" element={<Navigate to={home} replace />} />
      </Routes></main>
    </div>
  </div>
}

function NavIcon({ name }: { name: string }) {
  const common = { width: 18, height: 18, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const }
  if (name === 'students') return <svg {...common}><circle cx="9" cy="8" r="3.5"/><path d="M3 20v-1.3a6 6 0 0 1 12 0V20M16 5.2a3.5 3.5 0 0 1 0 6.6m2 2.2a5.4 5.4 0 0 1 3 4.7V20"/></svg>
  if (name === 'results') return <svg {...common}><path d="M6 3.8h8l4 4V20H6z"/><path d="M14 4v4h4M9 12h6M9 16h6"/></svg>
  if (name === 'assignments') return <svg {...common}><path d="M5 5h14v15H5zM8 3v4m8-4v4M8 11h2m4 0h2M8 15h2m4 0h2"/><path d="m10 18 1.4 1.4L14.5 16"/></svg>
  if (name === 'generate') return <svg {...common}><circle cx="12" cy="12" r="8.5"/><path d="M12 8v8M8 12h8"/></svg>
  return <svg {...common}><rect x="3.5" y="3.5" width="7" height="7" rx="1.4"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.4"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.4"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.4"/></svg>
}
