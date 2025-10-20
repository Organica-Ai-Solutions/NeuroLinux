import { createSlice, createAsyncThunk } from '@reduxjs/toolkit';
import axios from 'axios';

export const fetchTelemetry = createAsyncThunk(
  'telemetry/fetchTelemetry',
  async (deviceId, { rejectWithValue }) => {
    try {
      const response = await axios.get(`/api/telemetry/${deviceId}`);
      return response.data;
    } catch (error) {
      return rejectWithValue(error.response.data);
    }
  }
);

export const fetchSystemMetrics = createAsyncThunk(
  'telemetry/fetchSystemMetrics',
  async (_, { rejectWithValue }) => {
    try {
      const response = await axios.get('/api/telemetry/system');
      return response.data;
    } catch (error) {
      return rejectWithValue(error.response.data);
    }
  }
);

const initialState = {
  deviceTelemetry: {},
  systemMetrics: null,
  status: 'idle',
  error: null,
};

const telemetrySlice = createSlice({
  name: 'telemetry',
  initialState,
  reducers: {
    updateTelemetryData: (state, action) => {
      const { deviceId, data } = action.payload;
      if (!state.deviceTelemetry[deviceId]) {
        state.deviceTelemetry[deviceId] = [];
      }
      state.deviceTelemetry[deviceId].push(data);
      
      // Keep only the last 100 data points
      if (state.deviceTelemetry[deviceId].length > 100) {
        state.deviceTelemetry[deviceId] = state.deviceTelemetry[deviceId].slice(-100);
      }
    },
    updateSystemMetrics: (state, action) => {
      state.systemMetrics = action.payload;
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchTelemetry.pending, (state) => {
        state.status = 'loading';
      })
      .addCase(fetchTelemetry.fulfilled, (state, action) => {
        state.status = 'succeeded';
        const { deviceId, data } = action.payload;
        state.deviceTelemetry[deviceId] = data;
      })
      .addCase(fetchTelemetry.rejected, (state, action) => {
        state.status = 'failed';
        state.error = action.payload;
      })
      .addCase(fetchSystemMetrics.fulfilled, (state, action) => {
        state.systemMetrics = action.payload;
      });
  },
});

export const { updateTelemetryData, updateSystemMetrics } = telemetrySlice.actions;

export default telemetrySlice.reducer;
