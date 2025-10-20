import React, { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useDispatch, useSelector } from 'react-redux';
import {
  Box,
  Typography,
  Button,
  Container,
  Grid,
  Paper,
  Chip,
  Divider,
  Tabs,
  Tab,
  List,
  ListItem,
  ListItemText,
  CircularProgress,
  Alert,
  IconButton,
  Link,
} from '@mui/material';
import {
  Download as DownloadIcon,
  CloudDownload as CloudDownloadIcon,
  Security as SecurityIcon,
  Code as CodeIcon,
  Description as DescriptionIcon,
  History as HistoryIcon,
  Edit as EditIcon,
  Delete as DeleteIcon,
} from '@mui/icons-material';
import ReactMarkdown from 'react-markdown';
import { fetchPackageById, downloadPackage, deletePackage } from '../store/slices/packagesSlice';
import SecurityScanner from '../components/SecurityScanner';

function TabPanel(props) {
  const { children, value, index, ...other } = props;

  return (
    <div
      role="tabpanel"
      hidden={value !== index}
      id={`package-tabpanel-${index}`}
      aria-labelledby={`package-tab-${index}`}
      {...other}
    >
      {value === index && <Box sx={{ p: 3 }}>{children}</Box>}
    </div>
  );
}

const PackageDetailPage = () => {
  const { packageId } = useParams();
  const navigate = useNavigate();
  const dispatch = useDispatch();
  const { selectedPackage, loading, error, downloadStatus } = useSelector((state) => state.packages);
  const { isAuthenticated, user } = useSelector((state) => state.auth);
  const [tabValue, setTabValue] = useState(0);
  const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false);
  const [scanResults, setScanResults] = useState(null);

  useEffect(() => {
    if (packageId) {
      dispatch(fetchPackageById(packageId));
    }
  }, [dispatch, packageId]);

  const handleTabChange = (event, newValue) => {
    setTabValue(newValue);
  };

  const handleDownload = () => {
    dispatch(downloadPackage(packageId));
  };

  const handleDelete = () => {
    dispatch(deletePackage(packageId)).then(() => {
      navigate('/packages');
    });
  };

  const handleScanComplete = (results) => {
    setScanResults(results);
    setTabValue(3); // Switch to security tab
  };

  const isOwner = selectedPackage && user && selectedPackage.owner_id === user.id;

  if (loading) {
    return (
      <Box display="flex" justifyContent="center" my={4}>
        <CircularProgress />
      </Box>
    );
  }

  if (error) {
    return (
      <Container maxWidth="lg">
        <Alert severity="error" sx={{ mt: 2 }}>
          {error}
        </Alert>
      </Container>
    );
  }

  if (!selectedPackage) {
    return (
      <Container maxWidth="lg">
        <Alert severity="info" sx={{ mt: 2 }}>
          Package not found.
        </Alert>
      </Container>
    );
  }

  return (
    <Container maxWidth="lg">
      <Paper sx={{ p: 3, mb: 3 }}>
        <Grid container spacing={3}>
          <Grid item xs={12} md={8}>
            <Typography variant="h4" component="h1" gutterBottom>
              {selectedPackage.name}
            </Typography>
            <Typography variant="subtitle1" color="text.secondary" gutterBottom>
              Version {selectedPackage.version}
            </Typography>
            <Typography variant="body1" paragraph>
              {selectedPackage.description}
            </Typography>
          </Grid>
          <Grid item xs={12} md={4}>
            <Box display="flex" flexDirection="column" alignItems="flex-end">
              <Button
                variant="contained"
                startIcon={downloadStatus === 'loading' ? <CircularProgress size={20} /> : <CloudDownloadIcon />}
                onClick={handleDownload}
                disabled={downloadStatus === 'loading'}
                sx={{ mb: 2 }}
              >
                Download Package
              </Button>
              
              {isOwner && (
                <Box display="flex">
                  <IconButton color="primary" onClick={() => navigate(`/packages/${packageId}/edit`)}>
                    <EditIcon />
                  </IconButton>
                  <IconButton color="error" onClick={() => setDeleteConfirmOpen(true)}>
                    <DeleteIcon />
                  </IconButton>
                </Box>
              )}
            </Box>
          </Grid>
        </Grid>
        
        <Box mt={2}>
          {selectedPackage.tags.map((tag) => (
            <Chip
              key={tag}
              label={tag}
              size="small"
              sx={{ mr: 0.5, mb: 0.5 }}
              onClick={() => navigate(`/search?q=${tag}`)}
            />
          ))}
        </Box>
        
        <Box mt={3}>
          <Grid container spacing={2}>
            <Grid item xs={12} sm={6} md={3}>
              <Typography variant="body2" color="text.secondary">
                Author: {selectedPackage.author}
              </Typography>
            </Grid>
            <Grid item xs={12} sm={6} md={3}>
              <Typography variant="body2" color="text.secondary">
                License: {selectedPackage.license}
              </Typography>
            </Grid>
            <Grid item xs={12} sm={6} md={3}>
              <Typography variant="body2" color="text.secondary">
                Downloads: {selectedPackage.download_count}
              </Typography>
            </Grid>
            <Grid item xs={12} sm={6} md={3}>
              <Typography variant="body2" color="text.secondary">
                Last Updated: {new Date(selectedPackage.updated_at).toLocaleDateString()}
              </Typography>
            </Grid>
          </Grid>
        </Box>
      </Paper>
      
      <Box sx={{ width: '100%' }}>
        <Box sx={{ borderBottom: 1, borderColor: 'divider' }}>
          <Tabs value={tabValue} onChange={handleTabChange} aria-label="package tabs">
            <Tab icon={<DescriptionIcon />} label="README" />
            <Tab icon={<CodeIcon />} label="Files" />
            <Tab icon={<HistoryIcon />} label="Versions" />
            <Tab icon={<SecurityIcon />} label="Security" />
          </Tabs>
        </Box>
        
        <TabPanel value={tabValue} index={0}>
          {selectedPackage.readme ? (
            <Box sx={{ p: 2, bgcolor: 'background.paper', borderRadius: 1 }}>
              <ReactMarkdown>{selectedPackage.readme}</ReactMarkdown>
            </Box>
          ) : (
            <Typography color="text.secondary">No README available for this package.</Typography>
          )}
        </TabPanel>
        
        <TabPanel value={tabValue} index={1}>
          {selectedPackage.files && selectedPackage.files.length > 0 ? (
            <List>
              {selectedPackage.files.map((file, index) => (
                <React.Fragment key={index}>
                  <ListItem>
                    <ListItemText
                      primary={file.path}
                      secondary={`${file.size} bytes`}
                    />
                  </ListItem>
                  {index < selectedPackage.files.length - 1 && <Divider />}
                </React.Fragment>
              ))}
            </List>
          ) : (
            <Typography color="text.secondary">No file listing available.</Typography>
          )}
        </TabPanel>
        
        <TabPanel value={tabValue} index={2}>
          {selectedPackage.versions && selectedPackage.versions.length > 0 ? (
            <List>
              {selectedPackage.versions.map((version, index) => (
                <React.Fragment key={index}>
                  <ListItem
                    secondaryAction={
                      <Button
                        size="small"
                        startIcon={<DownloadIcon />}
                        onClick={() => dispatch(downloadPackage(version.id))}
                      >
                        Download
                      </Button>
                    }
                  >
                    <ListItemText
                      primary={`v${version.version}`}
                      secondary={`Released on ${new Date(version.created_at).toLocaleDateString()}`}
                    />
                  </ListItem>
                  {index < selectedPackage.versions.length - 1 && <Divider />}
                </React.Fragment>
              ))}
            </List>
          ) : (
            <Typography color="text.secondary">No version history available.</Typography>
          )}
        </TabPanel>
        
        <TabPanel value={tabValue} index={3}>
          {scanResults ? (
            <Box>
              <Alert 
                severity={scanResults.passed ? 'success' : 'error'}
                sx={{ mb: 3 }}
              >
                {scanResults.passed ? 
                  'This package has passed security scanning.' : 
                  'This package has security issues that need attention.'
                }
              </Alert>
              
              <Typography variant="h6" gutterBottom>Scan Results</Typography>
              <Grid container spacing={2}>
                <Grid item xs={12} md={6}>
                  <Paper sx={{ p: 2 }}>
                    <Typography variant="subtitle2">Risk Score</Typography>
                    <Typography variant="h4" color={
                      scanResults.overall_risk_score > 75 ? 'error.main' :
                      scanResults.overall_risk_score > 50 ? 'warning.main' :
                      scanResults.overall_risk_score > 25 ? 'info.main' : 'success.main'
                    }>
                      {Math.round(scanResults.overall_risk_score)}%
                    </Typography>
                  </Paper>
                </Grid>
                <Grid item xs={12} md={6}>
                  <Paper sx={{ p: 2 }}>
                    <Typography variant="subtitle2">Issues Found</Typography>
                    <Box mt={1}>
                      {Object.entries(scanResults.summary).map(([severity, count]) => {
                        if (severity === 'total') return null;
                        return (
                          <Box key={severity} display="flex" justifyContent="space-between" mb={0.5}>
                            <Typography variant="body2" sx={{ textTransform: 'capitalize' }}>
                              {severity}:
                            </Typography>
                            <Typography variant="body2" fontWeight="bold">
                              {count}
                            </Typography>
                          </Box>
                        );
                      })}
                    </Box>
                  </Paper>
                </Grid>
              </Grid>
              
              <Box mt={3}>
                <Button 
                  variant="outlined" 
                  startIcon={<SecurityIcon />}
                  onClick={() => setTabValue(3)} // Reset to show scanner again
                >
                  Scan Again
                </Button>
              </Box>
            </Box>
          ) : (
            <SecurityScanner packageId={packageId} onScanComplete={handleScanComplete} />
          )}
        </TabPanel>
      </Box>
    </Container>
  );
};

export default PackageDetailPage;
