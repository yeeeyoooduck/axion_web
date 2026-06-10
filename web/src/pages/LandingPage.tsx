import { Link } from 'react-router-dom';
import { ArrowRight, CheckCircle2, BarChart3, Zap, Shield, Cpu } from 'lucide-react';
import { LiveBackgroundChart } from '../components/LiveBackgroundChart';
import { BotPerformanceStats } from '../components/BotPerformanceStats';
import { Calculator } from '../components/Calculator';
import { FaqSection } from '../components/FaqSection';

export function LandingPage() {
  return (
    <div className="bg-white">
      {/* Hero Section */}
      <section className="pt-12 pb-24">
        <div className="max-w-[1400px] mx-auto px-4">
          <div className="bg-[#F8F9FA] rounded-[3rem] p-8 md:p-16 lg:p-20 relative flex items-center min-h-[500px] lg:min-h-[600px] overflow-hidden">
            
            {/* Animated Background Chart Full Width */}
            <LiveBackgroundChart />
            
            {/* Fade overlays for text readability */}
            <div className="absolute inset-0 bg-gradient-to-r from-[#F8F9FA] via-[#F8F9FA]/95 to-transparent pointer-events-none z-0"></div>
            <div className="absolute inset-0 bg-gradient-to-t from-[#F8F9FA] via-transparent to-transparent pointer-events-none z-0"></div>

            {/* Content */}
            <div className="max-w-2xl relative z-10 w-full">
              <h1 className="text-6xl md:text-7xl lg:text-8xl font-black tracking-tight leading-none mb-8 text-[var(--color-text-dark)]">
                Торгуйте<br />вместе с<br />AXION
              </h1>
              <p className="text-xl text-[var(--color-text-muted)] mb-10 leading-relaxed max-w-lg font-medium">
                Доверьте торговлю искусственному интеллекту. Автоматический анализ рынка,
                прозрачная статистика и открытые торговые сигналы 24/7.
              </p>
              <div className="flex flex-wrap gap-4">
                <Link to="/dashboard" className="inline-flex bg-[var(--color-brand-green)] text-white px-10 py-6 rounded-2xl font-black text-2xl hover:scale-105 transition-transform shadow-2xl shadow-green-500/30 items-center justify-center gap-3 w-full sm:w-auto">
                  Открыть демо-счет <ArrowRight size={28} strokeWidth={3} />
                </Link>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Blue Banner Info */}
      <section id="features" className="py-16 bg-white">
        <div className="max-w-[1400px] mx-auto px-4">
          <div className="bg-[var(--color-brand-blue)] rounded-[3rem] p-12 md:p-16 lg:p-24 text-white grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-20 items-center relative overflow-hidden shadow-xl shadow-blue-500/10">
            {/* Soft background glow */}
            <div className="absolute right-0 top-0 w-96 h-96 bg-white/10 rounded-full blur-3xl translate-x-1/3 -translate-y-1/3 pointer-events-none"></div>
            
            <div className="lg:col-span-5 relative z-10">
              <h2 className="text-5xl md:text-6xl font-black mb-8 leading-none tracking-tight">AXION — это</h2>
              <p className="text-white/90 text-xl leading-relaxed max-w-lg font-medium">
                Инновационная торговая платформа, которая автоматически анализирует рыночные данные и совершает сделки на основе передовых алгоритмов искусственного интеллекта.
              </p>
            </div>
            
            <div className="lg:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-6 relative z-10">
              <div className="bg-white/10 backdrop-blur-md rounded-[2rem] p-8 border border-white/10 shadow-lg hover:bg-white/15 transition-all duration-300 flex flex-col min-h-[240px]">
                <div className="mb-auto">
                  <BarChart3 className="text-white/80" size={36} strokeWidth={2} />
                </div>
                <div>
                  <h3 className="font-black text-3xl leading-tight">анализ<br />рыночных<br />данных</h3>
                </div>
              </div>
              <div className="bg-white/10 backdrop-blur-md rounded-[2rem] p-8 border border-white/10 shadow-lg hover:bg-white/15 transition-all duration-300 flex flex-col min-h-[240px]">
                <div className="mb-auto">
                  <Zap className="text-white/80" size={36} strokeWidth={2} />
                </div>
                <div>
                  <h3 className="font-black text-3xl leading-tight">открытие и<br />закрытие сделок</h3>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <BotPerformanceStats />

      {/* Calculator Section */}
      <Calculator />

      {/* Advantages Section */}
      <section id="advantages" className="py-24 bg-white">
        <div className="max-w-7xl mx-auto px-4">
          <div className="text-center mb-16">
            <h2 className="text-4xl font-black mb-4">Преимущества AXION</h2>
          </div>
          
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            <div className="bg-[#F8F9FA] p-8 md:p-10 rounded-[2.5rem] hover:shadow-lg transition-shadow flex flex-col items-center text-center">
              <Shield className="text-[var(--color-brand-green)] mb-6" size={48} strokeWidth={1.5} />
              <h3 className="text-2xl font-black mb-4">Только демо-валюта</h3>
              <p className="text-[var(--color-text-muted)] leading-relaxed">
                Реальные деньги не принимаются и не выводятся. На счёте — виртуальные USDT для
                экспериментов без финансового риска для вас.
              </p>
            </div>
            <div className="bg-[#F8F9FA] p-8 md:p-10 rounded-[2.5rem] hover:shadow-lg transition-shadow flex flex-col items-center text-center">
              <Cpu className="text-[var(--color-brand-blue)] mb-6" size={48} strokeWidth={1.5} />
              <h3 className="text-2xl font-black mb-4">Автоматизация процессов</h3>
              <p className="text-[var(--color-text-muted)] leading-relaxed">
                Полностью автоматический процесс. Не требуются знания в области торговли, инвестиций, опыт или время.
              </p>
            </div>
            <div className="bg-[#F8F9FA] p-8 md:p-10 rounded-[2.5rem] hover:shadow-lg transition-shadow flex flex-col items-center text-center">
              <CheckCircle2 className="text-[var(--color-brand-green)] mb-6" size={48} strokeWidth={1.5} />
              <h3 className="text-2xl font-black mb-4">Без обязательств</h3>
              <p className="text-[var(--color-text-muted)] leading-relaxed">
                Мы не заставляем следовать прогнозам — вы сами решаете, открывать ли демо-сделку.
                Алгоритм при желании можно интегрировать в любую торговую платформу.
              </p>
            </div>
          </div>
        </div>
      </section>
      
      {/* FAQ Section */}
      <FaqSection />
      
      {/* Call to action */}
      <section className="py-24 bg-[#F8F9FA] border-t border-[var(--color-border)] text-center">
        <div className="max-w-3xl mx-auto px-4">
          <h2 className="text-4xl font-black mb-8">Готовы протестировать?</h2>
          <p className="text-xl text-[var(--color-text-muted)] mb-10">
            Зарегистрируйтесь и получите виртуальные $10,000 на демо-счёт — попробуйте сигналы и
            автоторговлю в исследовательских целях, без реальных вложений.
          </p>
          <Link to="/dashboard" className="inline-block bg-[var(--color-brand-blue)] text-white px-10 py-5 rounded-2xl font-bold text-lg hover:scale-105 transition-transform shadow-lg shadow-blue-500/20">
            Перейти в Личный Кабинет
          </Link>
        </div>
      </section>
    </div>
  );
}