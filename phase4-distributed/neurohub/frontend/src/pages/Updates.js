import React, { useEffect, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import {
  Box,
  Typography,
  Grid,
  Card,
  CardContent,
  Button,
  Tabs,
  Tab,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Paper,
  Chip,
  IconButton,
  Dialog,
  DialogActions,
  DialogContent,
  DialogContentText,
  DialogTitle,
  TextField,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  Checkbox,
  ListItemText,
  OutlinedInput,
  CircularProgress,
  Divider,
  List,
  ListItem,
  ListItemIcon,
  ListItemSecondaryAction,
  Switch
} from '@mui/material';
import {
  Refresh as RefreshIcon,
  CloudUpload as CloudUploadIcon,
  CloudDownload as CloudDownloadIcon,
  Check as CheckIcon,
  Close as CloseIcon,
  Warning as WarningIcon,
  Info as InfoIcon,
  Update as UpdateIcon,
  SystemUpdate as SystemUpdateIcon,
  History as HistoryIcon
} from '@mui/icons-material';

import { fetchDevices } from '../store/slices/devicesSlice';
import { fetchAvailableUpdates, deployUpdate, fetchUpdateHistory } from '../store/slices/updatesSlice';

// Mock data for available updates
const mockAvailableUpdates = [
  {
    id: 1,
    name: 'NeuroKernel v2.1.0',
    type: 'system',
    description: 'Security update with improved resource management',
    version: '2.1.0',
    releaseDate: '2025-10-18',
    size: '15.4 MB',
    priority: 'high',
    changelog: [
      'Fixed security vulnerability in IPC module',
      'Improved CPU and memory resource management',
      'Added support for new sensor types',
      'Enhanced logging and monitoring capabilities'
    ]
  },
  {
    id: 2,
    name: 'NeuroGrid Client v1.3.5',
    type: 'component',
    description: 'Performance improvements and bug fixes',
    version: '1.3.5',
    releaseDate: '2025-10-17',
    size: '8.2 MB',
    priority: 'medium',
    changelog: [
      'Improved P2P connection stability',
      'Reduced latency in mesh network communications',
      'Fixed issue with DHT key-value storage',
      'Added new metrics for network performance'
    ]
  },
  {
    id: 3,
    name: 'NeuroForge SDK v0.9.2',
    type: 'development',
    description: 'New developer tools and templates',
    version: '0.9.2',
    releaseDate: '2025-10-15',
    size: '22.7 MB',
    priority: 'low',
    changelog: [
      'Added new agent templates',
      'Improved code generation tools',
      'Updated documentation with new examples',
      'Fixed compatibility issues with latest NeuroKernel'
    ]
  }
];

// Mock data for update history
const mockUpdateHistory = [
  {
    id: 101,
    name: 'NeuroKernel v2.0.0',
    version: '2.0.0',
    date: '2025-10-01',
    status: 'success',
    devices: ['Device 1', 'Device 2', 'Device 3'],
    description: 'Major update with new features'
  },
  {
    id: 102,
    name: 'NeuroGrid Client v1.3.0',
    version: '1.3.0',
    date: '2025-09-15',
    status: 'success',
    devices: ['Device 1', 'Device 2'],
    description: 'Added support for new mesh protocol'
  },
  {
    id: 103,
    name: 'NeuroForge SDK v0.9.0',
    version: '0.9.0',
    date: '2025-09-01',
    status: 'failed',
    devices: ['Device 3'],
    description: 'Initial SDK release'
  },
  {
    id: 104,
    name: 'NeuroKernel v1.9.5',
    version: '1.9.5',
    date: '2025-08-15',
    status: 'success',
    devices: ['Device 1', 'Device 2', 'Device 3'],
    description: 'Security patches and bug fixes'
  }
];

function Updates() {
  const dispatch = useDispatch();
  const { devices } = useSelector((state) => state.devices);
  const { availableUpdates, updateHistory, status, error } = useSelector((state) => state.updates);
  
  const [tabValue, setTabValue] = useState(0);
  const [openDeployDialog, setOpenDeployDialog] = useState(false);
  const [openDetailDialog, setOpenDetailDialog] = useState(false);
  const [selectedUpdate, setSelectedUpdate] = useState(null);
  const [selectedDevices, setSelectedDevices] = useState([]);
  const [autoUpdateSettings, setAutoUpdateSettings] = useState({
    enabled: true,
    schedule: 'daily',
    time: '02:00',
    onlySecurityUpdates: false
  });
  
  useEffect(() => {
    dispatch(fetchDevices());
    // In a real app, these would fetch real data
    // dispatch(fetchAvailableUpdates());
    // dispatch(fetchUpdateHistory());
  }, [dispatch]);
  
  const handleTabChange = (event, newValue) => {
    setTabValue(newValue);
  };
  
  const handleRefresh = () => {
    dispatch(fetchDevices());
    // dispatch(fetchAvailableUpdates());
    // dispatch(fetchUpdateHistory());
  };
  
  const handleDeployDialogOpen = (update) => {
    setSelectedUpdate(update);
    setOpenDeployDialog(true);
  };
  
  const handleDeployDialogClose = () => {
    setOpenDeployDialog(false);
    setSelectedDevices([]);
  };
  
  const handleDetailDialogOpen = (update) => {
    setSelectedUpdate(update);
    setOpenDetailDialog(true);
  };
  
  const handleDetailDialogClose = () => {
    setOpenDetailDialog(false);
  };
  
  const handleDeviceSelectionChange = (event) => {
    setSelectedDevices(event.target.value);
  };
  
  const handleDeploy = () => {
    if (selectedUpdate && selectedDevices.length > 0) {
      dispatch(deployUpdate({
        updateId: selectedUpdate.id,
        deviceIds: selectedDevices
      }));
      handleDeployDialogClose();
    }
  };
  
  const handleAutoUpdateSettingChange = (event) => {
    const { name, value, checked } = event.target;
    setAutoUpdateSettings(prev => ({
      ...prev,
      [name]: name === 'enabled' || name === 'onlySecurityUpdates' ? checked : value
    }));
  };
  
  const getStatusChip = (status) => {
    switch (status) {
      case 'success':
        return <Chip label="Success" color="success" size="small" icon={<CheckIcon />} />;
      case 'failed':
        return <Chip label="Failed" color="error" size="small" icon={<CloseIcon />} />;
      case 'in_progress':
        return <Chip label="In Progress" color="primary" size="small" icon={<CloudUploadIcon />} />;
      case 'pending':
        return <Chip label="Pending" color="warning" size="small" icon={<WarningIcon />} />;
      default:
        return <Chip label={status} color="default" size="small" />;
    }
  };
  
  const getPriorityChip = (priority) => {
    switch (priority) {
      case 'high':
        return <Chip label="High" color="error" size="small" />;
      case 'medium':
        return <Chip label="Medium" color="warning" size="small" />;
      case 'low':
        return <Chip label="Low" color="info" size="small" />;
      default:
        return <Chip label={priority} color="default" size="small" />;
    }
  };
  
  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 3 }}>
        <Typography variant="h4">Updates</Typography>
        <Button
          variant="outlined"
          startIcon={<RefreshIcon />}
          onClick={handleRefresh}
        >
          Refresh
        </Button>
      </Box>
      
      <Box sx={{ width: '100%', mb: 3 }}>
        <Box sx={{ borderBottom: 1, borderColor: 'divider' }}>
          <Tabs value={tabValue} onChange={handleTabChange} aria-label="update tabs">
            <Tab label="Available Updates" />
            <Tab label="Update History" />
            <Tab label="Settings" />
          </Tabs>
        </Box>
        
        {/* Available Updates Tab */}
        {tabValue === 0 && (
          <Box sx={{ py: 3 }}>
            <Grid container spacing={3}>
              {mockAvailableUpdates.map((update) => (
                <Grid item xs={12} key={update.id}>
                  <Card>
                    <CardContent>
                      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                        <Box>
                          <Box sx={{ display: 'flex', alignItems: 'center', mb: 1 }}>
                            <Typography variant="h6" component="div">
                              {update.name}
                            </Typography>
                            <Box sx={{ ml: 2 }}>
                              {getPriorityChip(update.priority)}
                            </Box>
                          </Box>
                          <Typography variant="body2" color="text.secondary" gutterBottom>
                            {update.description}
                          </Typography>
                          <Box sx={{ mt: 2 }}>
                            <Typography variant="body2" component="span" sx={{ mr: 2 }}>
                              <strong>Version:</strong> {update.version}
                            </Typography>
                            <Typography variant="body2" component="span" sx={{ mr: 2 }}>
                              <strong>Released:</strong> {update.releaseDate}
                            </Typography>
                            <Typography variant="body2" component="span">
                              <strong>Size:</strong> {update.size}
                            </Typography>
                          </Box>
                        </Box>
                        <Box>
                          <Button
                            variant="outlined"
                            onClick={() => handleDetailDialogOpen(update)}
                            sx={{ mr: 1 }}
                          >
                            Details
                          </Button>
                          <Button
                            variant="contained"
                            color="primary"
                            startIcon={<CloudDownloadIcon />}
                            onClick={() => handleDeployDialogOpen(update)}
                          >
                            Deploy
                          </Button>
                        </Box>
                      </Box>
                    </CardContent>
                  </Card>
                </Grid>
              ))}
              
              {mockAvailableUpdates.length === 0 && (
                <Grid item xs={12}>
                  <Card>
                    <CardContent sx={{ textAlign: 'center', py: 5 }}>
                      <InfoIcon sx={{ fontSize: 48, color: 'info.main', mb: 2 }} />
                      <Typography variant="h6">
                        No updates available
                      </Typography>
                      <Typography variant="body2" color="text.secondary">
                        Your system is up to date.
                      </Typography>
                      <Button
                        variant="contained"
                        startIcon={<RefreshIcon />}
                        sx={{ mt: 2 }}
                        onClick={handleRefresh}
                      >
                        Check for Updates
                      </Button>
                    </CardContent>
                  </Card>
                </Grid>
              )}
            </Grid>
          </Box>
        )}
        
        {/* Update History Tab */}
        {tabValue === 1 && (
          <Box sx={{ py: 3 }}>
            <TableContainer component={Paper}>
              <Table>
                <TableHead>
                  <TableRow>
                    <TableCell>Update</TableCell>
                    <TableCell>Version</TableCell>
                    <TableCell>Date</TableCell>
                    <TableCell>Status</TableCell>
                    <TableCell>Devices</TableCell>
                    <TableCell>Description</TableCell>
                    <TableCell align="right">Actions</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {mockUpdateHistory.map((update) => (
                    <TableRow key={update.id}>
                      <TableCell>{update.name}</TableCell>
                      <TableCell>{update.version}</TableCell>
                      <TableCell>{update.date}</TableCell>
                      <TableCell>{getStatusChip(update.status)}</TableCell>
                      <TableCell>{update.devices.length}</TableCell>
                      <TableCell>{update.description}</TableCell>
                      <TableCell align="right">
                        <IconButton color="primary" onClick={() => handleDetailDialogOpen(update)}>
                          <InfoIcon />
                        </IconButton>
                      </TableCell>
                    </TableRow>
                  ))}
                  
                  {mockUpdateHistory.length === 0 && (
                    <TableRow>
                      <TableCell colSpan={7} align="center">
                        No update history found
                      </TableCell>
                    </TableRow>
                  )}
                </TableBody>
              </Table>
            </TableContainer>
          </Box>
        )}
        
        {/* Settings Tab */}
        {tabValue === 2 && (
          <Box sx={{ py: 3 }}>
            <Card>
              <CardContent>
                <Typography variant="h6" gutterBottom>
                  Automatic Updates
                </Typography>
                
                <List>
                  <ListItem>
                    <ListItemIcon>
                      <UpdateIcon />
                    </ListItemIcon>
                    <ListItemText 
                      primary="Enable Automatic Updates" 
                      secondary="Automatically download and install updates"
                    />
                    <ListItemSecondaryAction>
                      <Switch
                        edge="end"
                        name="enabled"
                        checked={autoUpdateSettings.enabled}
                        onChange={handleAutoUpdateSettingChange}
                      />
                    </ListItemSecondaryAction>
                  </ListItem>
                  
                  <Divider />
                  
                  <ListItem>
                    <ListItemIcon>
                      <HistoryIcon />
                    </ListItemIcon>
                    <ListItemText 
                      primary="Update Schedule" 
                      secondary="When to check for and install updates"
                    />
                    <ListItemSecondaryAction>
                      <FormControl sx={{ minWidth: 120 }}>
                        <Select
                          name="schedule"
                          value={autoUpdateSettings.schedule}
                          onChange={handleAutoUpdateSettingChange}
                          disabled={!autoUpdateSettings.enabled}
                          size="small"
                        >
                          <MenuItem value="daily">Daily</MenuItem>
                          <MenuItem value="weekly">Weekly</MenuItem>
                          <MenuItem value="monthly">Monthly</MenuItem>
                        </Select>
                      </FormControl>
                    </ListItemSecondaryAction>
                  </ListItem>
                  
                  <Divider />
                  
                  <ListItem>
                    <ListItemIcon>
                      <SystemUpdateIcon />
                    </ListItemIcon>
                    <ListItemText 
                      primary="Update Time" 
                      secondary="Time of day to install updates"
                    />
                    <ListItemSecondaryAction>
                      <TextField
                        name="time"
                        type="time"
                        value={autoUpdateSettings.time}
                        onChange={handleAutoUpdateSettingChange}
                        disabled={!autoUpdateSettings.enabled}
                        size="small"
                        InputLabelProps={{
                          shrink: true,
                        }}
                        inputProps={{
                          step: 300, // 5 min
                        }}
                      />
                    </ListItemSecondaryAction>
                  </ListItem>
                  
                  <Divider />
                  
                  <ListItem>
                    <ListItemIcon>
                      <WarningIcon />
                    </ListItemIcon>
                    <ListItemText 
                      primary="Security Updates Only" 
                      secondary="Only install security-related updates automatically"
                    />
                    <ListItemSecondaryAction>
                      <Switch
                        edge="end"
                        name="onlySecurityUpdates"
                        checked={autoUpdateSettings.onlySecurityUpdates}
                        onChange={handleAutoUpdateSettingChange}
                        disabled={!autoUpdateSettings.enabled}
                      />
                    </ListItemSecondaryAction>
                  </ListItem>
                </List>
                
                <Box sx={{ mt: 3, display: 'flex', justifyContent: 'flex-end' }}>
                  <Button
                    variant="contained"
                    color="primary"
                  >
                    Save Settings
                  </Button>
                </Box>
              </CardContent>
            </Card>
          </Box>
        )}
      </Box>
      
      {/* Deploy Update Dialog */}
      <Dialog open={openDeployDialog} onClose={handleDeployDialogClose} maxWidth="sm" fullWidth>
        <DialogTitle>Deploy Update</DialogTitle>
        <DialogContent>
          <DialogContentText sx={{ mb: 2 }}>
            Select the devices to deploy the update <strong>{selectedUpdate?.name}</strong> to:
          </DialogContentText>
          
          <FormControl fullWidth sx={{ mb: 2 }}>
            <InputLabel id="device-select-label">Devices</InputLabel>
            <Select
              labelId="device-select-label"
              id="device-select"
              multiple
              value={selectedDevices}
              onChange={handleDeviceSelectionChange}
              input={<OutlinedInput label="Devices" />}
              renderValue={(selected) => selected.join(', ')}
            >
              {devices && devices.map((device) => (
                <MenuItem key={device.id} value={device.name}>
                  <Checkbox checked={selectedDevices.indexOf(device.name) > -1} />
                  <ListItemText primary={device.name} />
                </MenuItem>
              ))}
              {!devices || devices.length === 0 ? (
                <MenuItem disabled>No devices available</MenuItem>
              ) : null}
            </Select>
          </FormControl>
          
          <Typography variant="body2" color="text.secondary">
            The update will be deployed to the selected devices. This process may take several minutes and may require a device restart.
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={handleDeployDialogClose}>Cancel</Button>
          <Button 
            onClick={handleDeploy} 
            variant="contained" 
            color="primary"
            disabled={selectedDevices.length === 0}
          >
            Deploy
          </Button>
        </DialogActions>
      </Dialog>
      
      {/* Update Details Dialog */}
      <Dialog open={openDetailDialog} onClose={handleDetailDialogClose} maxWidth="md" fullWidth>
        <DialogTitle>{selectedUpdate?.name}</DialogTitle>
        <DialogContent>
          <Typography variant="subtitle1" gutterBottom>
            {selectedUpdate?.description}
          </Typography>
          
          <Grid container spacing={2} sx={{ mt: 1 }}>
            <Grid item xs={12} sm={6} md={3}>
              <Typography variant="body2" color="text.secondary">
                Version
              </Typography>
              <Typography variant="body1">
                {selectedUpdate?.version}
              </Typography>
            </Grid>
            <Grid item xs={12} sm={6} md={3}>
              <Typography variant="body2" color="text.secondary">
                Release Date
              </Typography>
              <Typography variant="body1">
                {selectedUpdate?.releaseDate}
              </Typography>
            </Grid>
            <Grid item xs={12} sm={6} md={3}>
              <Typography variant="body2" color="text.secondary">
                Size
              </Typography>
              <Typography variant="body1">
                {selectedUpdate?.size}
              </Typography>
            </Grid>
            <Grid item xs={12} sm={6} md={3}>
              <Typography variant="body2" color="text.secondary">
                Priority
              </Typography>
              <Typography variant="body1">
                {selectedUpdate?.priority && getPriorityChip(selectedUpdate.priority)}
              </Typography>
            </Grid>
          </Grid>
          
          <Typography variant="h6" sx={{ mt: 3, mb: 1 }}>
            Changelog
          </Typography>
          
          {selectedUpdate?.changelog && (
            <List>
              {selectedUpdate.changelog.map((item, index) => (
                <ListItem key={index}>
                  <ListItemIcon>
                    <CheckIcon color="success" />
                  </ListItemIcon>
                  <ListItemText primary={item} />
                </ListItem>
              ))}
            </List>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={handleDetailDialogClose}>Close</Button>
          {tabValue === 0 && (
            <Button 
              onClick={() => {
                handleDetailDialogClose();
                handleDeployDialogOpen(selectedUpdate);
              }} 
              variant="contained" 
              color="primary"
              startIcon={<CloudDownloadIcon />}
            >
              Deploy
            </Button>
          )}
        </DialogActions>
      </Dialog>
    </Box>
  );
}

export default Updates;
