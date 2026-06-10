import { createSlice } from '@reduxjs/toolkit';
import type { PayloadAction } from '@reduxjs/toolkit';

interface UserState {
  isAuthenticated: boolean;
  id: number | null;
  email: string;
  token: string | null;
}

const AUTH_TOKEN_KEY = 'axion_auth_token';
const AUTH_EMAIL_KEY = 'axion_auth_email';
const AUTH_ID_KEY = 'axion_auth_user_id';

function readStoredToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem(AUTH_TOKEN_KEY);
}

function readStoredEmail(): string {
  if (typeof window === 'undefined') return '';
  return localStorage.getItem(AUTH_EMAIL_KEY) ?? '';
}

function readStoredId(): number | null {
  if (typeof window === 'undefined') return null;
  const raw = localStorage.getItem(AUTH_ID_KEY);
  if (raw == null) return null;
  const parsed = Number(raw);
  return Number.isFinite(parsed) ? parsed : null;
}

const initialState: UserState = {
  isAuthenticated: readStoredToken() != null,
  id: readStoredId(),
  email: readStoredEmail(),
  token: readStoredToken(),
};

const userSlice = createSlice({
  name: 'user',
  initialState,
  reducers: {
    login: (state, action: PayloadAction<{ id: number; email: string; token: string }>) => {
      state.isAuthenticated = true;
      state.id = action.payload.id;
      state.email = action.payload.email;
      state.token = action.payload.token;
      if (typeof window !== 'undefined') {
        localStorage.setItem(AUTH_TOKEN_KEY, action.payload.token);
        localStorage.setItem(AUTH_EMAIL_KEY, action.payload.email);
        localStorage.setItem(AUTH_ID_KEY, String(action.payload.id));
      }
    },
    logout: (state) => {
      state.isAuthenticated = false;
      state.id = null;
      state.email = '';
      state.token = null;
      if (typeof window !== 'undefined') {
        localStorage.removeItem(AUTH_TOKEN_KEY);
        localStorage.removeItem(AUTH_EMAIL_KEY);
        localStorage.removeItem(AUTH_ID_KEY);
      }
    },
  },
});

export const { login, logout } = userSlice.actions;
export default userSlice.reducer;