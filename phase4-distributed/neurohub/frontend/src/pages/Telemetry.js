import React, { useEffect, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import {
  Box,
  Typography,
  Grid,
  Card,
  CardContent,
  CardHeader,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  Button,
  IconButton,
  Divider
} from '@mui/material';
import {
  Refresh as RefreshIcon,
  MoreVert as MoreVertIcon,
  FileDownload as DownloadIcon
} from '@mui/icons-material';
import { 
  LineChart, 
  Line, 
  XAxis, 
  YAxis, 
  CartesianGrid, 
  Tooltip, 
  Legend, 
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar
} from 'recharts';

import { fetchDevices } from '../store/slices/devicesSlice';
import { fetchSystemMetrics } from '../store/slices/telemetrySlice';

// Mock data for charts
const generateMockData = (count, type) => {
  const data = [];
  
  if (type === 'cpu') {
    for (let i = 0; i < count; i++) {
      data.push({
        time: new Date(Date.now() - (count - i) * 60000).toLocaleTimeString(),
        user: Math.floor(Math.random() * 20) + 10,
        system: Math.floor(Math.random() * 15) + 5,
        idle: Math.floor(Math.random() * 10) + 5,
        wait: Math.floor(Math.random() * 5),
      });
    }
  } else if (type === 'memory') {
    for (let i = 0; i < count; i++) {
      data.push({
        time: new Date(Date.now() - (count - i) * 60000).toLocaleTimeString(),
        used: Math.floor(Math.random() * 30) + 40,
        cache: Math.floor(Math.random() * 15) + 10,
        free: Math.floor(Math.random() * 20) + 10,
      });
    }
  } else if (type === 'disk') {
    for (let i = 0; i < count; i++) {
      data.push({
        time: new Date(Date.now() - (count - i) * 60000).toLocaleTimeString(),
        read: Math.floor(Math.random() * 20) + 5,
        write: Math.floor(Math.random() * 15) + 3,
      });
    }
  } else if (type === 'network') {
    for (let i = 0; i < count; i++) {
      data.push({
        time: new Date(Date.now() - (count - i) * 60000).toLocaleTimeString(),
        received: Math.floor(Math.random() * 50) + 20,
        sent: Math.floor(Math.random() * 30) + 10,
      });
    }
  }
  
  return data;
};

function Telemetry() {
  const dispatch = useDispatch();
  const { devices } = useSelector((state) => state.devices);
  const { systemMetrics } = useSelector((state) => state.telemetry);
  
  const [selectedDevice, setSelectedDevice] = useState('all');
  const [timeRange, setTimeRange] = useState('1h');
  const [cpuData, setCpuData] = useState([]);
  const [memoryData, setMemoryData] = useState([]);
  const [diskData, setDiskData] = useState([]);
  const [networkData, setNetworkData] = useState([]);
  
  useEffect(() => {
    dispatch(fetchDevices());
    dispatch(fetchSystemMetrics());
    
    // Generate mock data for charts
    setCpuData(generateMockData(60, 'cpu'));
    setMemoryData(generateMockData(60, 'memory'));
    setDiskData(generateMockData(60, 'disk'));
    setNetworkData(generateMockData(60, 'network'));
    
    // Simulate real-time data updates
    const interval = setInterval(() => {
      setCpuData(prevData => {
        const newData = [...prevData.slice(1), {
          time: new Date().toLocaleTimeString(),
          user: Math.floor(Math.random() * 20) + 10,
          system: Math.floor(Math.random() * 15) + 5,
          idle: Math.floor(Math.random() * 10) + 5,
          wait: Math.floor(Math.random() * 5),
        }];
        return newData;
      });
      
      setMemoryData(prevData => {
        const newData = [...prevData.slice(1), {
          time: new Date().toLocaleTimeString(),
          used: Math.floor(Math.random() * 30) + 40,
          cache: Math.floor(Math.random() * 15) + 10,
          free: Math.floor(Math.random() * 20) + 10,
        }];
        return newData;
      });
      
      setDiskData(prevData => {
        const newData = [...prevData.slice(1), {
          time: new Date().toLocaleTimeString(),
          read: Math.floor(Math.random() * 20) + 5,
          write: Math.floor(Math.random() * 15) + 3,
        }];
        return newData;
      });
      
      setNetworkData(prevData => {
        const newData = [...prevData.slice(1), {
          time: new Date().toLocaleTimeString(),
          received: Math.floor(Math.random() * 50) + 20,
          sent: Math.floor(Math.random() * 30) + 10,
        }];
        return newData;
      });
    }, 5000);
    
    return () => clearInterval(interval);
  }, [dispatch]);
  
  const handleDeviceChange = (event) => {
    setSelectedDevice(event.target.value);
  };
  
  const handleTimeRangeChange = (event) => {
    setTimeRange(event.target.value);
  };
  
  const handleRefresh = () => {
    dispatch(fetchSystemMetrics());
  };
  
  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 3 }}>
        <Typography variant="h4">Telemetry</Typography>
        <Box sx={{ display: 'flex', alignItems: 'center' }}>
          <FormControl sx={{ minWidth: 150, mr: 2 }}>
            <InputLabel id="device-select-label">Device</InputLabel>
            <Select
              labelId="device-select-label"
              id="device-select"
              value={selectedDevice}
              label="Device"
              onChange={handleDeviceChange}
            >
              <MenuItem value="all">All Devices</MenuItem>
              {devices && devices.map((device) => (
                <MenuItem key={device.id} value={device.id}>{device.name}</MenuItem>
              ))}
            </Select>
          </FormControl>
          
          <FormControl sx={{ minWidth: 120, mr: 2 }}>
            <InputLabel id="time-range-select-label">Time Range</InputLabel>
            <Select
              labelId="time-range-select-label"
              id="time-range-select"
              value={timeRange}
              label="Time Range"
              onChange={handleTimeRangeChange}
            >
              <MenuItem value="1h">Last Hour</MenuItem>
              <MenuItem value="6h">Last 6 Hours</MenuItem>
              <MenuItem value="24h">Last 24 Hours</MenuItem>
              <MenuItem value="7d">Last 7 Days</MenuItem>
              <MenuItem value="30d">Last 30 Days</MenuItem>
            </Select>
          </FormControl>
          
          <Button
            variant="outlined"
            startIcon={<RefreshIcon />}
            onClick={handleRefresh}
          >
            Refresh
          </Button>
        </Box>
      </Box>
      
      <Grid container spacing={3}>
        {/* CPU Usage Chart */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardHeader 
              title="CPU Usage" 
              action={
                <Box>
                  <IconButton aria-label="download">
                    <DownloadIcon />
                  </IconButton>
                  <IconButton aria-label="settings">
                    <MoreVertIcon />
                  </IconButton>
                </Box>
              }
            />
            <Divider />
            <CardContent sx={{ height: 300 }}>
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={cpuData}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="time" />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Area type="monotone" dataKey="user" stackId="1" stroke="#8884d8" fill="#8884d8" name="User %" />
                  <Area type="monotone" dataKey="system" stackId="1" stroke="#82ca9d" fill="#82ca9d" name="System %" />
                  <Area type="monotone" dataKey="idle" stackId="1" stroke="#ffc658" fill="#ffc658" name="Idle %" />
                  <Area type="monotone" dataKey="wait" stackId="1" stroke="#ff8042" fill="#ff8042" name="Wait %" />
                </AreaChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </Grid>
        
        {/* Memory Usage Chart */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardHeader 
              title="Memory Usage" 
              action={
                <Box>
                  <IconButton aria-label="download">
                    <DownloadIcon />
                  </IconButton>
                  <IconButton aria-label="settings">
                    <MoreVertIcon />
                  </IconButton>
                </Box>
              }
            />
            <Divider />
            <CardContent sx={{ height: 300 }}>
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={memoryData}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="time" />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Area type="monotone" dataKey="used" stackId="1" stroke="#8884d8" fill="#8884d8" name="Used %" />
                  <Area type="monotone" dataKey="cache" stackId="1" stroke="#82ca9d" fill="#82ca9d" name="Cache %" />
                  <Area type="monotone" dataKey="free" stackId="1" stroke="#ffc658" fill="#ffc658" name="Free %" />
                </AreaChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </Grid>
        
        {/* Disk I/O Chart */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardHeader 
              title="Disk I/O" 
              action={
                <Box>
                  <IconButton aria-label="download">
                    <DownloadIcon />
                  </IconButton>
                  <IconButton aria-label="settings">
                    <MoreVertIcon />
                  </IconButton>
                </Box>
              }
            />
            <Divider />
            <CardContent sx={{ height: 300 }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={diskData}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="time" />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="read" fill="#8884d8" name="Read MB/s" />
                  <Bar dataKey="write" fill="#82ca9d" name="Write MB/s" />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </Grid>
        
        {/* Network Traffic Chart */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardHeader 
              title="Network Traffic" 
              action={
                <Box>
                  <IconButton aria-label="download">
                    <DownloadIcon />
                  </IconButton>
                  <IconButton aria-label="settings">
                    <MoreVertIcon />
                  </IconButton>
                </Box>
              }
            />
            <Divider />
            <CardContent sx={{ height: 300 }}>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={networkData}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="time" />
                  <YAxis />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="received" stroke="#8884d8" name="Received MB/s" />
                  <Line type="monotone" dataKey="sent" stroke="#82ca9d" name="Sent MB/s" />
                </LineChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}

export default Telemetry;
