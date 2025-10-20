import React, { useEffect, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { useNavigate } from 'react-router-dom';
import {
  Box,
  Typography,
  Button,
  Card,
  CardContent,
  Grid,
  TextField,
  InputAdornment,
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
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  CircularProgress
} from '@mui/material';
import {
  Search as SearchIcon,
  Add as AddIcon,
  Edit as EditIcon,
  Delete as DeleteIcon,
  Refresh as RefreshIcon,
  Check as CheckIcon,
  Close as CloseIcon
} from '@mui/icons-material';

import { fetchDevices, updateDeviceStatus } from '../store/slices/devicesSlice';

function Devices() {
  const dispatch = useDispatch();
  const navigate = useNavigate();
  const { devices, status, error } = useSelector((state) => state.devices);
  
  const [searchTerm, setSearchTerm] = useState('');
  const [filteredDevices, setFilteredDevices] = useState([]);
  const [openAddDialog, setOpenAddDialog] = useState(false);
  const [openDeleteDialog, setOpenDeleteDialog] = useState(false);
  const [selectedDevice, setSelectedDevice] = useState(null);
  const [newDevice, setNewDevice] = useState({
    name: '',
    device_type: 'raspberry_pi',
    location: '',
    ip_address: ''
  });
  
  useEffect(() => {
    dispatch(fetchDevices());
  }, [dispatch]);
  
  useEffect(() => {
    if (devices) {
      setFilteredDevices(
        devices.filter(device => 
          device.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
          device.device_type.toLowerCase().includes(searchTerm.toLowerCase()) ||
          device.location?.toLowerCase().includes(searchTerm.toLowerCase()) ||
          device.ip_address?.toLowerCase().includes(searchTerm.toLowerCase())
        )
      );
    }
  }, [devices, searchTerm]);
  
  const handleSearch = (e) => {
    setSearchTerm(e.target.value);
  };
  
  const handleRefresh = () => {
    dispatch(fetchDevices());
  };
  
  const handleDeviceClick = (deviceId) => {
    navigate(`/devices/${deviceId}`);
  };
  
  const handleAddDialogOpen = () => {
    setOpenAddDialog(true);
  };
  
  const handleAddDialogClose = () => {
    setOpenAddDialog(false);
    setNewDevice({
      name: '',
      device_type: 'raspberry_pi',
      location: '',
      ip_address: ''
    });
  };
  
  const handleDeleteDialogOpen = (device) => {
    setSelectedDevice(device);
    setOpenDeleteDialog(true);
  };
  
  const handleDeleteDialogClose = () => {
    setOpenDeleteDialog(false);
    setSelectedDevice(null);
  };
  
  const handleNewDeviceChange = (e) => {
    const { name, value } = e.target;
    setNewDevice(prev => ({
      ...prev,
      [name]: value
    }));
  };
  
  const handleAddDevice = () => {
    // This would dispatch an action to add a new device
    // For now, just close the dialog
    handleAddDialogClose();
  };
  
  const handleDeleteDevice = () => {
    // This would dispatch an action to delete the device
    // For now, just close the dialog
    handleDeleteDialogClose();
  };
  
  const handleStatusChange = (deviceId, newStatus) => {
    dispatch(updateDeviceStatus({ id: deviceId, status: newStatus }));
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
  
  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 3 }}>
        <Typography variant="h4">Devices</Typography>
        <Box>
          <Button
            variant="contained"
            color="primary"
            startIcon={<AddIcon />}
            onClick={handleAddDialogOpen}
            sx={{ mr: 1 }}
          >
            Add Device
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
      
      <Card sx={{ mb: 3 }}>
        <CardContent>
          <TextField
            fullWidth
            variant="outlined"
            placeholder="Search devices..."
            value={searchTerm}
            onChange={handleSearch}
            InputProps={{
              startAdornment: (
                <InputAdornment position="start">
                  <SearchIcon />
                </InputAdornment>
              ),
            }}
          />
        </CardContent>
      </Card>
      
      {status === 'loading' ? (
        <Box sx={{ display: 'flex', justifyContent: 'center', my: 4 }}>
          <CircularProgress />
        </Box>
      ) : error ? (
        <Box sx={{ my: 4 }}>
          <Typography color="error">Error loading devices: {error}</Typography>
          <Button 
            variant="contained" 
            color="primary" 
            onClick={handleRefresh}
            sx={{ mt: 2 }}
          >
            Retry
          </Button>
        </Box>
      ) : (
        <TableContainer component={Paper}>
          <Table sx={{ minWidth: 650 }} aria-label="devices table">
            <TableHead>
              <TableRow>
                <TableCell>Name</TableCell>
                <TableCell>Type</TableCell>
                <TableCell>Status</TableCell>
                <TableCell>Location</TableCell>
                <TableCell>IP Address</TableCell>
                <TableCell>Last Seen</TableCell>
                <TableCell align="right">Actions</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {filteredDevices.length > 0 ? (
                filteredDevices.map((device) => (
                  <TableRow 
                    key={device.id}
                    hover
                    onClick={() => handleDeviceClick(device.id)}
                    sx={{ cursor: 'pointer' }}
                  >
                    <TableCell component="th" scope="row">
                      {device.name}
                    </TableCell>
                    <TableCell>{device.device_type}</TableCell>
                    <TableCell>{getStatusChip(device.status)}</TableCell>
                    <TableCell>{device.location || 'N/A'}</TableCell>
                    <TableCell>{device.ip_address || 'N/A'}</TableCell>
                    <TableCell>{new Date(device.last_seen).toLocaleString()}</TableCell>
                    <TableCell align="right">
                      <IconButton 
                        color="primary"
                        onClick={(e) => {
                          e.stopPropagation();
                          navigate(`/devices/${device.id}/edit`);
                        }}
                      >
                        <EditIcon />
                      </IconButton>
                      <IconButton 
                        color="error"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleDeleteDialogOpen(device);
                        }}
                      >
                        <DeleteIcon />
                      </IconButton>
                    </TableCell>
                  </TableRow>
                ))
              ) : (
                <TableRow>
                  <TableCell colSpan={7} align="center">
                    {searchTerm ? 'No devices match your search' : 'No devices found'}
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </TableContainer>
      )}
      
      {/* Add Device Dialog */}
      <Dialog open={openAddDialog} onClose={handleAddDialogClose}>
        <DialogTitle>Add New Device</DialogTitle>
        <DialogContent>
          <DialogContentText sx={{ mb: 2 }}>
            Enter the details of the new device to add to the system.
          </DialogContentText>
          <Grid container spacing={2}>
            <Grid item xs={12}>
              <TextField
                autoFocus
                name="name"
                label="Device Name"
                type="text"
                fullWidth
                variant="outlined"
                value={newDevice.name}
                onChange={handleNewDeviceChange}
              />
            </Grid>
            <Grid item xs={12}>
              <FormControl fullWidth>
                <InputLabel id="device-type-label">Device Type</InputLabel>
                <Select
                  labelId="device-type-label"
                  name="device_type"
                  value={newDevice.device_type}
                  label="Device Type"
                  onChange={handleNewDeviceChange}
                >
                  <MenuItem value="raspberry_pi">Raspberry Pi</MenuItem>
                  <MenuItem value="jetson">NVIDIA Jetson</MenuItem>
                  <MenuItem value="server">Server</MenuItem>
                  <MenuItem value="custom">Custom</MenuItem>
                </Select>
              </FormControl>
            </Grid>
            <Grid item xs={12}>
              <TextField
                name="location"
                label="Location"
                type="text"
                fullWidth
                variant="outlined"
                value={newDevice.location}
                onChange={handleNewDeviceChange}
              />
            </Grid>
            <Grid item xs={12}>
              <TextField
                name="ip_address"
                label="IP Address"
                type="text"
                fullWidth
                variant="outlined"
                value={newDevice.ip_address}
                onChange={handleNewDeviceChange}
              />
            </Grid>
          </Grid>
        </DialogContent>
        <DialogActions>
          <Button onClick={handleAddDialogClose}>Cancel</Button>
          <Button onClick={handleAddDevice} variant="contained" color="primary">
            Add Device
          </Button>
        </DialogActions>
      </Dialog>
      
      {/* Delete Device Dialog */}
      <Dialog open={openDeleteDialog} onClose={handleDeleteDialogClose}>
        <DialogTitle>Delete Device</DialogTitle>
        <DialogContent>
          <DialogContentText>
            Are you sure you want to delete the device "{selectedDevice?.name}"? This action cannot be undone.
          </DialogContentText>
        </DialogContent>
        <DialogActions>
          <Button onClick={handleDeleteDialogClose}>Cancel</Button>
          <Button onClick={handleDeleteDevice} variant="contained" color="error">
            Delete
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}

export default Devices;
