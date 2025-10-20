import { createSlice, createAsyncThunk } from '@reduxjs/toolkit';
import axios from 'axios';

const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:8001/api';

export const searchPackages = createAsyncThunk(
  'search/searchPackages',
  async (query, { rejectWithValue }) => {
    try {
      const response = await axios.get(`${API_URL}/packages/search`, {
        params: { q: query }
      });
      return response.data;
    } catch (error) {
      return rejectWithValue(error.response?.data || 'Search failed');
    }
  }
);

export const advancedSearch = createAsyncThunk(
  'search/advancedSearch',
  async (params, { rejectWithValue }) => {
    try {
      const response = await axios.get(`${API_URL}/packages/search/advanced`, {
        params
      });
      return response.data;
    } catch (error) {
      return rejectWithValue(error.response?.data || 'Advanced search failed');
    }
  }
);

const searchSlice = createSlice({
  name: 'search',
  initialState: {
    results: [],
    loading: false,
    error: null,
    searchTerm: '',
    filters: {
      category: '',
      minVersion: '',
      maxVersion: '',
      author: '',
      tags: [],
      sortBy: 'relevance',
      sortOrder: 'desc',
    },
  },
  reducers: {
    setSearchTerm: (state, action) => {
      state.searchTerm = action.payload;
    },
    setFilter: (state, action) => {
      state.filters = { ...state.filters, ...action.payload };
    },
    resetFilters: (state) => {
      state.filters = {
        category: '',
        minVersion: '',
        maxVersion: '',
        author: '',
        tags: [],
        sortBy: 'relevance',
        sortOrder: 'desc',
      };
    },
    clearResults: (state) => {
      state.results = [];
    },
  },
  extraReducers: (builder) => {
    builder
      // Search packages
      .addCase(searchPackages.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(searchPackages.fulfilled, (state, action) => {
        state.loading = false;
        state.results = action.payload;
      })
      .addCase(searchPackages.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload;
      })
      
      // Advanced search
      .addCase(advancedSearch.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(advancedSearch.fulfilled, (state, action) => {
        state.loading = false;
        state.results = action.payload;
      })
      .addCase(advancedSearch.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload;
      });
  },
});

export const { setSearchTerm, setFilter, resetFilters, clearResults } = searchSlice.actions;

export default searchSlice.reducer;
