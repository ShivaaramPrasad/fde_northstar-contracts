import type { ReactNode } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { homeFor, REVIEWER_ROLES, useAuth } from './auth'
import Layout from './components/Layout'
import ContractPage from './pages/ContractPage'
import DuePage from './pages/DuePage'
import LoginPage from './pages/LoginPage'
import NewRenewalPage from './pages/NewRenewalPage'
import RenewalPage from './pages/RenewalPage'
import RenewalsPage from './pages/RenewalsPage'
import ReviewsPage from './pages/ReviewsPage'
import type { Role } from './types'

/** Hides screens the role can't use. The API still enforces every permission. */
function Guard({ roles, children }: { roles?: Role[]; children: ReactNode }) {
  const { user } = useAuth()
  if (!user) return <Navigate to="/login" replace />
  if (roles && !roles.includes(user.role)) return <Navigate to={homeFor(user.role)} replace />
  return <>{children}</>
}

export default function App() {
  const { user } = useAuth()
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<Guard><Layout /></Guard>}>
        <Route path="/due" element={<Guard roles={['PROCUREMENT']}><DuePage /></Guard>} />
        <Route path="/contracts/:id" element={<ContractPage />} />
        <Route path="/renewals" element={<RenewalsPage />} />
        <Route path="/renewals/new" element={<Guard roles={['PROCUREMENT']}><NewRenewalPage /></Guard>} />
        <Route path="/renewals/:id" element={<RenewalPage />} />
        <Route path="/reviews" element={<Guard roles={REVIEWER_ROLES}><ReviewsPage /></Guard>} />
      </Route>
      <Route path="*" element={<Navigate to={user ? homeFor(user.role) : '/login'} replace />} />
    </Routes>
  )
}
