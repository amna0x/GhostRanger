import { Suspense, lazy } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext.jsx';
import { ThemeProvider } from './context/ThemeContext.jsx';
import { LumaSpin } from './components/ui/luma-spin.tsx';
import { PageTransition } from './components/PageTransition.jsx';

const NotFoundPage = lazy(() =>
  import('./pages/NotFound.jsx').then((module) => ({ default: module.NotFound })),
);

const LandingPage = lazy(() =>
  import('./pages/Landing.jsx').then((module) => ({ default: module.LandingPage })),
);
const LoginPage = lazy(() =>
  import('./pages/Login.jsx').then((module) => ({ default: module.LoginPage })),
);
const SignupPage = lazy(() =>
  import('./pages/Signup.jsx').then((module) => ({ default: module.SignupPage })),
);
const Dashboard = lazy(() =>
  import('./pages/Dashboard.jsx').then((module) => ({ default: module.Dashboard })),
);

const AdminDashboard = lazy(() =>
  import('./pages/admin/AdminDashboard.jsx').then((module) => ({
    default: module.AdminDashboard,
  })),
);

const TeamPage = lazy(() =>
  import('./pages/TeamPage.jsx').then((module) => ({ default: module.TeamPage })),
);

function RequireAuth({ children }) {
  const { isAuthenticated } = useAuth();
  if (!isAuthenticated) {
    return <Navigate to="/" replace />;
  }
  return children;
}

function PublicOnly({ children }) {
  const { isAuthenticated } = useAuth();
  if (isAuthenticated) return <Navigate to="/dashboard" replace />;
  return children;
}

export default function App() {
  const adminRoute = (
    <RequireAuth>
      <Suspense fallback={<RouteFallback label="Loading SOC console" />}>
        <AdminDashboard />
      </Suspense>
    </RequireAuth>
  );

  return (
    <ThemeProvider>
      <AuthProvider>
        <div className="app-grain" aria-hidden="true" />
        <BrowserRouter>
          <Suspense fallback={<RouteFallback label="Loading GhostRanger" />}>
            <PageTransition>
              <Routes>
                <Route path="/" element={<LandingPage />} />
                <Route path="/login" element={<PublicOnly><LoginPage /></PublicOnly>} />
                <Route path="/signup" element={<PublicOnly><SignupPage /></PublicOnly>} />
                <Route path="/dashboard" element={<RequireAuth><Dashboard /></RequireAuth>} />
                <Route path="/admin" element={adminRoute} />
                <Route path="/admin/*" element={adminRoute} />
                <Route
                  path="/team"
                  element={
                    <RequireAuth>
                      <Suspense fallback={<RouteFallback label="Loading team" />}>
                        <TeamPage />
                      </Suspense>
                    </RequireAuth>
                  }
                />
                <Route path="*" element={<NotFoundPage />} />
              </Routes>
            </PageTransition>
          </Suspense>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}

function RouteFallback({ label }) {
  return (
    <section
      role="status"
      aria-live="polite"
      className="grid min-h-screen place-items-center bg-background"
    >
      <LumaSpin size={65} label={label} />
    </section>
  );
}
