import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext.jsx';

function AuthFrame({ title, subtitle, children, footer }) {
    return (
        <div className="min-h-screen bg-background px-4 py-6 text-foreground">
            <div className="mx-auto flex min-h-[calc(100vh-3rem)] max-w-6xl flex-col overflow-hidden rounded-[2rem] border border-border/60 bg-background/25 shadow-[0_30px_80px_rgba(2,8,23,0.45)] backdrop-blur-2xl">
                <div className="flex items-center justify-between border-b border-border/60 px-5 py-4">
                    <Link to="/" className="text-sm uppercase tracking-[0.3em] text-muted-foreground">GhostRanger</Link>
                    <div className="rounded-full border border-border/60 bg-card/50 px-3 py-2 text-[11px] uppercase tracking-[0.28em] text-muted-foreground">Monochrome</div>
                </div>
                <div className="grid flex-1 gap-10 lg:grid-cols-[0.95fr_1.05fr]">
                    <div className="flex flex-col justify-between p-8 lg:p-12">
                        <div>
                            <p className="text-[11px] uppercase tracking-[0.35em] text-muted-foreground">Secure Access</p>
                            <h1 className="mt-4 font-display text-4xl text-foreground md:text-6xl">{title}</h1>
                            <p className="mt-6 max-w-xl text-sm leading-7 text-muted-foreground">{subtitle}</p>
                        </div>
                        <div className="mt-8 grid gap-3 text-sm text-muted-foreground sm:grid-cols-2">
                            <InfoCard label="Trust" value="Continuous scoring" />
                            <InfoCard label="Demo flow" value="Login, track, upload" />
                            <InfoCard label="UI mode" value="Monochrome + glass" />
                            <InfoCard label="Navigation" value="Landing → Dashboard" />
                        </div>
                    </div>
                    <div className="flex items-center justify-center border-t border-border/60 bg-background/20 p-6 lg:border-l lg:border-t-0 lg:p-10">
                        {children}
                    </div>
                </div>
            </div>
            <div className="mx-auto mt-4 max-w-6xl text-center text-xs text-muted-foreground">{footer}</div>
        </div>
    );
}

function InfoCard({ label, value }) {
    return (
        <div className="rounded-3xl border border-border/60 bg-card/60 p-4">
            <p className="text-[11px] uppercase tracking-[0.3em] text-muted-foreground">{label}</p>
            <p className="mt-2 font-medium text-foreground">{value}</p>
        </div>
    );
}

export function SignupPage() {
    const [displayName, setDisplayName] = useState('');
    const [email, setEmail] = useState('');
    const [password, setPassword] = useState('');
    const [error, setError] = useState('');
    const navigate = useNavigate();
    const location = useLocation();
    const { signIn } = useAuth();

    const handleSubmit = (event) => {
        event.preventDefault();
        setError('');

        if (!displayName.trim() || !email.trim() || !password.trim()) {
            setError('Enter name, email, and password to continue.');
            return;
        }

        signIn({ email, displayName, intent: 'signup' });
        navigate(location.state?.from || '/dashboard', { replace: true });
    };

    return (
        <AuthFrame
            title="Create your analyst session."
            subtitle="Sign up to unlock the dashboard path, batch log upload, and the live tracking demo in one clean flow."
            footer="Already have a session? Use the login page."
        >
            <form onSubmit={handleSubmit} className="w-full max-w-md rounded-[2rem] border border-border/60 bg-card/60 p-6 shadow-[0_18px_60px_rgba(2,8,23,0.35)]">
                <div>
                    <p className="text-[11px] uppercase tracking-[0.3em] text-muted-foreground">Sign up</p>
                    <h2 className="mt-2 font-display text-3xl text-foreground">Create account</h2>
                </div>
                <div className="mt-6 grid gap-4">
                    <Field label="Display name" value={displayName} onChange={setDisplayName} placeholder="Amna Analyst" />
                    <Field label="Email" value={email} onChange={setEmail} type="email" placeholder="analyst@ghostranger.local" />
                    <Field label="Password" value={password} onChange={setPassword} type="password" placeholder="Create a password" />
                    {error && <p className="rounded-2xl border border-border/70 bg-card/50 px-4 py-3 text-sm text-foreground">{error}</p>}
                    <button type="submit" className="primary-button w-full justify-center">Sign up</button>
                    <p className="text-center text-sm text-muted-foreground">
                        Existing account? <Link to="/login" className="text-foreground hover:underline">Login</Link>
                    </p>
                </div>
            </form>
        </AuthFrame>
    );
}

function Field({ label, value, onChange, type = 'text', placeholder }) {
    return (
        <label className="grid gap-2 text-sm">
            <span className="text-muted-foreground">{label}</span>
            <input
                value={value}
                onChange={(event) => onChange(event.target.value)}
                type={type}
                placeholder={placeholder}
                className="rounded-2xl border border-border/60 bg-background/20 px-4 py-3 text-foreground outline-none transition placeholder:text-neutral-500 focus:border-white/25 focus:bg-background/30"
            />
        </label>
    );
}
