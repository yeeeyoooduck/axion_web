import { configureStore } from '@reduxjs/toolkit';
import userReducer from './userSlice';
import demoAccountReducer from './demoAccountSlice';

export const store = configureStore({
  reducer: {
    user: userReducer,
    demoAccount: demoAccountReducer,
  },
});

export type RootState = ReturnType<typeof store.getState>;
export type AppDispatch = typeof store.dispatch;