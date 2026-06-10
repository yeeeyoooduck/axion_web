import { useState } from 'react';
import { ChevronDown, Send } from 'lucide-react';

const faqData = [
  {
    question: 'Как начать работу с AXION?',
    answer:
      'Зарегистрируйтесь в личном кабинете — вам сразу откроется демо-счёт с виртуальными $10,000. Это тестовые USDT: пополнить или вывести реальные средства на платформе нельзя. Вы можете смотреть сигналы, открывать демо-сделки вручную или включить автоторговлю на виртуальном балансе.',
  },
  {
    question: 'Какие стратегии использует алгоритм?',
    answer:
      'Гибридная модель: правила на EMA/RSI, фильтр старшего таймфрейма и при наличии весов — прогноз LSTM. Итоговый сигнал и его объяснение видны в кабинете; следовать им или нет — ваше решение.',
  },
  {
    question: 'Можно ли внести или вывести реальные деньги?',
    answer:
      'Нет. AXION создан в исследовательских целях для оценки алгоритмов. На сайте только демо-валюта. Интеграция логики в реальную торговую платформу возможна отдельно — это не часть текущего прототипа.',
  },
  {
    question: 'Есть ли риски для меня как пользователя?',
    answer:
      'Финансового риска от внесения средств нет — реальных денег на платформе нет. Торговля на реальных рынках в целом рискованна; наш демо-режим лишь показывает, как могли бы вести себя сигналы на истории. Статистика на лендинге считается по прошлым сигналам и не гарантирует будущий результат.',
  },
];

export function FaqSection() {
  const [openIndex, setOpenIndex] = useState<number | null>(0);
  const [isSubmitted, setIsSubmitted] = useState(false);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitted(true);
    setTimeout(() => setIsSubmitted(false), 3000);
  };

  return (
    <section id="faq" className="py-24 bg-white">
      <div className="max-w-[1400px] mx-auto px-4">
        <div className="text-center mb-16">
          <h2 className="text-4xl md:text-5xl font-black mb-4">Вопрос-ответ</h2>
          <p className="text-[var(--color-text-muted)] text-xl max-w-2xl mx-auto">
            Ответы о демо-режиме, сигналах и исследовательском характере платформы.
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-16 items-start">
          <div className="lg:col-span-7 space-y-4">
            {faqData.map((item, index) => (
              <div
                key={index}
                className={`border border-[var(--color-border)] rounded-2xl overflow-hidden transition-all duration-300 ${
                  openIndex === index ? 'bg-[#F8F9FA] shadow-md' : 'bg-white hover:bg-gray-50'
                }`}
              >
                <button
                  type="button"
                  className="w-full px-6 py-5 flex items-center justify-between text-left focus:outline-none"
                  onClick={() => setOpenIndex(openIndex === index ? null : index)}
                >
                  <span className="font-bold text-lg pr-4">{item.question}</span>
                  <ChevronDown
                    className={`shrink-0 transition-transform duration-300 text-[var(--color-brand-blue)] ${
                      openIndex === index ? 'rotate-180' : ''
                    }`}
                    size={24}
                  />
                </button>
                <div
                  className={`overflow-hidden transition-all duration-300 ${
                    openIndex === index ? 'max-h-96 opacity-100' : 'max-h-0 opacity-0'
                  }`}
                >
                  <p className="px-6 pb-6 text-[var(--color-text-muted)] leading-relaxed">
                    {item.answer}
                  </p>
                </div>
              </div>
            ))}
          </div>

          <div className="lg:col-span-5">
            <div className="bg-[#F8F9FA] rounded-[3rem] p-8 md:p-10 border border-[var(--color-border)] shadow-sm relative overflow-hidden">
              <div className="absolute top-0 right-0 w-40 h-40 bg-green-100 rounded-full blur-3xl -mr-16 -mt-16 pointer-events-none" />

              <div className="relative z-10">
                <h3 className="text-3xl font-black mb-2">Остались вопросы?</h3>
                <p className="text-[var(--color-text-muted)] mb-8 font-medium">
                  Напишите нам — ответим в разделе «Поддержка» в личном кабинете.
                </p>

                {isSubmitted ? (
                  <div className="bg-white rounded-2xl p-8 text-center border border-green-200 shadow-sm">
                    <div className="w-16 h-16 bg-green-100 text-[var(--color-brand-green)] rounded-full flex items-center justify-center mx-auto mb-4">
                      <Send size={28} />
                    </div>
                    <h4 className="text-xl font-bold mb-2">Вопрос отправлен!</h4>
                    <p className="text-[var(--color-text-muted)]">Спасибо за обращение.</p>
                  </div>
                ) : (
                  <form onSubmit={handleSubmit} className="space-y-5">
                    <div>
                      <input
                        type="text"
                        required
                        placeholder="Ваше имя"
                        className="w-full bg-white border border-[var(--color-border)] rounded-xl py-3 px-4 outline-none focus:border-[var(--color-brand-green)] focus:ring-1 focus:ring-[var(--color-brand-green)] transition-all font-medium"
                      />
                    </div>
                    <div>
                      <input
                        type="text"
                        placeholder="Telegram или Email"
                        required
                        className="w-full bg-white border border-[var(--color-border)] rounded-xl py-3 px-4 outline-none focus:border-[var(--color-brand-green)] focus:ring-1 focus:ring-[var(--color-brand-green)] transition-all font-medium"
                      />
                    </div>
                    <div>
                      <textarea
                        rows={4}
                        required
                        placeholder="Опишите ваш вопрос..."
                        className="w-full bg-white border border-[var(--color-border)] rounded-xl py-3 px-4 outline-none focus:border-[var(--color-brand-green)] focus:ring-1 focus:ring-[var(--color-brand-green)] transition-all resize-none font-medium"
                      />
                    </div>
                    <button
                      type="submit"
                      className="w-full bg-[var(--color-text-dark)] hover:bg-black text-white py-4 rounded-xl font-bold text-lg transition-all shadow-lg flex items-center justify-center gap-2 hover:-translate-y-1"
                    >
                      Отправить вопрос
                    </button>
                    <p className="text-xs text-center text-gray-400 mt-4">
                      Нажимая кнопку, вы даёте согласие на обработку персональных данных.
                    </p>
                  </form>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
