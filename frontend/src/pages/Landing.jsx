import { Suspense, lazy } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext.jsx';
import { LumaSpin } from '../components/ui/luma-spin.tsx';

const AnomalousMatterHero = lazy(() =>
    import('../components/ui/anomalous-matter-hero.tsx').then((module) => ({
        default: module.AnomalousMatterHero,
    })),
);

export function LandingPage() {
    const navigate = useNavigate();
    const { isAuthenticated } = useAuth();

    const handleTracking = () => {
        navigate(isAuthenticated ? '/dashboard' : '/login', {
            state: { from: '/dashboard' },
        });
    };

    const handleUpload = () => {
        navigate(isAuthenticated ? '/dashboard?panel=upload' : '/signup', {
            state: { from: '/dashboard?panel=upload' },
        });
    };

    return (
        <Suspense fallback={<HeroFallback />}>
            <AnomalousMatterHero
                title="GhostRanger Access Portal"
                subtitle="Watch trust move in real time."
                description="Real-time tracking shows behavior drift, while log upload lets judges test batch analysis against authentic-looking activity."
                primaryAction={{ label: 'Get Started', onClick: handleTracking }}
                secondaryAction={{ label: 'Learn More', onClick: () => window.scrollTo({ top: document.body.scrollHeight, behavior: 'smooth' }) }}
            />
        </Suspense>
    );
}

function HeroFallback() {
    return (
        <section className="grid min-h-[100dvh] place-items-center bg-background">
            <LumaSpin size={65} />
        </section>
    );
}
