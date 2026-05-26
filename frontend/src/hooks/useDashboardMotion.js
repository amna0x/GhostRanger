import { useLayoutEffect } from 'react';

export function useDashboardMotion(scopeRef, deps = []) {
  useLayoutEffect(() => {
    const scope = scopeRef.current;
    if (!scope || typeof IntersectionObserver === 'undefined') return undefined;

    const cards = scope.querySelectorAll('[data-dashboard-card]');
    if (!cards.length) return undefined;

    cards.forEach((card) => {
      card.style.opacity = card.style.opacity || '0';
      card.style.transform = card.style.transform || 'translateY(16px)';
      card.style.transition = 'opacity 600ms ease, transform 600ms ease';
    });

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.style.opacity = '1';
            entry.target.style.transform = 'translateY(0)';
            observer.unobserve(entry.target);
          }
        });
      },
      { rootMargin: '0px 0px -10% 0px', threshold: 0.05 },
    );

    cards.forEach((card) => observer.observe(card));
    return () => observer.disconnect();
  }, deps);
}
