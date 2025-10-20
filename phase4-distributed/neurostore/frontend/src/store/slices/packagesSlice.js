import { createSlice, createAsyncThunk } from '@reduxjs/toolkit';
import axios from 'axios';

const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:8001/api';

export const fetchPackages = createAsyncThunk(
  'packages/fetchPackages',
  async (_, { rejectWithValue }) => {
    try {
      const response = await axios.get(`${API_URL}/packages`);
      return response.data;
    } catch (error) {
      return rejectWithValue(error.response?.data || 'Failed to fetch packages');
    }
  }
);

export const fetchPackageById = createAsyncThunk(
  'packages/fetchPackageById',
  async (id, { rejectWithValue }) => {
    try {
      const response = await axios.get(`${API_URL}/packages/${id}`);
      return response.data;
    } catch (error) {
      return rejectWithValue(error.response?.data || 'Failed to fetch package');
    }
  }
);

export const publishPackage = createAsyncThunk(
  'packages/publishPackage',
  async (packageData, { rejectWithValue, getState }) => {
    try {
      const { auth } = getState();
      const response = await axios.post(`${API_URL}/packages`, packageData, {
        headers: {
          Authorization: `Bearer ${auth.token}`,
        },
      });
      return response.data;
    } catch (error) {
      return rejectWithValue(error.response?.data || 'Failed to publish package');
    }
  }
);

export const updatePackage = createAsyncThunk(
  'packages/updatePackage',
  async ({ id, packageData }, { rejectWithValue, getState }) => {
    try {
      const { auth } = getState();
      const response = await axios.put(`${API_URL}/packages/${id}`, packageData, {
        headers: {
          Authorization: `Bearer ${auth.token}`,
        },
      });
      return response.data;
    } catch (error) {
      return rejectWithValue(error.response?.data || 'Failed to update package');
    }
  }
);

export const deletePackage = createAsyncThunk(
  'packages/deletePackage',
  async (id, { rejectWithValue, getState }) => {
    try {
      const { auth } = getState();
      await axios.delete(`${API_URL}/packages/${id}`, {
        headers: {
          Authorization: `Bearer ${auth.token}`,
        },
      });
      return id;
    } catch (error) {
      return rejectWithValue(error.response?.data || 'Failed to delete package');
    }
  }
);

export const downloadPackage = createAsyncThunk(
  'packages/downloadPackage',
  async (id, { rejectWithValue }) => {
    try {
      const response = await axios.get(`${API_URL}/packages/${id}/download`, {
        responseType: 'blob',
      });
      
      // Create a download link and trigger it
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `package-${id}.tar.gz`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      
      return id;
    } catch (error) {
      return rejectWithValue(error.response?.data || 'Failed to download package');
    }
  }
);

const packagesSlice = createSlice({
  name: 'packages',
  initialState: {
    items: [],
    selectedPackage: null,
    loading: false,
    error: null,
    publishStatus: 'idle',
    downloadStatus: 'idle',
  },
  reducers: {
    clearSelectedPackage: (state) => {
      state.selectedPackage = null;
    },
    resetPublishStatus: (state) => {
      state.publishStatus = 'idle';
    },
  },
  extraReducers: (builder) => {
    builder
      // Fetch packages
      .addCase(fetchPackages.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchPackages.fulfilled, (state, action) => {
        state.loading = false;
        state.items = action.payload;
      })
      .addCase(fetchPackages.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload;
      })
      
      // Fetch package by ID
      .addCase(fetchPackageById.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchPackageById.fulfilled, (state, action) => {
        state.loading = false;
        state.selectedPackage = action.payload;
      })
      .addCase(fetchPackageById.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload;
      })
      
      // Publish package
      .addCase(publishPackage.pending, (state) => {
        state.publishStatus = 'loading';
        state.error = null;
      })
      .addCase(publishPackage.fulfilled, (state, action) => {
        state.publishStatus = 'succeeded';
        state.items.push(action.payload);
      })
      .addCase(publishPackage.rejected, (state, action) => {
        state.publishStatus = 'failed';
        state.error = action.payload;
      })
      
      // Update package
      .addCase(updatePackage.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(updatePackage.fulfilled, (state, action) => {
        state.loading = false;
        state.items = state.items.map(pkg => 
          pkg.id === action.payload.id ? action.payload : pkg
        );
        if (state.selectedPackage && state.selectedPackage.id === action.payload.id) {
          state.selectedPackage = action.payload;
        }
      })
      .addCase(updatePackage.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload;
      })
      
      // Delete package
      .addCase(deletePackage.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(deletePackage.fulfilled, (state, action) => {
        state.loading = false;
        state.items = state.items.filter(pkg => pkg.id !== action.payload);
        if (state.selectedPackage && state.selectedPackage.id === action.payload) {
          state.selectedPackage = null;
        }
      })
      .addCase(deletePackage.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload;
      })
      
      // Download package
      .addCase(downloadPackage.pending, (state) => {
        state.downloadStatus = 'loading';
      })
      .addCase(downloadPackage.fulfilled, (state) => {
        state.downloadStatus = 'succeeded';
      })
      .addCase(downloadPackage.rejected, (state, action) => {
        state.downloadStatus = 'failed';
        state.error = action.payload;
      });
  },
});

export const { clearSelectedPackage, resetPublishStatus } = packagesSlice.actions;

export default packagesSlice.reducer;
