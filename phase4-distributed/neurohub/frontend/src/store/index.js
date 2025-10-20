import { configureStore } from '@reduxjs/toolkit';
import devicesReducer from './slices/devicesSlice';
import telemetryReducer from './slices/telemetrySlice';
import updatesReducer from './slices/updatesSlice';
import settingsReducer from './slices/settingsSlice';
import authReducer from './slices/authSlice';

export const store = configureStore({
  reducer: {
    devices: devicesReducer,
    telemetry: telemetryReducer,
    updates: updatesReducer,
    settings: settingsReducer,
    auth: authReducer,
  },
});
