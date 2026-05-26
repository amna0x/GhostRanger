'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Moon, Sun } from 'lucide-react';
import { cn } from '@/lib/utils';
import { useTheme } from '@/context/ThemeContext';

export interface CurtainThemeToggleProps {
  className?: string;
  /** Curtain animation duration in ms. Default: 550 */
  duration?: number;
}

type CurtainPhase = 'idle' | 'falling' | 'rising';

const EASING = 'cubic-bezier(0.76, 0, 0.24, 1)';

function readBackground() {
  if (typeof document === 'undefined') return '#0e0e0e';
  const raw = getComputedStyle(document.documentElement)
    .getPropertyValue('--background')
    .trim();
  if (!raw) return '#0e0e0e';
  // Tokens are stored as bare HSL channels ("0 0% 6%").
  return /^\d/.test(raw) ? `hsl(${raw})` : raw;
}

/**
 * Curtain reveal theme toggle. Drives the existing data-theme ThemeContext
 * (NOT the Tailwind `dark` class) so it stays palette-aware. The curtain is
 * read live from the active `--background` token, so it works for every
 * palette without per-theme constants. Pure overlay — no layout impact.
 */
export function ThemeToggle({ className, duration = 470 }: CurtainThemeToggleProps) {
  const { theme, toggleTheme } = useTheme();
  const [phase, setPhase] = useState<CurtainPhase>('idle');
  const curtainColorRef = useRef<string>('');

  // Keep the overlay element mounted for the whole transition.
  const toggle = useCallback(() => {
    if (phase !== 'idle') return;
    // Fall using the CURRENT background so the drop is seamless.
    curtainColorRef.current = readBackground();
    setPhase('falling');

    window.setTimeout(() => {
      toggleTheme();
      // After the swap, repaint the curtain with the NEW background and rise.
      window.requestAnimationFrame(() => {
        curtainColorRef.current = readBackground();
        setPhase('rising');
        window.setTimeout(() => setPhase('idle'), duration + 60);
      });
    }, duration);
  }, [phase, toggleTheme, duration]);

  // Safety: never get stuck mid-animation.
  useEffect(() => {
    if (phase === 'idle') return;
    const id = window.setTimeout(() => setPhase('idle'), duration * 2 + 400);
    return () => window.clearTimeout(id);
  }, [phase, duration]);

  const isDark = theme === 'dark';

  // Portal the curtain to <body> so it escapes the navbar's transformed +
  // backdrop-filtered ancestor (which would otherwise clip a fixed child to
  // the bar). This makes it cover the whole viewport.
  const curtain =
    typeof document !== 'undefined'
      ? createPortal(
          <div
            aria-hidden="true"
            style={{
              position: 'fixed',
              inset: 0,
              background: curtainColorRef.current,
              transformOrigin: 'top',
              transform: phase === 'falling' ? 'scaleY(1)' : 'scaleY(0)',
              transition: phase !== 'idle' ? `transform ${duration}ms ${EASING}` : 'none',
              zIndex: 9997,
              pointerEvents: 'none',
            }}
          />,
          document.body,
        )
      : null;

  return (
    <>
      {curtain}
      <button
        type="button"
        onClick={toggle}
        aria-label={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
        aria-pressed={isDark}
        className={cn(
          'relative flex h-8 w-8 items-center justify-center overflow-hidden rounded-full text-foreground transition-transform duration-200 ease-[cubic-bezier(0.34,1.56,0.64,1)] hover:scale-110 active:scale-95',
          className,
        )}
      >
        <Sun
          className={cn(
            'absolute h-5 w-5 transition-all duration-300 ease-[cubic-bezier(0.34,1.56,0.64,1)]',
            theme === 'light'
              ? 'translate-y-0 scale-100 opacity-100'
              : 'translate-y-5 scale-50 opacity-0',
          )}
        />
        <Moon
          className={cn(
            'absolute h-5 w-5 transition-all duration-300 ease-[cubic-bezier(0.34,1.56,0.64,1)]',
            theme === 'dark'
              ? 'translate-y-0 scale-100 opacity-100'
              : 'translate-y-5 scale-50 opacity-0',
          )}
        />
      </button>
    </>
  );
}
