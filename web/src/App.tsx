import { Provider } from 'react-redux';
import { store } from './store';
import { useSelector } from 'react-redux';
import { BrowserRouter, Navigate, Routes, Route } from 'react-router-dom';
import type { ReactElement } from 'react';
import type { RootState } from './store';

import { PublicLayout } from './layouts/PublicLayout';
import { DashboardLayout } from './layouts/DashboardLayout';

import { LandingPage } from './pages/LandingPage';
import { DashboardOverview } from './pages/DashboardOverview';
import { TradingPage } from './pages/TradingPage';
import { HistoryPage } from './pages/HistoryPage';
import { AiNewsFeedPage } from './pages/AiNewsFeedPage';
import { AuthPage } from './pages/AuthPage';
import { ProfilePage } from './pages/ProfilePage';
import { SupportPage } from './pages/SupportPage';

import './index.css';

function RequireAuth({ children }: { children: ReactElement }) {
  const isAuthenticated = useSelector((state: RootState) => state.user.isAuthenticated);
  if (!isAuthenticated) return <Navigate to="/auth" replace />;
  return children;
}

function GuestOnly({ children }: { children: ReactElement }) {
  const isAuthenticated = useSelector((state: RootState) => state.user.isAuthenticated);
  if (isAuthenticated) return <Navigate to="/dashboard" replace />;
  return children;
}

export default function App() {
  return (
    <Provider store={store}>
      <BrowserRouter>
        <Routes>
          {/* Public Routes */}
          <Route path="/" element={<PublicLayout />}>
            <Route index element={<LandingPage />} />
          </Route>

          <Route
            path="/auth"
            element={
              <GuestOnly>
                <AuthPage />
              </GuestOnly>
            }
          />

          {/* Dashboard Routes */}
          <Route
            path="/dashboard"
            element={
              <RequireAuth>
                <DashboardLayout />
              </RequireAuth>
            }
          >
            <Route index element={<DashboardOverview />} />
            <Route path="trade" element={<TradingPage />} />
            <Route path="history" element={<HistoryPage />} />
            <Route path="news" element={<AiNewsFeedPage />} />
            <Route path="support" element={<SupportPage />} />
            <Route path="profile" element={<ProfilePage />} />
            <Route path="settings" element={
              <div className="bg-white p-8 rounded-3xl border border-[var(--color-border)] shadow-sm">
                <h2 className="text-2xl font-bold mb-4">Настройки</h2>
                <p className="text-[var(--color-text-muted)]">Настройки профиля, темы и уведомлений.</p>
              </div>
            } />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </Provider>
  );
}