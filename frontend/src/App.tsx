import { Navigate, Route, Routes } from 'react-router-dom'
import ProtectedRoute from './auth/ProtectedRoute.tsx'
import AppLayout from './components/AppLayout.tsx'
import AuthPage from './pages/AuthPage.tsx'
import ClaimDetailPage from './pages/ClaimDetailPage.tsx'
import ClaimsPage from './pages/ClaimsPage.tsx'
import HomePage from './pages/HomePage.tsx'
import PaymentsPage from './pages/PaymentsPage.tsx'

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/signup" element={<AuthPage mode="signup" />} />
      <Route
        element={
          <ProtectedRoute>
            <AppLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<HomePage />} />
        <Route path="claims" element={<ClaimsPage />} />
        <Route path="claims/:claimId" element={<ClaimDetailPage />} />
        <Route path="payments" element={<PaymentsPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
