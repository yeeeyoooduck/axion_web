import { Outlet, Link, useLocation, useNavigate } from 'react-router-dom';
import { LayoutDashboard, LineChart, History, Newspaper, MessageCircleMore, Settings, LogOut } from 'lucide-react';
import { useDispatch, useSelector } from 'react-redux';
import { useEffect } from 'react';
import type { AppDispatch, RootState } from '../store';
import { logout } from '../store/userSlice';
import {
  closeAccountTrade,
  fetchAccountSummary,
  fetchAccountTradesHistory,
  fetchSignal,
  openAccountTrade,
} from '../api';
import { setAccountSnapshot, tradeRowToPosition } from '../store/demoAccountSlice';
import { FIXED_BAR, FIXED_INST_ID } from '../market';

export function DashboardLayout() {
  const location = useLocation();
  const navigate = useNavigate();
  const dispatch = useDispatch<AppDispatch>();
  const balance = useSelector((state: RootState) => state.demoAccount.balanceUSDT);
  const autoTradingEnabled = useSelector((state: RootState) => state.demoAccount.autoTradingEnabled);
  const autoTradeStakeUSDT = useSelector((state: RootState) => state.demoAccount.autoTradeStakeUSDT);
  const autoTradeLeverage = useSelector((state: RootState) => state.demoAccount.autoTradeLeverage);
  const openPositions = useSelector((state: RootState) => state.demoAccount.positions);
  const userEmail = useSelector((state: RootState) => state.user.email);
  const userInitial = (userEmail?.trim()?.[0] ?? 'U').toUpperCase();
  
  const navItems = [
    { path: '/dashboard', label: 'Обзор', icon: LayoutDashboard },
    { path: '/dashboard/trade', label: 'Торговля', icon: LineChart },
    { path: '/dashboard/history', label: 'История', icon: History },
    { path: '/dashboard/news', label: 'Лента ИИ', icon: Newspaper },
    { path: '/dashboard/support', label: 'Поддержка', icon: MessageCircleMore },
    { path: '/dashboard/settings', label: 'Настройки', icon: Settings },
  ];

  useEffect(() => {
    let isMounted = true;
    const loadAccount = async () => {
      try {
        const [summary, history] = await Promise.all([
          fetchAccountSummary(),
          fetchAccountTradesHistory('closed', 500),
        ]);
        if (!isMounted) return;
        dispatch(
          setAccountSnapshot({
            balanceUSDT: summary.balance_usdt,
            positions: summary.open_positions.map(tradeRowToPosition),
            closedTrades: history.map(tradeRowToPosition),
            autoTradingEnabled: summary.auto_trading_enabled,
            autoTradeStakeUSDT: summary.auto_trade_stake_usdt,
            autoTradeLeverage: summary.auto_trade_leverage,
          }),
        );
      } catch {
        if (!isMounted) return;
        dispatch(logout());
        navigate('/auth', { replace: true });
      }
    };
    void loadAccount();
    return () => {
      isMounted = false;
    };
  }, [dispatch, navigate]);

  useEffect(() => {
    let isMounted = true;
    let busy = false;
    const symbol = FIXED_INST_ID.replace('-', '');

    const syncState = async () => {
      const [summary, history] = await Promise.all([
        fetchAccountSummary(),
        fetchAccountTradesHistory('closed', 500),
      ]);
      if (!isMounted) return;
      dispatch(
        setAccountSnapshot({
          balanceUSDT: summary.balance_usdt,
          positions: summary.open_positions.map(tradeRowToPosition),
          closedTrades: history.map(tradeRowToPosition),
          autoTradingEnabled: summary.auto_trading_enabled,
          autoTradeStakeUSDT: summary.auto_trade_stake_usdt,
          autoTradeLeverage: summary.auto_trade_leverage,
        }),
      );
    };

    const runAuto = async () => {
      if (!autoTradingEnabled || busy) return;
      busy = true;
      try {
        const sig = await fetchSignal(FIXED_INST_ID, FIXED_BAR);
        const modelSide = sig?.prediction?.side?.toUpperCase() ?? 'NO_SIGNAL';
        const price = sig?.close;
        if (!price || !Number.isFinite(price)) return;

        const current = openPositions.filter((p) => p.symbol.toUpperCase() === symbol);
        const hasLong = current.some((p) => p.type === 'long');
        const hasShort = current.some((p) => p.type === 'short');

        const closeAll = async () => {
          for (const p of current) {
            await closeAccountTrade(p.id, price);
          }
        };

        if (modelSide === 'LONG') {
          if (hasLong && !hasShort) return;
          await closeAll();
          await openAccountTrade({
            symbol,
            side: 'long',
            stake_usdt: autoTradeStakeUSDT,
            leverage: autoTradeLeverage,
            entry_price: price,
          });
          await syncState();
          return;
        }

        if (modelSide === 'SHORT') {
          if (hasShort && !hasLong) return;
          await closeAll();
          await openAccountTrade({
            symbol,
            side: 'short',
            stake_usdt: autoTradeStakeUSDT,
            leverage: autoTradeLeverage,
            entry_price: price,
          });
          await syncState();
          return;
        }

        if (current.length > 0) {
          await closeAll();
          await syncState();
        }
      } catch {
      } finally {
        busy = false;
      }
    };

    void runAuto();
    const timer = window.setInterval(() => {
      void runAuto();
    }, 60_000);
    return () => {
      isMounted = false;
      window.clearInterval(timer);
    };
  }, [
    autoTradingEnabled,
    autoTradeLeverage,
    autoTradeStakeUSDT,
    dispatch,
    openPositions,
  ]);

  return (
    <div className="min-h-screen bg-[var(--color-bg-light)] flex">
      {/* Sidebar */}
      <aside className="w-64 bg-white border-r border-[var(--color-border)] flex flex-col">
        <div className="h-16 flex items-center px-6 border-b border-[var(--color-border)]">
          <Link to="/" className="text-2xl font-black tracking-tighter text-[var(--color-brand-blue)]">AXION</Link>
        </div>
        
        <div className="p-6">
          <div className="bg-[#F0F4F8] rounded-2xl p-4 mb-6">
            <div className="text-xs text-[var(--color-text-muted)] font-medium mb-1">Демо баланс</div>
            <div className="text-2xl font-bold">${balance.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</div>
          </div>
          
          <nav className="flex flex-col gap-2">
            {navItems.map((item) => {
              const isActive = location.pathname === item.path;
              const Icon = item.icon;
              return (
                <Link
                  key={item.path}
                  to={item.path}
                  className={`flex items-center gap-3 px-4 py-3 rounded-xl font-medium transition-colors ${
                    isActive 
                      ? 'bg-[var(--color-brand-blue)] text-white shadow-md shadow-blue-500/20' 
                      : 'text-[var(--color-text-muted)] hover:bg-gray-100 hover:text-[var(--color-text-dark)]'
                  }`}
                >
                  <Icon size={18} />
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </div>
        
        <div className="mt-auto p-6">
          <button
            type="button"
            onClick={() => {
              dispatch(logout());
              navigate('/auth', { replace: true });
            }}
            className="w-full flex items-center gap-3 px-4 py-3 rounded-xl font-medium text-[var(--color-text-muted)] hover:bg-gray-100 transition-colors"
          >
            <LogOut size={18} />
            Выход
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 flex flex-col h-screen overflow-hidden">
        <header className="h-16 bg-white border-b border-[var(--color-border)] flex items-center justify-between px-8 shrink-0">
          <h1 className="text-xl font-bold">
            {navItems.find(i => i.path === location.pathname)?.label || 'Личный кабинет'}
          </h1>
          <div className="flex items-center gap-4">
            <Link
              to="/dashboard/profile"
              className="flex items-center gap-3 px-2 py-1 rounded-xl hover:bg-[#F8F9FA] transition-colors"
              title="Открыть личный кабинет"
            >
              {userEmail ? (
                <div className="text-xs text-[var(--color-text-muted)] hidden md:block">{userEmail}</div>
              ) : null}
              <div className="w-8 h-8 rounded-full bg-blue-100 text-[var(--color-brand-blue)] flex items-center justify-center font-bold">
                {userInitial}
              </div>
            </Link>
          </div>
        </header>
        
        <div
          className={
            location.pathname === '/dashboard/trade'
              ? 'flex-1 overflow-y-auto overflow-x-hidden p-4 flex flex-col min-h-0'
              : location.pathname === '/dashboard/support'
                ? 'flex-1 overflow-hidden p-4 md:p-6 flex flex-col min-h-0'
              : location.pathname === '/dashboard/history' ||
                  location.pathname === '/dashboard/news'
                ? 'flex-1 overflow-auto p-4 md:p-6'
                : 'flex-1 overflow-auto p-8'
          }
        >
          <div
            className={
              location.pathname === '/dashboard/trade' ||
              location.pathname === '/dashboard/history' ||
              location.pathname === '/dashboard/news' ||
              location.pathname === '/dashboard/support' ||
              location.pathname === '/dashboard/profile'
                ? 'flex-1 min-h-0 w-full'
                : 'max-w-7xl mx-auto'
            }
          >
            <Outlet />
          </div>
        </div>
      </main>
    </div>
  );
}