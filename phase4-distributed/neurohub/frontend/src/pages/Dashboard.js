import React, { useEffect, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { Link } from 'react-router-dom';
import { 
  Box, 
  Grid, 
  Card, 
  CardContent, 
  Typography, 
  CircularProgress,
  Button,
  CardHeader,
  Avatar,
  IconButton,
  Divider,
  List,
  ListItem,
  ListItemText,
  ListItemAvatar
} from '@mui/material';
import { 
  MoreVert as MoreVertIcon,
  Memory as MemoryIcon,
  Storage as StorageIcon,
  Speed as SpeedIcon,
  Router as RouterIcon,
  Check as CheckIcon,
  Warning as WarningIcon,
  Error as ErrorIcon,
  Psychology as PsychologyIcon,
  Devices as DevicesIcon
} from '@mui/icons-material';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

import { fetchDevices } from '../store/slices/devicesSlice';
import { fetchSystemMetrics } from '../store/slices/telemetrySlice';

// Mock data for the charts
const generateMockData = (count) => {
  const data = [];
  for (let i = 0; i < count; i++) {
    data.push({
      time: new Date(Date.now() - (count - i) * 60000).toLocaleTimeString(),
      cpu: Math.floor(Math.random() * 30) + 10,
      memory: Math.floor(Math.random() * 40) + 20,
      network: Math.floor(Math.random() * 50) + 30,
    });
  }
  return data;
};

const StatusCard = ({ title, value, icon, color }) => (
  <Card>
    <CardContent sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
      <Box>
        <Typography variant="body2" color="text.secondary">
          {title}
        </Typography>
        <Typography variant="h4" component="div" sx={{ fontWeight: 'bold', mt: 1 }}>
          {value}
        </Typography>
      </Box>
      <Avatar sx={{ bgcolor: color, width: 56, height: 56 }}>
        {icon}
      </Avatar>
    </CardContent>
  </Card>
);

function Dashboard() {
  const dispatch = useDispatch();
  const { devices } = useSelector((state) => state.devices);
  const { systemMetrics } = useSelector((state) => state.telemetry);
  const [chartData, setChartData] = useState(generateMockData(30));
  const [cosmosStatus, setCosmosStatus] = useState({ mode: 'unknown', reason: false });
  
  useEffect(() => {
    dispatch(fetchDevices());
    dispatch(fetchSystemMetrics());
    
    // Fetch Cosmos stack status
    const host = window.location.hostname || 'localhost';
    fetch(`http://${host}:8009/status`).then(r => r.ok ? r.json() : {}).then(d => {
      setCosmosStatus({ mode: d.mode || 'offline', reason: d.cosmos_stack?.reason?.available || false });
    }).catch(() => setCosmosStatus({ mode: 'offline', reason: false }));
    
    // Simulate real-time data updates
    const interval = setInterval(() => {
      setChartData(prevData => {
        const newData = [...prevData.slice(1), {
          time: new Date().toLocaleTimeString(),
          cpu: Math.floor(Math.random() * 30) + 10,
          memory: Math.floor(Math.random() * 40) + 20,
          network: Math.floor(Math.random() * 50) + 30,
        }];
        return newData;
      });
    }, 5000);
    
    return () => clearInterval(interval);
  }, [dispatch]);
  
  const getStatusIcon = (status) => {
    switch (status) {
      case 'online':
        return <CheckIcon sx={{ color: 'success.main' }} />;
      case 'warning':
        return <WarningIcon sx={{ color: 'warning.main' }} />;
      case 'error':
      case 'offline':
        return <ErrorIcon sx={{ color: 'error.main' }} />;
      default:
        return null;
    }
  };
  
  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Dashboard
      </Typography>
      
      <Grid container spacing={3}>
        {/* Status Cards */}
        <Grid item xs={12} sm={6} md={3}>
          <StatusCard 
            title="Active Devices" 
            value={devices?.filter(d => d.status === 'online').length || 0} 
            icon={<DevicesIcon />} 
            color="primary.main" 
          />
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          <StatusCard 
            title="CPU Usage" 
            value={`${systemMetrics?.cpu_usage || 0}%`} 
            icon={<MemoryIcon />} 
            color="secondary.main" 
          />
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          <StatusCard 
            title="Memory Usage" 
            value={`${systemMetrics?.memory_usage || 0}%`} 
            icon={<StorageIcon />} 
            color="warning.main" 
          />
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          <StatusCard 
            title="Network Traffic" 
            value={`${systemMetrics?.network_traffic || 0} MB/s`} 
            icon={<RouterIcon />} 
            color="info.main" 
          />
        </Grid>
        
        {/* Cosmos Cookoff Card */}
        <Grid item xs={12} md={6}>
          <Card sx={{ height: '100%' }}>
            <CardHeader 
              title="Cosmos Cookoff" 
              subheader="Reason 2 • Predict 2.5 • Transfer 2.5"
              avatar={
                <Avatar sx={{ bgcolor: cosmosStatus.reason ? 'success.main' : 'grey.500' }}>
                  <PsychologyIcon />
                </Avatar>
              }
              action={
                <Button size="small" color="primary" component={Link} to="/cosmos">
                  Open
                </Button>
              }
            />
            <Divider />
            <CardContent>
              <Typography variant="body2" color="text.secondary">
                Natural language → Cosmos Reason 2 → NIS PINN → xArm
              </Typography>
              <Box sx={{ mt: 2, display: 'flex', gap: 1, flexWrap: 'wrap' }}>
                <Typography variant="caption" color={cosmosStatus.reason ? 'success.main' : 'text.secondary'}>
                  Reason: {cosmosStatus.reason ? 'Online' : 'Offline'}
                </Typography>
                <Typography variant="caption" color="text.secondary">
                  Mode: {cosmosStatus.mode}
                </Typography>
              </Box>
            </CardContent>
          </Card>
        </Grid>
        
        {/* System Performance Chart */}
        <Grid item xs={12} md={8}>
          <Card>
            <CardHeader 
              title="System Performance" 
              action={
                <IconButton aria-label="settings">
                  <MoreVertIcon />
                </IconButton>
              }
            />
            <CardContent sx={{ height: 300 }}>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="time" />
                  <YAxis />
                  <Tooltip />
                  <Line type="monotone" dataKey="cpu" stroke="#8884d8" name="CPU %" />
                  <Line type="monotone" dataKey="memory" stroke="#82ca9d" name="Memory %" />
                  <Line type="monotone" dataKey="network" stroke="#ffc658" name="Network MB/s" />
                </LineChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </Grid>
        
        {/* Device Status List */}
        <Grid item xs={12} md={4}>
          <Card sx={{ height: '100%' }}>
            <CardHeader 
              title="Device Status" 
              action={
                <Button size="small" color="primary">
                  View All
                </Button>
              }
            />
            <Divider />
            <List sx={{ overflow: 'auto', maxHeight: 300 }}>
              {devices && devices.length > 0 ? (
                devices.slice(0, 5).map((device) => (
                  <React.Fragment key={device.id}>
                    <ListItem>
                      <ListItemAvatar>
                        <Avatar sx={{ bgcolor: device.status === 'online' ? 'success.main' : 'error.main' }}>
                          <DevicesIcon />
                        </Avatar>
                      </ListItemAvatar>
                      <ListItemText 
                        primary={device.name} 
                        secondary={`Last seen: ${new Date(device.last_seen).toLocaleString()}`} 
                      />
                      {getStatusIcon(device.status)}
                    </ListItem>
                    <Divider variant="inset" component="li" />
                  </React.Fragment>
                ))
              ) : (
                <ListItem>
                  <ListItemText primary="No devices found" />
                </ListItem>
              )}
            </List>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}

export default Dashboard;
