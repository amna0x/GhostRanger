import { cn } from '@/lib/utils';

interface LumaSpinProps {
  className?: string;
  size?: number;
  label?: string;
}

export function LumaSpin({ className, size = 65, label }: LumaSpinProps) {
  return (
    <div
      role="status"
      aria-label={label ?? 'Loading'}
      className={cn('relative inline-block', className)}
      style={{ width: size, height: size }}
    >
      <span className="luma-spin-span luma-spin-anim" />
      <span className="luma-spin-span luma-spin-anim luma-spin-delay" />
      {label && <span className="sr-only">{label}</span>}
    </div>
  );
}

export const Component = LumaSpin;
