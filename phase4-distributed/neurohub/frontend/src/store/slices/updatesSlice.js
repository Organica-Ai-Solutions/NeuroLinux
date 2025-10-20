import { createSlice, createAsyncThunk } from '@reduxjs/toolkit';
import axios from 'axios';

export const fetchAvailableUpdates = createAsyncThunk(
  'updates/fetchAvailableUpdates',
  async (_, { rejectWithValue }) => {
    try {
      const response = await axios.get('/api/updates/available');
      return response.data;
    } catch (error) {
      return rejectWithValue(error.response.data);
    }
  }
);

export const deployUpdate = createAsyncThunk(
  'updates/deployUpdate',
  async ({ updateId, deviceIds }, { rejectWithValue }) => {
    try {
      const response = await axios.post('/api/updates/deploy', { updateId, deviceIds });
      return response.data;
    } catch (error) {
      return rejectWithValue(error.response.data);
    }
  }
);

export const fetchUpdateHistory = createAsyncThunk(
  'updates/fetchUpdateHistory',
  async (deviceId, { rejectWithValue }) => {
    try {
      const response = await axios.get(`/api/updates/history/${deviceId}`);
      return response.data;
    } catch (error) {
      return rejectWithValue(error.response.data);
    }
  }
);

const initialState = {
  availableUpdates: [],
  updateHistory: {},
  deployments: [],
  status: 'idle',
  error: null,
};

const updatesSlice = createSlice({
  name: 'updates',
  initialState,
  reducers: {
    clearUpdateStatus: (state) => {
      state.status = 'idle';
      state.error = null;
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchAvailableUpdates.pending, (state) => {
        state.status = 'loading';
      })
      .addCase(fetchAvailableUpdates.fulfilled, (state, action) => {
        state.status = 'succeeded';
        state.availableUpdates = action.payload;
      })
      .addCase(fetchAvailableUpdates.rejected, (state, action) => {
        state.status = 'failed';
        state.error = action.payload;
      })
      .addCase(deployUpdate.pending, (state) => {
        state.status = 'deploying';
      })
      .addCase(deployUpdate.fulfilled, (state, action) => {
        state.status = 'deployed';
        state.deployments.push(action.payload);
      })
      .addCase(deployUpdate.rejected, (state, action) => {
        state.status = 'failed';
        state.error = action.payload;
      })
      .addCase(fetchUpdateHistory.fulfilled, (state, action) => {
        const { deviceId, history } = action.payload;
        state.updateHistory[deviceId] = history;
      });
  },
});

export const { clearUpdateStatus } = updatesSlice.actions;

export default updatesSlice.reducer;
