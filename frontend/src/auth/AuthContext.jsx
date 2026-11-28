import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';

import { api, refreshSession, setAccessToken, setSessionLostHandler } from '../api/client';
import { useIdleLogout } from '../hooks/useIdleLogout';

const AuthContext = createContext(null);
export const useAuth = () => useContext(AuthContext);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [status, setStatus] = useState('loading');           // loading | anon | auth
  const queryClient = useQueryClient();

  const clear = useCallback(() => {
    setAccessToken(null);
    setUser(null);
    setStatus('anon');
    queryClient.clear();
  }, [queryClient]);

  useEffect(() => { setSessionLostHandler(clear); }, [clear]);

  // Restore the session from the refresh cookie on page load.
  useEffect(() => {
    refreshSession().then((data) => { setUser(data.user); setStatus('auth'); }).catch(() => setStatus('anon'));
  }, []);

  const login = useCallback(async (email, password) => {
    const { data } = await api.post('/auth/login/', { email, password });
    setAccessToken(data.access);
    setUser(data.user);
    setStatus('auth');
    return data.user;
  }, []);

  const logout = useCallback(async () => {
    try { await api.post('/auth/logout/'); } catch { /* the cookie is cleared by the server when possible */ }
    clear();
  }, [clear]);

  const refreshUser = useCallback(async () => {
    const { data } = await api.get('/me/');
    setUser(data);
    return data;
  }, []);

  useIdleLogout(status === 'auth', logout);               // FR-AUTH-018: 30 minutes

  const value = useMemo(() => ({ user, status, login, logout, refreshUser }), [user, status, login, logout, refreshUser]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
