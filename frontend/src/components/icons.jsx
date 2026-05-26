// Inline SVG icons — no icon-lib dependency, keeps bundle tiny.

const I = ({ children, className = 'w-4 h-4', stroke = 2 }) => (
  <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth={stroke} strokeLinecap="round" strokeLinejoin="round">
    {children}
  </svg>
);

export const Ghost = (p) => (
  <I {...p}><path d="M9 10h.01M15 10h.01M12 2a8 8 0 0 0-8 8v12l3-3 3 3 2-3 2 3 3-3 3 3V10a8 8 0 0 0-8-8z"/></I>
);

export const Shield = (p) => (
  <I {...p}><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></I>
);

export const Alert = (p) => (
  <I {...p}><path d="M12 9v4M12 17h.01M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/></I>
);

export const Bolt = (p) => (
  <I {...p}><path d="M13 2 3 14h9l-1 8 10-12h-9z"/></I>
);

export const Activity = (p) => (
  <I {...p}><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></I>
);

export const Clock = (p) => (
  <I {...p}><circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/></I>
);

export const Pulse = (p) => (
  <I {...p}><path d="M22 12h-3l-2.2 5L12 7l-3 10-2-5H2"/></I>
);

export const Radar = (p) => (
  <I {...p}><path d="M12 12 19 5"/><path d="M20 12a8 8 0 1 1-8-8"/><path d="M12 12a3 3 0 1 0 3 3"/></I>
);

export const TrendDown = (p) => (
  <I {...p}><path d="m22 17-8.5-8.5-5 5L2 7"/><path d="M16 8h6v6"/></I>
);

export const Stack = (p) => (
  <I {...p}><path d="m12 3 9 4.5-9 4.5-9-4.5L12 3Z"/><path d="m3 12 9 4.5 9-4.5"/><path d="m3 16.5 9 4.5 9-4.5"/></I>
);

export const Grid = (p) => (
  <I {...p}><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/></I>
);

export const Pause = (p) => (
  <I {...p}><path d="M10 4H6v16h4z"/><path d="M18 4h-4v16h4z"/></I>
);

export const Bot = (p) => (
  <I {...p}><rect x="3" y="8" width="18" height="12" rx="2"/><path d="M12 2v4"/><circle cx="8.5" cy="14" r="1.5"/><circle cx="15.5" cy="14" r="1.5"/></I>
);

export const Filter = (p) => (
  <I {...p}><path d="M3 4h18l-7 9v6l-4 2v-8z"/></I>
);

export const Cpu = (p) => (
  <I {...p}><rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/></I>
);

export const Map = (p) => (
  <I {...p}><path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2z"/><path d="M9 4v14M15 6v14"/></I>
);

export const Users = (p) => (
  <I {...p}><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></I>
);

export const ChevronLeft = (p) => (
  <I {...p}><polyline points="15 18 9 12 15 6"/></I>
);

export const ChevronRight = (p) => (
  <I {...p}><polyline points="9 18 15 12 9 6"/></I>
);

export const Search = (p) => (
  <I {...p}><circle cx="11" cy="11" r="8"/><path d="m21 21-4.35-4.35"/></I>
);

export const Network = (p) => (
  <I {...p}><rect x="9" y="2" width="6" height="6" rx="1"/><rect x="2" y="16" width="6" height="6" rx="1"/><rect x="16" y="16" width="6" height="6" rx="1"/><path d="M5 16v-2a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v2M12 8v4"/></I>
);

export const Terminal = (p) => (
  <I {...p}><polyline points="4 17 10 11 4 5"/><line x1="12" x2="20" y1="19" y2="19"/></I>
);

export const X = (p) => (
  <I {...p}><line x1="18" x2="6" y1="6" y2="18"/><line x1="6" x2="18" y1="6" y2="18"/></I>
);
