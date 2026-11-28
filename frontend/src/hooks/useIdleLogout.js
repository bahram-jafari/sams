import { useEffect, useRef } from 'react';

const EVENTS = ['pointerdown', 'keydown', 'touchstart', 'scroll'];
export const IDLE_MS = 30 * 60 * 1000;

export function useIdleLogout(active, onIdle) {
  const timer = useRef(null);
  useEffect(() => {
    if (!active) return undefined;
    const reset = () => { clearTimeout(timer.current); timer.current = setTimeout(onIdle, IDLE_MS); };
    EVENTS.forEach((e) => window.addEventListener(e, reset, { passive: true }));
    reset();
    return () => { clearTimeout(timer.current); EVENTS.forEach((e) => window.removeEventListener(e, reset)); };
  }, [active, onIdle]);
}
