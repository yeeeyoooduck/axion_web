import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useDispatch } from 'react-redux'
import { ArrowLeft, LineChart } from 'lucide-react'

import { login } from '../store/userSlice'
import { loginUser, registerUser } from '../api'

type Mode = 'login' | 'register'

function parseAuthError(err: unknown): string {
  if (!(err instanceof Error)) return 'Неизвестная ошибка авторизации'
  if (err.message.includes('409')) return 'Пользователь с таким email уже зарегистрирован'
  if (err.message.includes('401')) return 'Неверный email или пароль'
  if (err.message.includes('422')) return 'Проверьте формат email и длину пароля'
  return 'Не удалось выполнить запрос. Попробуйте позже.'
}

export function AuthPage() {
  const dispatch = useDispatch()
  const navigate = useNavigate()

  const [mode, setMode] = useState<Mode>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const submit = async () => {
    setLoading(true)
    setError(null)
    try {
      const payload =
        mode === 'login'
          ? await loginUser(email.trim(), password)
          : await registerUser(email.trim(), password)
      dispatch(
        login({
          id: payload.user.id,
          email: payload.user.email,
          token: payload.access_token,
        }),
      )
      navigate('/dashboard', { replace: true })
    } catch (e) {
      setError(parseAuthError(e))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[var(--color-bg-light)] flex items-center justify-center p-4 relative overflow-hidden">
      <div className="absolute inset-0 pointer-events-none">
        <div className="absolute -top-20 -left-20 w-80 h-80 rounded-full bg-[var(--color-brand-blue)]/10 blur-3xl" />
        <div className="absolute -bottom-24 -right-16 w-96 h-96 rounded-full bg-[var(--color-brand-green)]/10 blur-3xl" />
        <div className="absolute inset-0 opacity-30 [background:linear-gradient(to_right,#dbe5f0_1px,transparent_1px),linear-gradient(to_bottom,#dbe5f0_1px,transparent_1px)] [background-size:28px_28px]" />
      </div>

      <div className="w-full max-w-md bg-white/95 backdrop-blur-sm rounded-3xl border border-[var(--color-border)] shadow-sm p-6 md:p-8 relative">
        <div className="flex items-center justify-between mb-5">
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 text-xs font-bold text-[var(--color-brand-blue)] hover:opacity-80"
          >
            <ArrowLeft size={14} />
            На главную
          </Link>
          <LineChart size={16} className="text-[var(--color-brand-blue)]/70" />
        </div>

        <Link to="/" className="inline-block text-2xl font-black tracking-tight mb-5">
          AXION
        </Link>
        <h1 className="text-2xl font-black mb-2">
          {mode === 'login' ? 'Вход в аккаунт' : 'Регистрация'}
        </h1>
        <p className="text-sm text-[var(--color-text-muted)] mb-5">
          {mode === 'login'
            ? 'Войдите, чтобы открыть личный кабинет и торговые данные.'
            : 'Создайте аккаунт, чтобы работать с сигналами и историей.'}
        </p>

        <div className="flex gap-2 mb-5">
          <button
            type="button"
            onClick={() => setMode('login')}
            className={`flex-1 py-2 rounded-xl font-bold text-sm ${
              mode === 'login'
                ? 'bg-[var(--color-brand-blue)] text-white'
                : 'bg-[#F8F9FA] text-[var(--color-text-muted)]'
            }`}
          >
            Вход
          </button>
          <button
            type="button"
            onClick={() => setMode('register')}
            className={`flex-1 py-2 rounded-xl font-bold text-sm ${
              mode === 'register'
                ? 'bg-[var(--color-brand-blue)] text-white'
                : 'bg-[#F8F9FA] text-[var(--color-text-muted)]'
            }`}
          >
            Регистрация
          </button>
        </div>

        <div className="space-y-3">
          <div>
            <label className="text-xs font-medium text-[var(--color-text-muted)] mb-1 block">
              Email
            </label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full bg-[#F8F9FA] border border-[var(--color-border)] rounded-xl py-2.5 px-3 text-sm font-medium outline-none focus:border-[var(--color-brand-blue)]"
              placeholder="you@example.com"
            />
          </div>
          <div>
            <label className="text-xs font-medium text-[var(--color-text-muted)] mb-1 block">
              Пароль
            </label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full bg-[#F8F9FA] border border-[var(--color-border)] rounded-xl py-2.5 px-3 text-sm font-medium outline-none focus:border-[var(--color-brand-blue)]"
              placeholder="Минимум 6 символов"
              onKeyDown={(e) => {
                if (e.key === 'Enter') void submit()
              }}
            />
          </div>
        </div>

        {error && (
          <div className="mt-4 text-sm rounded-xl border border-red-200 bg-red-50 text-red-700 px-3 py-2">
            {error}
          </div>
        )}

        <button
          type="button"
          onClick={() => void submit()}
          disabled={loading}
          className="mt-5 w-full py-3 rounded-xl bg-[var(--color-brand-blue)] text-white font-bold hover:opacity-90 disabled:opacity-60"
        >
          {loading
            ? 'Выполняем...'
            : mode === 'login'
              ? 'Войти'
              : 'Создать аккаунт'}
        </button>
      </div>
    </div>
  )
}
