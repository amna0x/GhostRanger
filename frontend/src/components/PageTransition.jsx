import { useEffect, useRef } from 'react';
import { useLocation } from 'react-router-dom';
import { gsap } from 'gsap';

export function PageTransition({ children }) {
  const location = useLocation();
  const scopeRef = useRef(null);

  useEffect(() => {
    const reduceMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        scopeRef.current,
        { autoAlpha: reduceMotion ? 1 : 0, y: reduceMotion ? 0 : 8 },
        { autoAlpha: 1, y: 0, duration: reduceMotion ? 0 : 0.28, ease: 'power2.out', clearProps: 'all' },
      );
    }, scopeRef);
    return () => ctx.revert();
  }, [location.pathname, location.search]);

  return (
    <div ref={scopeRef} className="min-h-screen">
      {children}
    </div>
  );
}
