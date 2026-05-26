import { useEffect, useState } from 'react';

export function useScrolled(threshold = 24) {
    const [scrolled, setScrolled] = useState(false);
    useEffect(() => {
        let frame = 0;
        const check = () => {
            const y = window.scrollY || document.documentElement.scrollTop || 0;
            setScrolled(y > threshold);
        };
        const onScroll = () => {
            cancelAnimationFrame(frame);
            frame = requestAnimationFrame(check);
        };
        check();
        window.addEventListener('scroll', onScroll, { passive: true });
        return () => {
            cancelAnimationFrame(frame);
            window.removeEventListener('scroll', onScroll);
        };
    }, [threshold]);
    return scrolled;
}
