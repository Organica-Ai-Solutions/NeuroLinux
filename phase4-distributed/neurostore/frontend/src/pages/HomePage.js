import React, { useEffect } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { useNavigate } from 'react-router-dom';
import {
  Box,
  Typography,
  Button,
  Grid,
  Card,
  CardContent,
  CardActions,
  Container,
  Paper,
  Chip,
  InputBase,
  IconButton,
  Divider,
} from '@mui/material';
import { styled } from '@mui/material/styles';
import SearchIcon from '@mui/icons-material/Search';
import { fetchPackages } from '../store/slices/packagesSlice';
import { setSearchTerm } from '../store/slices/searchSlice';

const HeroSection = styled(Paper)(({ theme }) => ({
  position: 'relative',
  backgroundColor: theme.palette.grey[800],
  color: theme.palette.common.white,
  marginBottom: theme.spacing(4),
  backgroundSize: 'cover',
  backgroundRepeat: 'no-repeat',
  backgroundPosition: 'center',
  backgroundImage: 'url(/hero-bg.jpg)',
  padding: theme.spacing(8),
  [theme.breakpoints.up('md')]: {
    padding: theme.spacing(12),
  },
  '&::before': {
    content: '""',
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    backgroundColor: 'rgba(0, 0, 0, 0.6)',
  },
}));

const HeroContent = styled(Box)(({ theme }) => ({
  position: 'relative',
  zIndex: 1,
  textAlign: 'center',
}));

const SearchBox = styled('form')(({ theme }) => ({
  position: 'relative',
  borderRadius: theme.shape.borderRadius,
  backgroundColor: theme.palette.background.paper,
  margin: '0 auto',
  marginTop: theme.spacing(4),
  width: '100%',
  maxWidth: 600,
  display: 'flex',
  [theme.breakpoints.down('sm')]: {
    marginTop: theme.spacing(2),
  },
}));

const HomePage = () => {
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const { items: packages, loading } = useSelector((state) => state.packages);
  const [searchValue, setSearchValue] = React.useState('');
  
  useEffect(() => {
    dispatch(fetchPackages());
  }, [dispatch]);
  
  const handleSearchChange = (e) => {
    setSearchValue(e.target.value);
  };
  
  const handleSearchSubmit = (e) => {
    e.preventDefault();
    if (searchValue.trim()) {
      dispatch(setSearchTerm(searchValue));
      navigate(`/search?q=${encodeURIComponent(searchValue)}`);
    }
  };
  
  // Get featured packages (most downloaded or featured flag)
  const featuredPackages = packages
    .filter(pkg => pkg.featured || pkg.download_count > 100)
    .slice(0, 6);
  
  // Get recent packages
  const recentPackages = [...packages]
    .sort((a, b) => new Date(b.created_at) - new Date(a.created_at))
    .slice(0, 3);
  
  return (
    <Box>
      <HeroSection>
        <HeroContent>
          <Typography component="h1" variant="h2" color="inherit" gutterBottom>
            NeuroStore
          </Typography>
          <Typography variant="h5" color="inherit" paragraph>
            The package registry for NeuroLinux distributed ecosystem
          </Typography>
          <SearchBox onSubmit={handleSearchSubmit}>
            <InputBase
              sx={{ ml: 1, flex: 1, p: 1 }}
              placeholder="Search for packages..."
              inputProps={{ 'aria-label': 'search packages' }}
              value={searchValue}
              onChange={handleSearchChange}
            />
            <IconButton type="submit" sx={{ p: '10px' }} aria-label="search">
              <SearchIcon />
            </IconButton>
          </SearchBox>
        </HeroContent>
      </HeroSection>
      
      <Container maxWidth="lg">
        <Box mb={6}>
          <Typography variant="h4" component="h2" gutterBottom>
            Featured Packages
          </Typography>
          <Grid container spacing={3}>
            {loading ? (
              <Typography>Loading packages...</Typography>
            ) : featuredPackages.length > 0 ? (
              featuredPackages.map((pkg) => (
                <Grid item xs={12} sm={6} md={4} key={pkg.id}>
                  <Card>
                    <CardContent>
                      <Typography variant="h6" component="h3">
                        {pkg.name}
                      </Typography>
                      <Typography variant="body2" color="textSecondary" gutterBottom>
                        v{pkg.version}
                      </Typography>
                      <Typography variant="body2" noWrap>
                        {pkg.description}
                      </Typography>
                      <Box mt={1}>
                        {pkg.tags.slice(0, 3).map((tag) => (
                          <Chip
                            key={tag}
                            label={tag}
                            size="small"
                            sx={{ mr: 0.5, mb: 0.5 }}
                          />
                        ))}
                      </Box>
                    </CardContent>
                    <CardActions>
                      <Button size="small" onClick={() => navigate(`/packages/${pkg.id}`)}>
                        View Details
                      </Button>
                    </CardActions>
                  </Card>
                </Grid>
              ))
            ) : (
              <Typography>No featured packages found.</Typography>
            )}
          </Grid>
          <Box mt={2} display="flex" justifyContent="flex-end">
            <Button onClick={() => navigate('/packages')}>View All Packages</Button>
          </Box>
        </Box>
        
        <Divider sx={{ my: 4 }} />
        
        <Box mb={6}>
          <Typography variant="h4" component="h2" gutterBottom>
            Recent Additions
          </Typography>
          <Grid container spacing={3}>
            {loading ? (
              <Typography>Loading packages...</Typography>
            ) : recentPackages.length > 0 ? (
              recentPackages.map((pkg) => (
                <Grid item xs={12} key={pkg.id}>
                  <Card>
                    <CardContent>
                      <Grid container spacing={2}>
                        <Grid item xs={12} sm={8}>
                          <Typography variant="h6" component="h3">
                            {pkg.name} <Typography component="span" variant="body2">v{pkg.version}</Typography>
                          </Typography>
                          <Typography variant="body2" color="textSecondary" gutterBottom>
                            Added {new Date(pkg.created_at).toLocaleDateString()}
                          </Typography>
                          <Typography variant="body2">
                            {pkg.description}
                          </Typography>
                        </Grid>
                        <Grid item xs={12} sm={4} container direction="column" justifyContent="space-between">
                          <Box>
                            {pkg.tags.slice(0, 3).map((tag) => (
                              <Chip
                                key={tag}
                                label={tag}
                                size="small"
                                sx={{ mr: 0.5, mb: 0.5 }}
                              />
                            ))}
                          </Box>
                          <Box display="flex" justifyContent="flex-end" mt={2}>
                            <Button size="small" onClick={() => navigate(`/packages/${pkg.id}`)}>
                              View Details
                            </Button>
                          </Box>
                        </Grid>
                      </Grid>
                    </CardContent>
                  </Card>
                </Grid>
              ))
            ) : (
              <Typography>No recent packages found.</Typography>
            )}
          </Grid>
        </Box>
      </Container>
    </Box>
  );
};

export default HomePage;
