import { useCallback, useEffect, useState } from "react";
import type { ReactNode } from "react";
import { AuthContext } from "./context";
import type { UserDetailInfo } from "../types/user";
import { fetchCurrentUser, logout } from "../lib/auth";
import { AUTH_EXPIRED_EVENT } from "../lib/http";
import { isMockApiEnabled, MOCK_MODERATOR } from "../lib/mockApi";

export default function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserDetailInfo | null>(
    () => (isMockApiEnabled() ? MOCK_MODERATOR : null),
  );
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    if (isMockApiEnabled()) {
      setUser(MOCK_MODERATOR);
      return;
    }
    try {
      setUser(await fetchCurrentUser());
    } catch {
      // Backend unreachable (e.g. offline demo) — treat as logged out.
      setUser(null);
    }
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      await refresh();
      if (active) setLoading(false);
    })();
    return () => {
      active = false;
    };
  }, [refresh]);

  useEffect(() => {
    // Fired by authFetch when a refreshed session still 401s (refresh token expired too).
    const onExpired = () => setUser(null);
    window.addEventListener(AUTH_EXPIRED_EVENT, onExpired);
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, onExpired);
  }, []);

  const signOut = useCallback(async () => {
    if (isMockApiEnabled()) {
      setUser(null);
      return;
    }
    try {
      await logout();
    } catch {
      // ignore network errors on logout
    }
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, refresh, signOut }}>
      {children}
    </AuthContext.Provider>
  );
}
