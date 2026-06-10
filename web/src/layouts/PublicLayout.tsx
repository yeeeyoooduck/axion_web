import { Outlet, Link } from 'react-router-dom';
import { ScrollToTop } from '../components/ScrollToTop';
import { Footer } from '../components/Footer';

export function PublicLayout() {
  return (
    <div className="min-h-screen flex flex-col bg-white">
      <header className="sticky top-0 z-50 bg-white/80 backdrop-blur-md border-b border-[var(--color-border)]">
        <div className="max-w-7xl mx-auto px-4 h-24 flex items-center justify-between">
          <Link to="/" className="text-4xl md:text-5xl font-black tracking-tighter">AXION</Link>
          <nav className="hidden md:flex gap-8 text-sm font-medium">
            <a href="#features" className="hover:text-[var(--color-brand-blue)] transition-colors">Функции</a>
            <a href="#stats" className="hover:text-[var(--color-brand-blue)] transition-colors">Показатели</a>
            <a href="#calculator" className="hover:text-[var(--color-brand-blue)] transition-colors">Калькулятор</a>
            <a href="#advantages" className="hover:text-[var(--color-brand-blue)] transition-colors">Преимущества</a>
            <a href="#faq" className="hover:text-[var(--color-brand-blue)] transition-colors">Вопрос-ответ</a>
          </nav>
          <Link 
            to="/auth" 
            className="bg-[#F8F9FA] text-[var(--color-text-dark)] hover:bg-gray-200 px-6 py-3 rounded-xl text-base font-bold transition-colors border border-[var(--color-border)] shadow-sm"
          >
            Войти в кабинет
          </Link>
        </div>
      </header>
      <main className="flex-1">
        <Outlet />
      </main>
      <Footer />
      <ScrollToTop />
    </div>
  );
}