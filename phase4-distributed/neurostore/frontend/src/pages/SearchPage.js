import React, { useEffect, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { useNavigate, useLocation } from 'react-router-dom';
import {
  Box,
  Typography,
  TextField,
  Button,
  Grid,
  Card,
  CardContent,
  CardActions,
  Container,
  Chip,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  Divider,
  CircularProgress,
  Pagination,
  Alert,
} from '@mui/material';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import SearchIcon from '@mui/icons-material/Search';
import FilterListIcon from '@mui/icons-material/FilterList';
import { searchPackages, advancedSearch, setSearchTerm, setFilter, resetFilters } from '../store/slices/searchSlice';

// Helper function to get query parameters from URL
const useQuery = () => {
  return new URLSearchParams(useLocation().search);
};

const SearchPage = () => {
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const query = useQuery();
  const searchQuery = query.get('q') || '';
  
  const { results, loading, error, searchTerm, filters } = useSelector((state) => state.search);
  
  const [page, setPage] = useState(1);
  const [localSearchTerm, setLocalSearchTerm] = useState(searchQuery);
  const [localFilters, setLocalFilters] = useState({ ...filters });
  
  const itemsPerPage = 10;
  const totalPages = Math.ceil(results.length / itemsPerPage);
  const paginatedResults = results.slice((page - 1) * itemsPerPage, page * itemsPerPage);
  
  // Categories for filter dropdown
  const categories = [
    'All',
    'Agent',
    'Protocol',
    'Utility',
    'Integration',
    'Model',
    'UI Component',
  ];
  
  // Tags for filter selection
  const availableTags = [
    'neurolinux',
    'neurogrid',
    'neurohub',
    'neuroforge',
    'neurostore',
    'nis-protocol',
    'edge',
    'cloud',
    'ai',
    'ml',
    'sensor',
    'actuator',
    'reasoning',
  ];
  
  useEffect(() => {
    if (searchQuery) {
      dispatch(setSearchTerm(searchQuery));
      dispatch(searchPackages(searchQuery));
    }
  }, [dispatch, searchQuery]);
  
  const handleSearchSubmit = (e) => {
    e.preventDefault();
    if (localSearchTerm.trim()) {
      dispatch(setSearchTerm(localSearchTerm));
      navigate(`/search?q=${encodeURIComponent(localSearchTerm)}`);
      dispatch(searchPackages(localSearchTerm));
    }
  };
  
  const handleAdvancedSearch = () => {
    dispatch(setFilter(localFilters));
    
    const searchParams = {
      q: localSearchTerm,
      ...localFilters,
    };
    
    dispatch(advancedSearch(searchParams));
  };
  
  const handleResetFilters = () => {
    dispatch(resetFilters());
    setLocalFilters({
      category: '',
      minVersion: '',
      maxVersion: '',
      author: '',
      tags: [],
      sortBy: 'relevance',
      sortOrder: 'desc',
    });
    
    if (localSearchTerm.trim()) {
      dispatch(searchPackages(localSearchTerm));
    }
  };
  
  const handlePageChange = (event, value) => {
    setPage(value);
    window.scrollTo(0, 0);
  };
  
  const handleTagToggle = (tag) => {
    const currentTags = [...localFilters.tags];
    const tagIndex = currentTags.indexOf(tag);
    
    if (tagIndex === -1) {
      currentTags.push(tag);
    } else {
      currentTags.splice(tagIndex, 1);
    }
    
    setLocalFilters({
      ...localFilters,
      tags: currentTags,
    });
  };
  
  return (
    <Container maxWidth="lg">
      <Typography variant="h4" component="h1" gutterBottom>
        Search Packages
      </Typography>
      
      <Box mb={4}>
        <form onSubmit={handleSearchSubmit}>
          <Grid container spacing={2} alignItems="center">
            <Grid item xs={12} md={9}>
              <TextField
                fullWidth
                variant="outlined"
                placeholder="Search packages..."
                value={localSearchTerm}
                onChange={(e) => setLocalSearchTerm(e.target.value)}
                InputProps={{
                  startAdornment: <SearchIcon sx={{ mr: 1, color: 'text.secondary' }} />,
                }}
              />
            </Grid>
            <Grid item xs={12} md={3}>
              <Button
                fullWidth
                variant="contained"
                color="primary"
                type="submit"
                disabled={loading}
              >
                {loading ? <CircularProgress size={24} /> : 'Search'}
              </Button>
            </Grid>
          </Grid>
        </form>
      </Box>
      
      <Accordion>
        <AccordionSummary
          expandIcon={<ExpandMoreIcon />}
          aria-controls="advanced-search-content"
          id="advanced-search-header"
        >
          <Box display="flex" alignItems="center">
            <FilterListIcon sx={{ mr: 1 }} />
            <Typography>Advanced Search</Typography>
          </Box>
        </AccordionSummary>
        <AccordionDetails>
          <Grid container spacing={3}>
            <Grid item xs={12} md={6}>
              <FormControl fullWidth variant="outlined" margin="normal">
                <InputLabel id="category-label">Category</InputLabel>
                <Select
                  labelId="category-label"
                  value={localFilters.category}
                  onChange={(e) => setLocalFilters({ ...localFilters, category: e.target.value })}
                  label="Category"
                >
                  <MenuItem value="">
                    <em>Any</em>
                  </MenuItem>
                  {categories.map((category) => (
                    <MenuItem key={category} value={category.toLowerCase()}>
                      {category}
                    </MenuItem>
                  ))}
                </Select>
              </FormControl>
              
              <TextField
                fullWidth
                label="Author"
                variant="outlined"
                margin="normal"
                value={localFilters.author}
                onChange={(e) => setLocalFilters({ ...localFilters, author: e.target.value })}
              />
              
              <Box mt={2}>
                <Typography variant="subtitle2" gutterBottom>
                  Version Range
                </Typography>
                <Grid container spacing={2}>
                  <Grid item xs={6}>
                    <TextField
                      fullWidth
                      label="Min Version"
                      variant="outlined"
                      placeholder="e.g., 1.0.0"
                      value={localFilters.minVersion}
                      onChange={(e) => setLocalFilters({ ...localFilters, minVersion: e.target.value })}
                    />
                  </Grid>
                  <Grid item xs={6}>
                    <TextField
                      fullWidth
                      label="Max Version"
                      variant="outlined"
                      placeholder="e.g., 2.0.0"
                      value={localFilters.maxVersion}
                      onChange={(e) => setLocalFilters({ ...localFilters, maxVersion: e.target.value })}
                    />
                  </Grid>
                </Grid>
              </Box>
            </Grid>
            
            <Grid item xs={12} md={6}>
              <Box mb={2}>
                <Typography variant="subtitle2" gutterBottom>
                  Tags
                </Typography>
                <Box sx={{ display: 'flex', flexWrap: 'wrap', gap: 1 }}>
                  {availableTags.map((tag) => (
                    <Chip
                      key={tag}
                      label={tag}
                      clickable
                      color={localFilters.tags.includes(tag) ? 'primary' : 'default'}
                      onClick={() => handleTagToggle(tag)}
                    />
                  ))}
                </Box>
              </Box>
              
              <Box mt={3}>
                <Typography variant="subtitle2" gutterBottom>
                  Sort By
                </Typography>
                <Grid container spacing={2}>
                  <Grid item xs={6}>
                    <FormControl fullWidth variant="outlined">
                      <InputLabel id="sort-by-label">Sort By</InputLabel>
                      <Select
                        labelId="sort-by-label"
                        value={localFilters.sortBy}
                        onChange={(e) => setLocalFilters({ ...localFilters, sortBy: e.target.value })}
                        label="Sort By"
                      >
                        <MenuItem value="relevance">Relevance</MenuItem>
                        <MenuItem value="name">Name</MenuItem>
                        <MenuItem value="created_at">Date Added</MenuItem>
                        <MenuItem value="updated_at">Last Updated</MenuItem>
                        <MenuItem value="download_count">Downloads</MenuItem>
                      </Select>
                    </FormControl>
                  </Grid>
                  <Grid item xs={6}>
                    <FormControl fullWidth variant="outlined">
                      <InputLabel id="sort-order-label">Order</InputLabel>
                      <Select
                        labelId="sort-order-label"
                        value={localFilters.sortOrder}
                        onChange={(e) => setLocalFilters({ ...localFilters, sortOrder: e.target.value })}
                        label="Order"
                      >
                        <MenuItem value="asc">Ascending</MenuItem>
                        <MenuItem value="desc">Descending</MenuItem>
                      </Select>
                    </FormControl>
                  </Grid>
                </Grid>
              </Box>
            </Grid>
            
            <Grid item xs={12}>
              <Box display="flex" justifyContent="flex-end" mt={2}>
                <Button
                  variant="outlined"
                  color="secondary"
                  onClick={handleResetFilters}
                  sx={{ mr: 1 }}
                >
                  Reset Filters
                </Button>
                <Button
                  variant="contained"
                  color="primary"
                  onClick={handleAdvancedSearch}
                  disabled={loading}
                >
                  Apply Filters
                </Button>
              </Box>
            </Grid>
          </Grid>
        </AccordionDetails>
      </Accordion>
      
      <Divider sx={{ my: 4 }} />
      
      <Box mb={4}>
        <Typography variant="h5" component="h2" gutterBottom>
          Search Results {searchTerm && `for "${searchTerm}"`}
        </Typography>
        
        {loading ? (
          <Box display="flex" justifyContent="center" my={4}>
            <CircularProgress />
          </Box>
        ) : error ? (
          <Alert severity="error">{error}</Alert>
        ) : results.length > 0 ? (
          <>
            <Typography variant="body2" color="textSecondary" gutterBottom>
              Found {results.length} packages
            </Typography>
            
            <Grid container spacing={3} mt={1}>
              {paginatedResults.map((pkg) => (
                <Grid item xs={12} key={pkg.id}>
                  <Card>
                    <CardContent>
                      <Grid container spacing={2}>
                        <Grid item xs={12} sm={8}>
                          <Typography variant="h6" component="h3">
                            {pkg.name} <Typography component="span" variant="body2">v{pkg.version}</Typography>
                          </Typography>
                          <Typography variant="body2" color="textSecondary" gutterBottom>
                            By {pkg.author} • Updated {new Date(pkg.updated_at).toLocaleDateString()}
                          </Typography>
                          <Typography variant="body2">
                            {pkg.description}
                          </Typography>
                        </Grid>
                        <Grid item xs={12} sm={4} container direction="column" justifyContent="space-between">
                          <Box>
                            {pkg.tags.map((tag) => (
                              <Chip
                                key={tag}
                                label={tag}
                                size="small"
                                sx={{ mr: 0.5, mb: 0.5 }}
                              />
                            ))}
                          </Box>
                          <Box display="flex" justifyContent="flex-end" mt={2}>
                            <Typography variant="body2" color="textSecondary" sx={{ mr: 2 }}>
                              {pkg.download_count} downloads
                            </Typography>
                            <Button size="small" onClick={() => navigate(`/packages/${pkg.id}`)}>
                              View Details
                            </Button>
                          </Box>
                        </Grid>
                      </Grid>
                    </CardContent>
                  </Card>
                </Grid>
              ))}
            </Grid>
            
            {totalPages > 1 && (
              <Box display="flex" justifyContent="center" mt={4}>
                <Pagination
                  count={totalPages}
                  page={page}
                  onChange={handlePageChange}
                  color="primary"
                />
              </Box>
            )}
          </>
        ) : (
          <Alert severity="info">
            No packages found. Try adjusting your search terms or filters.
          </Alert>
        )}
      </Box>
    </Container>
  );
};

export default SearchPage;
