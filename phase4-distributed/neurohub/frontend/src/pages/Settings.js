import React, { useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import {
  Box,
  Typography,
  Grid,
  Card,
  CardContent,
  CardHeader,
  TextField,
  Button,
  Switch,
  FormControlLabel,
  Divider,
  List,
  ListItem,
  ListItemText,
  ListItemIcon,
  FormControl,
  InputLabel,
  Select,
  MenuItem,
  IconButton,
  Snackbar,
  Alert,
  Accordion,
  AccordionSummary,
  AccordionDetails
} from '@mui/material';
import {
  Save as SaveIcon,
  Security as SecurityIcon,
  Storage as StorageIcon,
  Notifications as NotificationsIcon,
  Api as ApiIcon,
  Language as LanguageIcon,
  ExpandMore as ExpandMoreIcon,
  Backup as BackupIcon,
  Dns as DnsIcon,
  VpnKey as VpnKeyIcon
} from '@mui/icons-material';

import { fetchSettings, updateSettings } from '../store/slices/settingsSlice';

function Settings() {
  const dispatch = useDispatch();
  const { settings, status } = useSelector((state) => state.settings);
  
  const [formValues, setFormValues] = useState({
    general: {
      systemName: 'NeuroHub Cloud Controller',
      timezone: 'UTC',
      language: 'en',
      dateFormat: 'YYYY-MM-DD',
      timeFormat: '24h'
    },
    security: {
      sessionTimeout: 30,
      passwordPolicy: 'strong',
      twoFactorAuth: true,
      apiTokenExpiration: 30
    },
    notifications: {
      email: true,
      emailAddress: 'admin@example.com',
      slack: false,
      slackWebhook: '',
      deviceOfflineAlerts: true,
      updateAlerts: true,
      securityAlerts: true
    },
    storage: {
      dataRetention: 90,
      backupSchedule: 'daily',
      backupTime: '02:00',
      backupLocation: 'local'
    },
    api: {
      rateLimit: 100,
      enableCors: true,
      allowedOrigins: '*',
      logRequests: true
    },
    advanced: {
      debugMode: false,
      logLevel: 'info',
      metricsCollection: true,
      telemetryInterval: 60
    }
  });
  
  const [snackbar, setSnackbar] = useState({
    open: false,
    message: '',
    severity: 'success'
  });
  
  const handleInputChange = (section, field, value) => {
    setFormValues(prev => ({
      ...prev,
      [section]: {
        ...prev[section],
        [field]: value
      }
    }));
  };
  
  const handleSwitchChange = (section, field) => (event) => {
    handleInputChange(section, field, event.target.checked);
  };
  
  const handleTextChange = (section, field) => (event) => {
    handleInputChange(section, field, event.target.value);
  };
  
  const handleSelectChange = (section, field) => (event) => {
    handleInputChange(section, field, event.target.value);
  };
  
  const handleSaveSettings = (section) => {
    // In a real app, this would dispatch an action to save the settings
    // dispatch(updateSettings({ section, values: formValues[section] }));
    
    setSnackbar({
      open: true,
      message: `${section.charAt(0).toUpperCase() + section.slice(1)} settings saved successfully!`,
      severity: 'success'
    });
  };
  
  const handleSnackbarClose = () => {
    setSnackbar(prev => ({ ...prev, open: false }));
  };
  
  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Settings
      </Typography>
      
      <Grid container spacing={3}>
        {/* General Settings */}
        <Grid item xs={12}>
          <Accordion defaultExpanded>
            <AccordionSummary
              expandIcon={<ExpandMoreIcon />}
              aria-controls="general-settings-content"
              id="general-settings-header"
            >
              <Typography variant="h6">General Settings</Typography>
            </AccordionSummary>
            <AccordionDetails>
              <Grid container spacing={2}>
                <Grid item xs={12} sm={6}>
                  <TextField
                    fullWidth
                    label="System Name"
                    value={formValues.general.systemName}
                    onChange={handleTextChange('general', 'systemName')}
                  />
                </Grid>
                <Grid item xs={12} sm={6}>
                  <FormControl fullWidth>
                    <InputLabel id="timezone-label">Timezone</InputLabel>
                    <Select
                      labelId="timezone-label"
                      value={formValues.general.timezone}
                      label="Timezone"
                      onChange={handleSelectChange('general', 'timezone')}
                    >
                      <MenuItem value="UTC">UTC</MenuItem>
                      <MenuItem value="America/New_York">Eastern Time (ET)</MenuItem>
                      <MenuItem value="America/Chicago">Central Time (CT)</MenuItem>
                      <MenuItem value="America/Denver">Mountain Time (MT)</MenuItem>
                      <MenuItem value="America/Los_Angeles">Pacific Time (PT)</MenuItem>
                    </Select>
                  </FormControl>
                </Grid>
                <Grid item xs={12} sm={6}>
                  <FormControl fullWidth>
                    <InputLabel id="language-label">Language</InputLabel>
                    <Select
                      labelId="language-label"
                      value={formValues.general.language}
                      label="Language"
                      onChange={handleSelectChange('general', 'language')}
                    >
                      <MenuItem value="en">English</MenuItem>
                      <MenuItem value="es">Spanish</MenuItem>
                      <MenuItem value="fr">French</MenuItem>
                      <MenuItem value="de">German</MenuItem>
                      <MenuItem value="zh">Chinese</MenuItem>
                    </Select>
                  </FormControl>
                </Grid>
                <Grid item xs={12} sm={6}>
                  <FormControl fullWidth>
                    <InputLabel id="date-format-label">Date Format</InputLabel>
                    <Select
                      labelId="date-format-label"
                      value={formValues.general.dateFormat}
                      label="Date Format"
                      onChange={handleSelectChange('general', 'dateFormat')}
                    >
                      <MenuItem value="YYYY-MM-DD">YYYY-MM-DD</MenuItem>
                      <MenuItem value="MM/DD/YYYY">MM/DD/YYYY</MenuItem>
                      <MenuItem value="DD/MM/YYYY">DD/MM/YYYY</MenuItem>
                    </Select>
                  </FormControl>
                </Grid>
                <Grid item xs={12} sm={6}>
                  <FormControl fullWidth>
                    <InputLabel id="time-format-label">Time Format</InputLabel>
                    <Select
                      labelId="time-format-label"
                      value={formValues.general.timeFormat}
                      label="Time Format"
                      onChange={handleSelectChange('general', 'timeFormat')}
                    >
                      <MenuItem value="24h">24-hour</MenuItem>
                      <MenuItem value="12h">12-hour (AM/PM)</MenuItem>
                    </Select>
                  </FormControl>
                </Grid>
                <Grid item xs={12}>
                  <Box sx={{ display: 'flex', justifyContent: 'flex-end', mt: 2 }}>
                    <Button
                      variant="contained"
                      color="primary"
                      startIcon={<SaveIcon />}
                      onClick={() => handleSaveSettings('general')}
                    >
                      Save General Settings
                    </Button>
                  </Box>
                </Grid>
              </Grid>
            </AccordionDetails>
          </Accordion>
        </Grid>
        
        {/* Security Settings */}
        <Grid item xs={12}>
          <Accordion>
            <AccordionSummary
              expandIcon={<ExpandMoreIcon />}
              aria-controls="security-settings-content"
              id="security-settings-header"
            >
              <Typography variant="h6">Security Settings</Typography>
            </AccordionSummary>
            <AccordionDetails>
              <Grid container spacing={2}>
                <Grid item xs={12} sm={6}>
                  <TextField
                    fullWidth
                    type="number"
                    label="Session Timeout (minutes)"
                    value={formValues.security.sessionTimeout}
                    onChange={handleTextChange('security', 'sessionTimeout')}
                  />
                </Grid>
                <Grid item xs={12} sm={6}>
                  <FormControl fullWidth>
                    <InputLabel id="password-policy-label">Password Policy</InputLabel>
                    <Select
                      labelId="password-policy-label"
                      value={formValues.security.passwordPolicy}
                      label="Password Policy"
                      onChange={handleSelectChange('security', 'passwordPolicy')}
                    >
                      <MenuItem value="weak">Weak (min 6 characters)</MenuItem>
                      <MenuItem value="medium">Medium (min 8 characters, 1 number)</MenuItem>
                      <MenuItem value="strong">Strong (min 10 characters, mixed case, numbers, symbols)</MenuItem>
                    </Select>
                  </FormControl>
                </Grid>
                <Grid item xs={12} sm={6}>
                  <FormControlLabel
                    control={
                      <Switch
                        checked={formValues.security.twoFactorAuth}
                        onChange={handleSwitchChange('security', 'twoFactorAuth')}
                      />
                    }
                    label="Enable Two-Factor Authentication"
                  />
                </Grid>
                <Grid item xs={12} sm={6}>
                  <TextField
                    fullWidth
                    type="number"
                    label="API Token Expiration (days)"
                    value={formValues.security.apiTokenExpiration}
                    onChange={handleTextChange('security', 'apiTokenExpiration')}
                  />
                </Grid>
                <Grid item xs={12}>
                  <Box sx={{ display: 'flex', justifyContent: 'flex-end', mt: 2 }}>
                    <Button
                      variant="contained"
                      color="primary"
                      startIcon={<SecurityIcon />}
                      onClick={() => handleSaveSettings('security')}
                    >
                      Save Security Settings
                    </Button>
                  </Box>
                </Grid>
              </Grid>
            </AccordionDetails>
          </Accordion>
        </Grid>
        
        {/* Notification Settings */}
        <Grid item xs={12}>
          <Accordion>
            <AccordionSummary
              expandIcon={<ExpandMoreIcon />}
              aria-controls="notification-settings-content"
              id="notification-settings-header"
            >
              <Typography variant="h6">Notification Settings</Typography>
            </AccordionSummary>
            <AccordionDetails>
              <Grid container spacing={2}>
                <Grid item xs={12}>
                  <FormControlLabel
                    control={
                      <Switch
                        checked={formValues.notifications.email}
                        onChange={handleSwitchChange('notifications', 'email')}
                      />
                    }
                    label="Enable Email Notifications"
                  />
                </Grid>
                <Grid item xs={12}>
                  <TextField
                    fullWidth
                    label="Email Address"
                    value={formValues.notifications.emailAddress}
                    onChange={handleTextChange('notifications', 'emailAddress')}
                    disabled={!formValues.notifications.email}
                  />
                </Grid>
                <Grid item xs={12}>
                  <FormControlLabel
                    control={
                      <Switch
                        checked={formValues.notifications.slack}
                        onChange={handleSwitchChange('notifications', 'slack')}
                      />
                    }
                    label="Enable Slack Notifications"
                  />
                </Grid>
                <Grid item xs={12}>
                  <TextField
                    fullWidth
                    label="Slack Webhook URL"
                    value={formValues.notifications.slackWebhook}
                    onChange={handleTextChange('notifications', 'slackWebhook')}
                    disabled={!formValues.notifications.slack}
                  />
                </Grid>
                <Grid item xs={12}>
                  <Typography variant="subtitle1" sx={{ mt: 2, mb: 1 }}>
                    Notification Types
                  </Typography>
                  <FormControlLabel
                    control={
                      <Switch
                        checked={formValues.notifications.deviceOfflineAlerts}
                        onChange={handleSwitchChange('notifications', 'deviceOfflineAlerts')}
                      />
                    }
                    label="Device Offline Alerts"
                  />
                </Grid>
                <Grid item xs={12}>
                  <FormControlLabel
                    control={
                      <Switch
                        checked={formValues.notifications.updateAlerts}
                        onChange={handleSwitchChange('notifications', 'updateAlerts')}
                      />
                    }
                    label="Update Alerts"
                  />
                </Grid>
                <Grid item xs={12}>
                  <FormControlLabel
                    control={
                      <Switch
                        checked={formValues.notifications.securityAlerts}
                        onChange={handleSwitchChange('notifications', 'securityAlerts')}
                      />
                    }
                    label="Security Alerts"
                  />
                </Grid>
                <Grid item xs={12}>
                  <Box sx={{ display: 'flex', justifyContent: 'flex-end', mt: 2 }}>
                    <Button
                      variant="contained"
                      color="primary"
                      startIcon={<NotificationsIcon />}
                      onClick={() => handleSaveSettings('notifications')}
                    >
                      Save Notification Settings
                    </Button>
                  </Box>
                </Grid>
              </Grid>
            </AccordionDetails>
          </Accordion>
        </Grid>
        
        {/* Storage Settings */}
        <Grid item xs={12}>
          <Accordion>
            <AccordionSummary
              expandIcon={<ExpandMoreIcon />}
              aria-controls="storage-settings-content"
              id="storage-settings-header"
            >
              <Typography variant="h6">Storage & Backup Settings</Typography>
            </AccordionSummary>
            <AccordionDetails>
              <Grid container spacing={2}>
                <Grid item xs={12} sm={6}>
                  <TextField
                    fullWidth
                    type="number"
                    label="Data Retention (days)"
                    value={formValues.storage.dataRetention}
                    onChange={handleTextChange('storage', 'dataRetention')}
                  />
                </Grid>
                <Grid item xs={12} sm={6}>
                  <FormControl fullWidth>
                    <InputLabel id="backup-schedule-label">Backup Schedule</InputLabel>
                    <Select
                      labelId="backup-schedule-label"
                      value={formValues.storage.backupSchedule}
                      label="Backup Schedule"
                      onChange={handleSelectChange('storage', 'backupSchedule')}
                    >
                      <MenuItem value="daily">Daily</MenuItem>
                      <MenuItem value="weekly">Weekly</MenuItem>
                      <MenuItem value="monthly">Monthly</MenuItem>
                    </Select>
                  </FormControl>
                </Grid>
                <Grid item xs={12} sm={6}>
                  <TextField
                    fullWidth
                    type="time"
                    label="Backup Time"
                    value={formValues.storage.backupTime}
                    onChange={handleTextChange('storage', 'backupTime')}
                    InputLabelProps={{
                      shrink: true,
                    }}
                  />
                </Grid>
                <Grid item xs={12} sm={6}>
                  <FormControl fullWidth>
                    <InputLabel id="backup-location-label">Backup Location</InputLabel>
                    <Select
                      labelId="backup-location-label"
                      value={formValues.storage.backupLocation}
                      label="Backup Location"
                      onChange={handleSelectChange('storage', 'backupLocation')}
                    >
                      <MenuItem value="local">Local Storage</MenuItem>
                      <MenuItem value="s3">Amazon S3</MenuItem>
                      <MenuItem value="gcs">Google Cloud Storage</MenuItem>
                    </Select>
                  </FormControl>
                </Grid>
                <Grid item xs={12}>
                  <Box sx={{ display: 'flex', justifyContent: 'flex-end', mt: 2 }}>
                    <Button
                      variant="contained"
                      color="primary"
                      startIcon={<BackupIcon />}
                      onClick={() => handleSaveSettings('storage')}
                    >
                      Save Storage Settings
                    </Button>
                  </Box>
                </Grid>
              </Grid>
            </AccordionDetails>
          </Accordion>
        </Grid>
        
        {/* API Settings */}
        <Grid item xs={12}>
          <Accordion>
            <AccordionSummary
              expandIcon={<ExpandMoreIcon />}
              aria-controls="api-settings-content"
              id="api-settings-header"
            >
              <Typography variant="h6">API Settings</Typography>
            </AccordionSummary>
            <AccordionDetails>
              <Grid container spacing={2}>
                <Grid item xs={12} sm={6}>
                  <TextField
                    fullWidth
                    type="number"
                    label="Rate Limit (requests per minute)"
                    value={formValues.api.rateLimit}
                    onChange={handleTextChange('api', 'rateLimit')}
                  />
                </Grid>
                <Grid item xs={12} sm={6}>
                  <FormControlLabel
                    control={
                      <Switch
                        checked={formValues.api.enableCors}
                        onChange={handleSwitchChange('api', 'enableCors')}
                      />
                    }
                    label="Enable CORS"
                  />
                </Grid>
                <Grid item xs={12}>
                  <TextField
                    fullWidth
                    label="Allowed Origins"
                    value={formValues.api.allowedOrigins}
                    onChange={handleTextChange('api', 'allowedOrigins')}
                    disabled={!formValues.api.enableCors}
                    helperText="Use * for all origins, or comma-separated list of domains"
                  />
                </Grid>
                <Grid item xs={12}>
                  <FormControlLabel
                    control={
                      <Switch
                        checked={formValues.api.logRequests}
                        onChange={handleSwitchChange('api', 'logRequests')}
                      />
                    }
                    label="Log API Requests"
                  />
                </Grid>
                <Grid item xs={12}>
                  <Box sx={{ display: 'flex', justifyContent: 'space-between', mt: 2 }}>
                    <Button
                      variant="outlined"
                      color="primary"
                      startIcon={<VpnKeyIcon />}
                    >
                      Manage API Keys
                    </Button>
                    <Button
                      variant="contained"
                      color="primary"
                      startIcon={<ApiIcon />}
                      onClick={() => handleSaveSettings('api')}
                    >
                      Save API Settings
                    </Button>
                  </Box>
                </Grid>
              </Grid>
            </AccordionDetails>
          </Accordion>
        </Grid>
        
        {/* Advanced Settings */}
        <Grid item xs={12}>
          <Accordion>
            <AccordionSummary
              expandIcon={<ExpandMoreIcon />}
              aria-controls="advanced-settings-content"
              id="advanced-settings-header"
            >
              <Typography variant="h6">Advanced Settings</Typography>
            </AccordionSummary>
            <AccordionDetails>
              <Grid container spacing={2}>
                <Grid item xs={12} sm={6}>
                  <FormControlLabel
                    control={
                      <Switch
                        checked={formValues.advanced.debugMode}
                        onChange={handleSwitchChange('advanced', 'debugMode')}
                      />
                    }
                    label="Debug Mode"
                  />
                </Grid>
                <Grid item xs={12} sm={6}>
                  <FormControl fullWidth>
                    <InputLabel id="log-level-label">Log Level</InputLabel>
                    <Select
                      labelId="log-level-label"
                      value={formValues.advanced.logLevel}
                      label="Log Level"
                      onChange={handleSelectChange('advanced', 'logLevel')}
                    >
                      <MenuItem value="error">Error</MenuItem>
                      <MenuItem value="warn">Warning</MenuItem>
                      <MenuItem value="info">Info</MenuItem>
                      <MenuItem value="debug">Debug</MenuItem>
                    </Select>
                  </FormControl>
                </Grid>
                <Grid item xs={12} sm={6}>
                  <FormControlLabel
                    control={
                      <Switch
                        checked={formValues.advanced.metricsCollection}
                        onChange={handleSwitchChange('advanced', 'metricsCollection')}
                      />
                    }
                    label="Collect System Metrics"
                  />
                </Grid>
                <Grid item xs={12} sm={6}>
                  <TextField
                    fullWidth
                    type="number"
                    label="Telemetry Interval (seconds)"
                    value={formValues.advanced.telemetryInterval}
                    onChange={handleTextChange('advanced', 'telemetryInterval')}
                    disabled={!formValues.advanced.metricsCollection}
                  />
                </Grid>
                <Grid item xs={12}>
                  <Box sx={{ display: 'flex', justifyContent: 'flex-end', mt: 2 }}>
                    <Button
                      variant="contained"
                      color="primary"
                      startIcon={<DnsIcon />}
                      onClick={() => handleSaveSettings('advanced')}
                    >
                      Save Advanced Settings
                    </Button>
                  </Box>
                </Grid>
              </Grid>
            </AccordionDetails>
          </Accordion>
        </Grid>
      </Grid>
      
      <Snackbar 
        open={snackbar.open} 
        autoHideDuration={6000} 
        onClose={handleSnackbarClose}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }}
      >
        <Alert onClose={handleSnackbarClose} severity={snackbar.severity} sx={{ width: '100%' }}>
          {snackbar.message}
        </Alert>
      </Snackbar>
    </Box>
  );
}

export default Settings;
