import { cn } from '@/lib/utils';

export function Skeleton({ className = '' }: { className?: string }) {
  return <div className={cn('skeleton', className)} aria-hidden="true" />;
}

/**
 * Full-page route fallback shaped like the app shell (top bar + content
 * grid) instead of a centered spinner, so the layout doesn't jump when
 * the real screen mounts.
 */
export function PageSkeleton({ label = 'Loading' }: { label?: string }) {
  return (
    <section
      role="status"
      aria-live="polite"
      aria-label={label}
      className="min-h-screen bg-background px-4 py-4 lg:px-6"
    >
      <div className="mx-auto flex w-full max-w-[1600px] flex-col gap-5">
        <div className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Skeleton className="h-10 w-10 rounded-2xl" />
            <div className="flex flex-col gap-2">
              <Skeleton className="h-2.5 w-24" />
              <Skeleton className="h-4 w-56" />
            </div>
          </div>
          <div className="hidden items-center gap-2 md:flex">
            <Skeleton className="h-9 w-9 rounded-full" />
            <Skeleton className="h-9 w-9 rounded-full" />
            <Skeleton className="h-9 w-24 rounded-full" />
          </div>
        </div>
        <div className="grid gap-5 lg:grid-cols-3">
          <Skeleton className="h-64 rounded-3xl lg:col-span-2" />
          <Skeleton className="h-64 rounded-3xl" />
          <Skeleton className="h-44 rounded-3xl" />
          <Skeleton className="h-44 rounded-3xl" />
          <Skeleton className="h-44 rounded-3xl" />
        </div>
      </div>
    </section>
  );
}
