import { useState } from "react"
import { Link, useNavigate, useSearchParams } from "react-router-dom"
import { AuthShell } from "../components/AuthShell"
import { resetPassword } from "../services/api"

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const token = searchParams.get("token") ?? ""

  const [password, setPassword] = useState("")
  const [confirm, setConfirm] = useState("")
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (password !== confirm) {
      setError("Passwords do not match.")
      return
    }
    setError(null)
    setLoading(true)
    try {
      await resetPassword(token, password)
      navigate("/login", { state: { message: "Password reset successfully. Please log in." } })
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid or expired token.")
    } finally {
      setLoading(false)
    }
  }

  if (!token) {
    return (
      <AuthShell title="Link not valid" subtitle="This reset link is missing or incomplete. Request a new one from the login page.">
        <p className="auth__error">Invalid reset link.</p>
        <Link className="auth__link" to="/login">Back to login</Link>
      </AuthShell>
    )
  }

  return (
    <AuthShell title="Choose a new password" subtitle="Use at least 6 characters.">

      <form className="auth__form" onSubmit={handleSubmit}>
        <label className="auth__label">
          New password
          <input
            className="auth__input"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            autoFocus
            minLength={6}
          />
        </label>

        <label className="auth__label">
          Confirm password
          <input
            className="auth__input"
            type="password"
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            required
            minLength={6}
          />
        </label>

        {error && <p className="auth__error">{error}</p>}

        <button className="auth__submit" type="submit" disabled={loading}>
          {loading ? "Saving..." : "Reset password"}
        </button>
      </form>
    </AuthShell>
  )
}
