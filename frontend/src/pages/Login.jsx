import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { GlassSignInCard } from '@/components/ui/glass-sign-in-card';
import { BGPattern } from '@/components/ui/bg-pattern';
import { useAuth } from '../context/AuthContext.jsx';

export function LoginPage() {
    const [busy, setBusy] = useState(false);
    const navigate = useNavigate();
    const location = useLocation();
    const { signIn } = useAuth();

    const handleSubmit = async ({ email, password }) => {
        if (!email.trim() || !password.trim()) {
            return;
        }

        setBusy(true);
        try {
            signIn({ email, displayName: email.split('@')[0], intent: 'login' });
            navigate(location.state?.from || '/dashboard', { replace: true });
        } finally {
            setBusy(false);
        }
    };

    return (
        <div className="relative flex min-h-screen w-full items-center justify-center overflow-hidden bg-background p-8 text-foreground">
            <div aria-hidden className="pointer-events-none absolute inset-0 -z-10 overflow-hidden">
                <BGPattern
                    variant="grid"
                    mask="fade-edges"
                    size={44}
                    fill="hsl(var(--foreground) / 0.08)"
                    className="opacity-[0.65]"
                />
                <div className="absolute -top-40 -left-40 h-[28rem] w-[28rem] rounded-full bg-foreground/10 blur-[120px]" />
                <div className="absolute top-20 -right-32 h-[26rem] w-[26rem] rounded-full bg-foreground/8 blur-[120px]" />
                <div className="absolute -bottom-40 left-1/3 h-[24rem] w-[24rem] rounded-full bg-foreground/8 blur-[120px]" />
            </div>

            <div className="flex w-full flex-col items-center">
                <GlassSignInCard busy={busy} onSubmit={handleSubmit} />
                <p className="mt-6 text-center text-xs text-muted-foreground">
                    New here?{' '}
                    <Link to="/signup" className="font-medium text-primary underline-offset-4 hover:underline">
                        Create account
                    </Link>
                </p>
            </div>
        </div>
    );
}
