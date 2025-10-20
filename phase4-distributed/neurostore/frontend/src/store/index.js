import { configureStore } from '@reduxjs/toolkit';
import packagesReducer from './slices/packagesSlice';
import authReducer from './slices/authSlice';
import searchReducer from './slices/searchSlice';
import uiReducer from './slices/uiSlice';

const store = configureStore({
  reducer: {
    packages: packagesReducer,
    auth: authReducer,
    search: searchReducer,
    ui: uiReducer,
  },
});

export default store;
