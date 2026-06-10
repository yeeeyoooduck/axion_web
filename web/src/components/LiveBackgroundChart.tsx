import { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';

const INITIAL_CANDLES = [
  { o: 40, c: 55, h: 60, l: 35 },
  { o: 55, c: 70, h: 75, l: 50 },
  { o: 70, c: 80, h: 85, l: 65 },
  { o: 80, c: 65, h: 85, l: 60 },
  { o: 65, c: 50, h: 70, l: 45 },
  { o: 50, c: 40, h: 55, l: 35 },
  { o: 40, c: 55, h: 60, l: 35 },
  { o: 55, c: 65, h: 70, l: 50 },
  { o: 65, c: 80, h: 90, l: 60 },
  { o: 80, c: 70, h: 85, l: 65 },
  { o: 70, c: 60, h: 75, l: 55 },
  { o: 60, c: 75, h: 80, l: 55 },
  { o: 75, c: 90, h: 95, l: 70 },
  { o: 90, c: 80, h: 95, l: 75 },
  { o: 80, c: 85, h: 90, l: 75 },
];

export function LiveBackgroundChart() {
  const [candles, setCandles] = useState(
    INITIAL_CANDLES.map((c, i) => ({ ...c, id: i }))
  );

  useEffect(() => {
    let tickId = INITIAL_CANDLES.length;
    let ticks = 0;
    
    const updateChart = () => {
      ticks++;
      setCandles(prev => {
        const next = [...prev];
        const lastIndex = next.length - 1;
        const lastCandle = { ...next[lastIndex] };

        const isNew = ticks % 12 === 0;

        if (isNew) {
          const newOpen = lastCandle.c;
          let newClose = newOpen + (Math.random() - 0.5) * 20;
          
          if (newClose > 95) newClose -= 15;
          if (newClose < 5) newClose += 15;

          next.push({
            id: tickId++,
            o: newOpen,
            c: newClose,
            h: Math.max(newOpen, newClose) + Math.random() * 5,
            l: Math.min(newOpen, newClose) - Math.random() * 5,
          });
          
          if (next.length > 15) {
            next.shift();
          }
        } else {
          lastCandle.c += (Math.random() - 0.5) * 12;
          
          if (lastCandle.c > 95) lastCandle.c -= 8;
          if (lastCandle.c < 5) lastCandle.c += 8;
          
          lastCandle.h = Math.max(lastCandle.h, lastCandle.c);
          lastCandle.l = Math.min(lastCandle.l, lastCandle.c);
          
          next[lastIndex] = lastCandle;
        }

        return next;
      });
    };

    updateChart();
    const interval = setInterval(updateChart, 5000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="absolute inset-0 flex items-end gap-3 md:gap-6 px-4 opacity-100 pointer-events-none z-0 overflow-hidden">
      <AnimatePresence initial={false}>
        {candles.map((c) => {
          const isUp = c.c >= c.o;
          const bodyBottom = Math.min(c.o, c.c);
          const bodyHeight = Math.max(Math.abs(c.c - c.o), 0.5);
          const wickBottom = c.l;
          const wickHeight = Math.max(c.h - c.l, bodyHeight);
          
          return (
            <motion.div 
              key={c.id} 
              layout
              initial={{ opacity: 0, x: 100, scale: 0.9 }}
              animate={{ opacity: 1, x: 0, scale: 1 }}
              exit={{ opacity: 0, x: -100, scale: 0.9 }}
              transition={{ 
                layout: { type: "tween", duration: 1.2, ease: "easeInOut" },
                opacity: { duration: 1.2 }
              }}
              className="flex-1 relative h-[90%] flex justify-center shrink-0 min-w-[24px]"
            >
              {/* Wick */}
              <motion.div 
                layout
                className="absolute w-[3px] bg-gray-400"
                animate={{ bottom: `${wickBottom}%`, height: `${wickHeight}%` }}
                transition={{ type: "tween", duration: 1.5, ease: "easeInOut" }}
              ></motion.div>
              {/* Body */}
              <motion.div 
                layout
                className={`absolute w-full max-w-[24px] md:max-w-[40px] rounded-md shadow-sm ${isUp ? 'bg-[var(--color-brand-green)]' : 'bg-red-400'}`}
                animate={{ 
                  bottom: `${bodyBottom}%`, 
                  height: `${bodyHeight}%`
                }}
                transition={{ type: "tween", duration: 1.5, ease: "easeInOut", backgroundColor: { duration: 0.5 } }}
              ></motion.div>
            </motion.div>
          );
        })}
      </AnimatePresence>
    </div>
  );
}