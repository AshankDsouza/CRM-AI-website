import { useAuth } from '../auth/useAuth.ts'
import ClaimsImport from '../components/ClaimsImport.tsx'

export default function HomePage() {
  const { user } = useAuth()
  if (user === null) return null
  const firstName = user.full_name.split(' ')[0] ?? user.full_name

  return (
    <>
      <h1>Hello, {firstName} 👋</h1>
      <ClaimsImport />
    </>
  )
}
