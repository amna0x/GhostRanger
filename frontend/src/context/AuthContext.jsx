import { createContext, useContext, useEffect, useMemo, useState } from 'react';

const AUTH_STORAGE_KEY = 'ghostranger.auth.session';

const AuthContext = createContext(null);

function readStoredSession() {
  try {
    const raw = localStorage.getItem(AUTH_STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }) {
  const [session, setSession] = useState(() => readStoredSession());

  useEffect(() => {
    if (session) {
      localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(session));
    } else {
      localStorage.removeItem(AUTH_STORAGE_KEY);
    }
  }, [session]);

  const value = useMemo(() => {
    const signIn = ({ displayName, email, intent = 'dashboard' }) => {
      const nextSession = {
        token: crypto.randomUUID(),
        displayName: displayName?.trim() || email?.split('@')[0] || 'Analyst',
        email: email?.trim() || 'guest@ghostranger.local',
        intent,
        createdAt: new Date().toISOString(),
      };
      setSession(nextSession);
      return nextSession;
    };

    const signOut = () => setSession(null);

    return {
      session,
      isAuthenticated: Boolean(session?.token),
      signIn,
      signOut,
    };
  }, [session]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error('useAuth must be used within AuthProvider');
  }

  return context;
}
