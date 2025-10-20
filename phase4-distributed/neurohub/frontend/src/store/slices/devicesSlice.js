import { createSlice, createAsyncThunk } from '@reduxjs/toolkit';
import axios from 'axios';

export const fetchDevices = createAsyncThunk(
  'devices/fetchDevices',
  async (_, { rejectWithValue }) => {
    try {
      const response = await axios.get('/api/devices');
      return response.data;
    } catch (error) {
      return rejectWithValue(error.response.data);
    }
  }
);

export const fetchDeviceById = createAsyncThunk(
  'devices/fetchDeviceById',
  async (id, { rejectWithValue }) => {
    try {
      const response = await axios.get(`/api/devices/${id}`);
      return response.data;
    } catch (error) {
      return rejectWithValue(error.response.data);
    }
  }
);

export const updateDeviceStatus = createAsyncThunk(
  'devices/updateDeviceStatus',
  async ({ id, status }, { rejectWithValue }) => {
    try {
      const response = await axios.put(`/api/devices/${id}`, { status });
      return response.data;
    } catch (error) {
      return rejectWithValue(error.response.data);
    }
  }
);

const initialState = {
  devices: [],
  currentDevice: null,
  status: 'idle', // 'idle' | 'loading' | 'succeeded' | 'failed'
  error: null,
};

const devicesSlice = createSlice({
  name: 'devices',
  initialState,
  reducers: {
    clearCurrentDevice: (state) => {
      state.currentDevice = null;
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchDevices.pending, (state) => {
        state.status = 'loading';
      })
      .addCase(fetchDevices.fulfilled, (state, action) => {
        state.status = 'succeeded';
        state.devices = action.payload;
      })
      .addCase(fetchDevices.rejected, (state, action) => {
        state.status = 'failed';
        state.error = action.payload;
      })
      .addCase(fetchDeviceById.pending, (state) => {
        state.status = 'loading';
      })
      .addCase(fetchDeviceById.fulfilled, (state, action) => {
        state.status = 'succeeded';
        state.currentDevice = action.payload;
      })
      .addCase(fetchDeviceById.rejected, (state, action) => {
        state.status = 'failed';
        state.error = action.payload;
      })
      .addCase(updateDeviceStatus.fulfilled, (state, action) => {
        const index = state.devices.findIndex(device => device.id === action.payload.id);
        if (index !== -1) {
          state.devices[index] = action.payload;
        }
        if (state.currentDevice && state.currentDevice.id === action.payload.id) {
          state.currentDevice = action.payload;
        }
      });
  },
});

export const { clearCurrentDevice } = devicesSlice.actions;

export default devicesSlice.reducer;
