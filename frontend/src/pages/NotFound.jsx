import { useNavigate } from 'react-router-dom';

export function NotFound() {
  const navigate = useNavigate();

  return (
    <main className="relative grid min-h-[100dvh] place-items-center bg-background px-6 text-foreground">
      <div className="relative w-full max-w-xl text-center">
        <p className="font-mono text-xs uppercase tracking-[0.4em] text-muted-foreground">
          Error 404
        </p>
        <h1 className="font-display mt-5 text-6xl text-foreground sm:text-7xl">
          This page left no trace
        </h1>
        <p className="mx-auto mt-5 max-w-md text-sm leading-7 text-muted-foreground">
          The route you requested is not monitored. It may have been moved, or
          the link was mistyped. Nothing was logged against your session.
        </p>
        <div className="mt-9 flex flex-wrap items-center justify-center gap-3">
          <button type="button" className="primary-button" onClick={() => navigate('/')}>
            Back to start
          </button>
          <button
            type="button"
            className="secondary-button"
            onClick={() => navigate(-1)}
          >
            Previous page
          </button>
        </div>
      </div>
    </main>
  );
}
