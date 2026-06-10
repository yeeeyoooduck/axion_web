import { Link } from 'react-router-dom';

export function Footer() {
  return (
    <footer className="bg-white border-t border-[var(--color-border)] pt-16 pb-8 mt-auto">
      <div className="max-w-7xl mx-auto px-4">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-12 mb-12">
          <div className="md:col-span-2">
            <Link to="/" className="text-4xl font-black tracking-tighter mb-4 block">AXION</Link>
            <p className="text-[var(--color-text-muted)] leading-relaxed max-w-sm">
              Умный трейдинг на базе алгоритмов машинного обучения. Открытые торговые сигналы и прозрачная аналитика.
            </p>
          </div>
          <div>
            <h4 className="font-bold text-lg mb-4">Платформа</h4>
            <ul className="space-y-3 text-[var(--color-text-muted)] font-medium">
              <li><a href="#features" className="hover:text-[var(--color-brand-blue)] transition-colors">Функции</a></li>
              <li><a href="#stats" className="hover:text-[var(--color-brand-blue)] transition-colors">Показатели</a></li>
              <li><a href="#calculator" className="hover:text-[var(--color-brand-blue)] transition-colors">Калькулятор</a></li>
              <li><a href="#advantages" className="hover:text-[var(--color-brand-blue)] transition-colors">Преимущества</a></li>
              <li><a href="#faq" className="hover:text-[var(--color-brand-blue)] transition-colors">Вопрос-ответ</a></li>
            </ul>
          </div>
          <div>
            <h4 className="font-bold text-lg mb-4">Личный кабинет</h4>
            <ul className="space-y-3 text-[var(--color-text-muted)] font-medium">
              <li><Link to="/dashboard" className="hover:text-[var(--color-brand-blue)] transition-colors">Обзор</Link></li>
              <li><Link to="/dashboard/trade" className="hover:text-[var(--color-brand-blue)] transition-colors">Торговля</Link></li>
              <li><Link to="/dashboard/history" className="hover:text-[var(--color-brand-blue)] transition-colors">История сделок</Link></li>
            </ul>
          </div>
        </div>
        
        <div className="bg-[#F8F9FA] p-8 rounded-3xl mb-8 border border-[var(--color-border)]">
          <h4 className="font-bold mb-2 text-gray-800">Отказ от ответственности</h4>
          <p className="text-sm text-[var(--color-text-muted)] leading-relaxed">
            Данный веб-сайт и любые предоставляемые на нем материалы (включая торговые сигналы, аналитику, статистику и предсказания искусственного интеллекта) носят исключительно информационный и образовательный характер и <strong>не являются финансовой рекомендацией</strong>, призывом к действию или инвестиционным советом. Торговля криптовалютами и другими финансовыми инструментами сопряжена с высоким риском потери капитала. Прошлые результаты работы алгоритма не гарантируют аналогичной доходности в будущем. Вы принимаете решения исключительно самостоятельно и под свою ответственность.
          </p>
        </div>
        
        <div className="flex flex-col md:flex-row justify-between items-center gap-4 text-sm font-medium text-[var(--color-text-muted)]">
          <div>
            &copy; {new Date().getFullYear()} Axion Trading Bot. Все права защищены.
          </div>
          <div className="flex flex-wrap justify-center gap-4 md:gap-8">
            <Link to="/privacy-policy" className="hover:text-[var(--color-brand-blue)] transition-colors">Политика конфиденциальности</Link>
            <Link to="/user-agreement" className="hover:text-[var(--color-brand-blue)] transition-colors">Пользовательское соглашение</Link>
            <Link to="/risk-warning" className="hover:text-[var(--color-brand-blue)] transition-colors">Уведомление о рисках</Link>
          </div>
        </div>
      </div>
    </footer>
  );
}