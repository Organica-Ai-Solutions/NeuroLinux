import React, { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useDispatch, useSelector } from 'react-redux';
import {
  Box,
  Typography,
  Card,
  CardContent,
  Grid,
  Button,
  Tabs,
  Tab,
  Chip,
  CircularProgress,
  Divider,
  List,
  ListItem,
  ListItemText,
  IconButton,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow
} from '@mui/material';
import {
  ArrowBack as ArrowBackIcon,
  Refresh as RefreshIcon,
  PowerSettingsNew as PowerIcon,
  Settings as SettingsIcon,
  Update as UpdateIcon,
  Check as CheckIcon,
  Close as CloseIcon,
  Warning as WarningIcon
} from '@mui/icons-material';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

import { fetchDeviceById } from '../store/slices/devicesSlice';
import { fetchTelemetry } from '../store/slices/telemetrySlice';
import { fetchUpdateHistory } from '../store/slices/updatesSlice';

// Mock data for telemetry chart
const generateMockTelemetry = (count) => {
  const data = [];
  for (let i = 0; i < count; i++) {
    data.push({
      time: new Date(Date.now() - (count - i) * 60000).toLocaleTimeString(),
      cpu: Math.floor(Math.random() * 30) + 10,
      memory: Math.floor(Math.random() * 40) + 20,
      disk: Math.floor(Math.random() * 20) + 5,
      temperature: Math.floor(Math.random() * 15) + 40,
    });
  }
  return data;
};

// Mock data for logs
const mockLogs = [
  { timestamp: '2025-10-20T08:00:00Z', level: 'INFO', message: 'Device started successfully' },
  { timestamp: '2025-10-20T08:01:15Z', level: 'INFO', message: 'Connected to NeuroGrid network' },
  { timestamp: '2025-10-20T08:05:22Z', level: 'WARNING', message: 'High CPU usage detected' },
  { timestamp: '2025-10-20T08:10:45Z', level: 'INFO', message: 'Processing task ID: 12345' },
  { timestamp: '2025-10-20T08:15:30Z', level: 'ERROR', message: 'Failed to connect to sensor: timeout' },
  { timestamp: '2025-10-20T08:20:10Z', level: 'INFO', message: 'Sensor reconnected successfully' },
  { timestamp: '2025-10-20T08:25:00Z', level: 'INFO', message: 'Task completed: ID 12345' },
  { timestamp: '2025-10-20T08:30:45Z', level: 'WARNING', message: 'Low disk space: 15% remaining' },
  { timestamp: '2025-10-20T08:35:22Z', level: 'INFO', message: 'Starting scheduled maintenance' },
  { timestamp: '2025-10-20T08:40:11Z', level: 'INFO', message: 'Maintenance completed successfully' },
];

function DeviceDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const dispatch = useDispatch();
  const { currentDevice, status } = useSelector((state) => state.devices);
  const { deviceTelemetry } = useSelector((state) => state.telemetry);
  const { updateHistory } = useSelector((state) => state.updates);
  
  const [tabValue, setTabValue] = useState(0);
  const [telemetryData, setTelemetryData] = useState([]);
  
  useEffect(() => {
    if (id) {
      dispatch(fetchDeviceById(id));
      dispatch(fetchTelemetry(id));
      dispatch(fetchUpdateHistory(id));
    }
    
    // For demo purposes, generate mock telemetry data
    setTelemetryData(generateMockTelemetry(30));
    
    // Simulate real-time telemetry updates
    const interval = setInterval(() => {
      setTelemetryData(prevData => {
        const newData = [...prevData.slice(1), {
          time: new Date().toLocaleTimeString(),
          cpu: Math.floor(Math.random() * 30) + 10,
          memory: Math.floor(Math.random() * 40) + 20,
          disk: Math.floor(Math.random() * 20) + 5,
          temperature: Math.floor(Math.random() * 15) + 40,
        }];
        return newData;
      });
    }, 5000);
    
    return () => clearInterval(interval);
  }, [dispatch, id]);
  
  const handleTabChange = (event, newValue) => {
    setTabValue(newValue);
  };
  
  const handleBack = () => {
    navigate('/devices');
  };
  
  const handleRefresh = () => {
    dispatch(fetchDeviceById(id));
    dispatch(fetchTelemetry(id));
  };
  
  const getStatusChip = (status) => {
    switch (status) {
      case 'online':
        return <Chip label="Online" color="success" size="small" icon={<CheckIcon />} />;
      case 'offline':
        return <Chip label="Offline" color="error" size="small" icon={<CloseIcon />} />;
      case 'error':
        return <Chip label="Error" color="error" size="small" icon={<CloseIcon />} />;
      default:
        return <Chip label={status} color="default" size="small" />;
    }
  };
  
  const getLogLevelIcon = (level) => {
    switch (level) {
      case 'INFO':
        return <CheckIcon color="info" />;
      case 'WARNING':
        return <WarningIcon color="warning" />;
      case 'ERROR':
        return <CloseIcon color="error" />;
      default:
        return null;
    }
  };
  
  if (status === 'loading') {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '50vh' }}>
        <CircularProgress />
      </Box>
    );
  }
  
  if (!currentDevice) {
    return (
      <Box>
        <Typography variant="h5" color="error">Device not found</Typography>
        <Button 
          variant="contained" 
          startIcon={<ArrowBackIcon />} 
          onClick={handleBack}
          sx={{ mt: 2 }}
        >
          Back to Devices
        </Button>
      </Box>
    );
  }
  
  return (
    <Box>
      {/* Header */}
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 3 }}>
        <Box sx={{ display: 'flex', alignItems: 'center' }}>
          <IconButton onClick={handleBack} sx={{ mr: 1 }}>
            <ArrowBackIcon />
          </IconButton>
          <Typography variant="h4">{currentDevice.name}</Typography>
          <Box sx={{ ml: 2 }}>
            {getStatusChip(currentDevice.status)}
          </Box>
        </Box>
        <Box>
          <Button
            variant="contained"
            color="primary"
            startIcon={<SettingsIcon />}
            sx={{ mr: 1 }}
            onClick={() => navigate(`/devices/${id}/edit`)}
          >
            Settings
          </Button>
          <Button
            variant="outlined"
            startIcon={<RefreshIcon />}
            onClick={handleRefresh}
          >
            Refresh
          </Button>
        </Box>
      </Box>
      
      {/* Device Info Cards */}
      <Grid container spacing={3} sx={{ mb: 3 }}>
        <Grid item xs={12} md={3}>
          <Card>
            <CardContent>
              <Typography color="textSecondary" gutterBottom>
                Device Type
              </Typography>
              <Typography variant="h6">
                {currentDevice.device_type}
              </Typography>
            </CardContent>
          </Card>
        </Grid>
        <Grid item xs={12} md={3}>
          <Card>
            <CardContent>
              <Typography color="textSecondary" gutterBottom>
                IP Address
              </Typography>
              <Typography variant="h6">
                {currentDevice.ip_address || 'N/A'}
              </Typography>
            </CardContent>
          </Card>
        </Grid>
        <Grid item xs={12} md={3}>
          <Card>
            <CardContent>
              <Typography color="textSecondary" gutterBottom>
                Location
              </Typography>
              <Typography variant="h6">
                {currentDevice.location || 'N/A'}
              </Typography>
            </CardContent>
          </Card>
        </Grid>
        <Grid item xs={12} md={3}>
          <Card>
            <CardContent>
              <Typography color="textSecondary" gutterBottom>
                Last Seen
              </Typography>
              <Typography variant="h6">
                {new Date(currentDevice.last_seen).toLocaleString()}
              </Typography>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
      
      {/* Tabs */}
      <Box sx={{ width: '100%', mb: 3 }}>
        <Box sx={{ borderBottom: 1, borderColor: 'divider' }}>
          <Tabs value={tabValue} onChange={handleTabChange} aria-label="device tabs">
            <Tab label="Telemetry" />
            <Tab label="Logs" />
            <Tab label="Updates" />
            <Tab label="Configuration" />
          </Tabs>
        </Box>
        
        {/* Telemetry Tab */}
        {tabValue === 0 && (
          <Box sx={{ py: 3 }}>
            <Grid container spacing={3}>
              <Grid item xs={12}>
                <Card>
                  <CardContent>
                    <Typography variant="h6" gutterBottom>
                      System Metrics
                    </Typography>
                    <Box sx={{ height: 300 }}>
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={telemetryData}>
                          <CartesianGrid strokeDasharray="3 3" />
                          <XAxis dataKey="time" />
                          <YAxis />
                          <Tooltip />
                          <Line type="monotone" dataKey="cpu" stroke="#8884d8" name="CPU %" />
                          <Line type="monotone" dataKey="memory" stroke="#82ca9d" name="Memory %" />
                          <Line type="monotone" dataKey="disk" stroke="#ffc658" name="Disk %" />
                          <Line type="monotone" dataKey="temperature" stroke="#ff8042" name="Temperature °C" />
                        </LineChart>
                      </ResponsiveContainer>
                    </Box>
                  </CardContent>
                </Card>
              </Grid>
              
              <Grid item xs={12} md={6}>
                <Card>
                  <CardContent>
                    <Typography variant="h6" gutterBottom>
                      CPU & Memory
                    </Typography>
                    <Grid container spacing={2}>
                      <Grid item xs={6}>
                        <Box sx={{ position: 'relative', display: 'inline-flex', flexDirection: 'column', alignItems: 'center' }}>
                          <CircularProgress 
                            variant="determinate" 
                            value={telemetryData[telemetryData.length - 1]?.cpu || 0} 
                            size={100}
                            thickness={5}
                            sx={{ color: '#8884d8' }}
                          />
                          <Box
                            sx={{
                              top: 0,
                              left: 0,
                              bottom: 0,
                              right: 0,
                              position: 'absolute',
                              display: 'flex',
                              alignItems: 'center',
                              justifyContent: 'center',
                            }}
                          >
                            <Typography variant="h6" component="div">
                              {`${telemetryData[telemetryData.length - 1]?.cpu || 0}%`}
                            </Typography>
                          </Box>
                          <Typography variant="body1" sx={{ mt: 1 }}>
                            CPU
                          </Typography>
                        </Box>
                      </Grid>
                      <Grid item xs={6}>
                        <Box sx={{ position: 'relative', display: 'inline-flex', flexDirection: 'column', alignItems: 'center' }}>
                          <CircularProgress 
                            variant="determinate" 
                            value={telemetryData[telemetryData.length - 1]?.memory || 0} 
                            size={100}
                            thickness={5}
                            sx={{ color: '#82ca9d' }}
                          />
                          <Box
                            sx={{
                              top: 0,
                              left: 0,
                              bottom: 0,
                              right: 0,
                              position: 'absolute',
                              display: 'flex',
                              alignItems: 'center',
                              justifyContent: 'center',
                            }}
                          >
                            <Typography variant="h6" component="div">
                              {`${telemetryData[telemetryData.length - 1]?.memory || 0}%`}
                            </Typography>
                          </Box>
                          <Typography variant="body1" sx={{ mt: 1 }}>
                            Memory
                          </Typography>
                        </Box>
                      </Grid>
                    </Grid>
                  </CardContent>
                </Card>
              </Grid>
              
              <Grid item xs={12} md={6}>
                <Card>
                  <CardContent>
                    <Typography variant="h6" gutterBottom>
                      Disk & Temperature
                    </Typography>
                    <Grid container spacing={2}>
                      <Grid item xs={6}>
                        <Box sx={{ position: 'relative', display: 'inline-flex', flexDirection: 'column', alignItems: 'center' }}>
                          <CircularProgress 
                            variant="determinate" 
                            value={telemetryData[telemetryData.length - 1]?.disk || 0} 
                            size={100}
                            thickness={5}
                            sx={{ color: '#ffc658' }}
                          />
                          <Box
                            sx={{
                              top: 0,
                              left: 0,
                              bottom: 0,
                              right: 0,
                              position: 'absolute',
                              display: 'flex',
                              alignItems: 'center',
                              justifyContent: 'center',
                            }}
                          >
                            <Typography variant="h6" component="div">
                              {`${telemetryData[telemetryData.length - 1]?.disk || 0}%`}
                            </Typography>
                          </Box>
                          <Typography variant="body1" sx={{ mt: 1 }}>
                            Disk
                          </Typography>
                        </Box>
                      </Grid>
                      <Grid item xs={6}>
                        <Box sx={{ position: 'relative', display: 'inline-flex', flexDirection: 'column', alignItems: 'center' }}>
                          <CircularProgress 
                            variant="determinate" 
                            value={(telemetryData[telemetryData.length - 1]?.temperature || 0) / 100 * 100} 
                            size={100}
                            thickness={5}
                            sx={{ color: '#ff8042' }}
                          />
                          <Box
                            sx={{
                              top: 0,
                              left: 0,
                              bottom: 0,
                              right: 0,
                              position: 'absolute',
                              display: 'flex',
                              alignItems: 'center',
                              justifyContent: 'center',
                            }}
                          >
                            <Typography variant="h6" component="div">
                              {`${telemetryData[telemetryData.length - 1]?.temperature || 0}°C`}
                            </Typography>
                          </Box>
                          <Typography variant="body1" sx={{ mt: 1 }}>
                            Temperature
                          </Typography>
                        </Box>
                      </Grid>
                    </Grid>
                  </CardContent>
                </Card>
              </Grid>
            </Grid>
          </Box>
        )}
        
        {/* Logs Tab */}
        {tabValue === 1 && (
          <Box sx={{ py: 3 }}>
            <Card>
              <CardContent>
                <Typography variant="h6" gutterBottom>
                  System Logs
                </Typography>
                <TableContainer component={Paper}>
                  <Table>
                    <TableHead>
                      <TableRow>
                        <TableCell>Timestamp</TableCell>
                        <TableCell>Level</TableCell>
                        <TableCell>Message</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {mockLogs.map((log, index) => (
                        <TableRow key={index}>
                          <TableCell>{new Date(log.timestamp).toLocaleString()}</TableCell>
                          <TableCell>
                            <Box sx={{ display: 'flex', alignItems: 'center' }}>
                              {getLogLevelIcon(log.level)}
                              <Typography sx={{ ml: 1 }}>{log.level}</Typography>
                            </Box>
                          </TableCell>
                          <TableCell>{log.message}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              </CardContent>
            </Card>
          </Box>
        )}
        
        {/* Updates Tab */}
        {tabValue === 2 && (
          <Box sx={{ py: 3 }}>
            <Grid container spacing={3}>
              <Grid item xs={12}>
                <Card>
                  <CardContent>
                    <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
                      <Typography variant="h6">
                        Available Updates
                      </Typography>
                      <Button
                        variant="contained"
                        color="primary"
                        startIcon={<UpdateIcon />}
                      >
                        Check for Updates
                      </Button>
                    </Box>
                    <List>
                      <ListItem>
                        <ListItemText 
                          primary="NeuroKernel v2.1.0" 
                          secondary="Security update with improved resource management"
                        />
                        <Button variant="contained" color="primary" size="small">
                          Install
                        </Button>
                      </ListItem>
                      <Divider />
                      <ListItem>
                        <ListItemText 
                          primary="NeuroGrid Client v1.3.5" 
                          secondary="Performance improvements and bug fixes"
                        />
                        <Button variant="contained" color="primary" size="small">
                          Install
                        </Button>
                      </ListItem>
                    </List>
                  </CardContent>
                </Card>
              </Grid>
              
              <Grid item xs={12}>
                <Card>
                  <CardContent>
                    <Typography variant="h6" gutterBottom>
                      Update History
                    </Typography>
                    <TableContainer>
                      <Table>
                        <TableHead>
                          <TableRow>
                            <TableCell>Date</TableCell>
                            <TableCell>Version</TableCell>
                            <TableCell>Description</TableCell>
                            <TableCell>Status</TableCell>
                          </TableRow>
                        </TableHead>
                        <TableBody>
                          <TableRow>
                            <TableCell>2025-10-15 14:30:22</TableCell>
                            <TableCell>NeuroKernel v2.0.0</TableCell>
                            <TableCell>Major update with new features</TableCell>
                            <TableCell><Chip label="Success" color="success" size="small" /></TableCell>
                          </TableRow>
                          <TableRow>
                            <TableCell>2025-10-01 09:15:45</TableCell>
                            <TableCell>NeuroGrid Client v1.3.0</TableCell>
                            <TableCell>Added support for new mesh protocol</TableCell>
                            <TableCell><Chip label="Success" color="success" size="small" /></TableCell>
                          </TableRow>
                          <TableRow>
                            <TableCell>2025-09-22 16:45:12</TableCell>
                            <TableCell>NeuroKernel v1.9.5</TableCell>
                            <TableCell>Security patches and bug fixes</TableCell>
                            <TableCell><Chip label="Success" color="success" size="small" /></TableCell>
                          </TableRow>
                        </TableBody>
                      </Table>
                    </TableContainer>
                  </CardContent>
                </Card>
              </Grid>
            </Grid>
          </Box>
        )}
        
        {/* Configuration Tab */}
        {tabValue === 3 && (
          <Box sx={{ py: 3 }}>
            <Card>
              <CardContent>
                <Typography variant="h6" gutterBottom>
                  Device Configuration
                </Typography>
                <Typography variant="body2" color="text.secondary" paragraph>
                  This section allows you to view and edit the device's configuration.
                </Typography>
                
                <List>
                  <ListItem>
                    <ListItemText 
                      primary="Device Name" 
                      secondary={currentDevice.name}
                    />
                    <IconButton>
                      <EditIcon />
                    </IconButton>
                  </ListItem>
                  <Divider />
                  <ListItem>
                    <ListItemText 
                      primary="Device Type" 
                      secondary={currentDevice.device_type}
                    />
                    <IconButton>
                      <EditIcon />
                    </IconButton>
                  </ListItem>
                  <Divider />
                  <ListItem>
                    <ListItemText 
                      primary="Location" 
                      secondary={currentDevice.location || 'Not set'}
                    />
                    <IconButton>
                      <EditIcon />
                    </IconButton>
                  </ListItem>
                  <Divider />
                  <ListItem>
                    <ListItemText 
                      primary="IP Address" 
                      secondary={currentDevice.ip_address || 'Not set'}
                    />
                    <IconButton>
                      <EditIcon />
                    </IconButton>
                  </ListItem>
                  <Divider />
                  <ListItem>
                    <ListItemText 
                      primary="Auto-Update" 
                      secondary="Enabled"
                    />
                    <IconButton>
                      <EditIcon />
                    </IconButton>
                  </ListItem>
                  <Divider />
                  <ListItem>
                    <ListItemText 
                      primary="Telemetry Interval" 
                      secondary="60 seconds"
                    />
                    <IconButton>
                      <EditIcon />
                    </IconButton>
                  </ListItem>
                </List>
                
                <Box sx={{ mt: 3, display: 'flex', justifyContent: 'flex-end' }}>
                  <Button
                    variant="contained"
                    color="primary"
                    startIcon={<PowerIcon />}
                    sx={{ mr: 2 }}
                  >
                    Restart Device
                  </Button>
                  <Button
                    variant="outlined"
                    color="error"
                    startIcon={<PowerIcon />}
                  >
                    Shutdown Device
                  </Button>
                </Box>
              </CardContent>
            </Card>
          </Box>
        )}
      </Box>
    </Box>
  );
}

export default DeviceDetail;
