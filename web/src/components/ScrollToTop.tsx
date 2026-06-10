import { useState, useEffect } from 'react';
import { ArrowUp } from 'lucide-react';

export function ScrollToTop() {
  const [isVisible, setIsVisible] = useState(false);

  useEffect(() => {
    const toggleVisibility = () => {
      if (window.scrollY > 300) {
        setIsVisible(true);
      } else {
        setIsVisible(false);
      }
    };

    window.addEventListener('scroll', toggleVisibility);
    return () => window.removeEventListener('scroll', toggleVisibility);
  }, []);

  const scrollToTop = () => {
    window.scrollTo({
      top: 0,
      behavior: 'smooth',
    });
  };

  if (!isVisible) {
    return null;
  }

  return (
    <button
      onClick={scrollToTop}
      className="fixed bottom-8 right-8 z-50 p-4 bg-white text-[var(--color-text-dark)] border-2 border-[var(--color-border)] rounded-2xl shadow-xl hover:bg-gray-50 hover:border-gray-300 transition-all hover:-translate-y-2 flex items-center justify-center"
      aria-label="Наверх"
    >
      <ArrowUp size={28} strokeWidth={2.5} />
    </button>
  );
}