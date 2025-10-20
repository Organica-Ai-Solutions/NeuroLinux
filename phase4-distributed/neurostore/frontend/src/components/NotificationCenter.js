import React, { useState } from 'react';
import { useSelector, useDispatch } from 'react-redux';
import {
  Badge,
  IconButton,
  Menu,
  MenuItem,
  Typography,
  Box,
  Divider,
  Button,
} from '@mui/material';
import NotificationsIcon from '@mui/icons-material/Notifications';
import { removeNotification, clearNotifications } from '../store/slices/uiSlice';

const NotificationCenter = () => {
  const dispatch = useDispatch();
  const notifications = useSelector((state) => state.ui.notifications);
  const [anchorEl, setAnchorEl] = useState(null);
  
  const handleOpenNotifications = (event) => {
    setAnchorEl(event.currentTarget);
  };
  
  const handleCloseNotifications = () => {
    setAnchorEl(null);
  };
  
  const handleRemoveNotification = (id) => {
    dispatch(removeNotification(id));
  };
  
  const handleClearAll = () => {
    dispatch(clearNotifications());
    handleCloseNotifications();
  };
  
  return (
    <>
      <IconButton
        size="large"
        aria-label="show notifications"
        color="inherit"
        onClick={handleOpenNotifications}
      >
        <Badge badgeContent={notifications.length} color="error">
          <NotificationsIcon />
        </Badge>
      </IconButton>
      
      <Menu
        anchorEl={anchorEl}
        open={Boolean(anchorEl)}
        onClose={handleCloseNotifications}
        PaperProps={{
          elevation: 0,
          sx: {
            overflow: 'visible',
            filter: 'drop-shadow(0px 2px 8px rgba(0,0,0,0.32))',
            mt: 1.5,
            width: 320,
            maxHeight: 400,
            '& .MuiAvatar-root': {
              width: 32,
              height: 32,
              ml: -0.5,
              mr: 1,
            },
          },
        }}
        transformOrigin={{ horizontal: 'right', vertical: 'top' }}
        anchorOrigin={{ horizontal: 'right', vertical: 'bottom' }}
      >
        <Box sx={{ p: 2, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <Typography variant="h6">Notifications</Typography>
          {notifications.length > 0 && (
            <Button size="small" onClick={handleClearAll}>
              Clear All
            </Button>
          )}
        </Box>
        
        <Divider />
        
        {notifications.length === 0 ? (
          <MenuItem>
            <Typography variant="body2" color="textSecondary">
              No notifications
            </Typography>
          </MenuItem>
        ) : (
          notifications.map((notification) => (
            <MenuItem
              key={notification.id}
              onClick={() => handleRemoveNotification(notification.id)}
              sx={{
                borderLeft: 4,
                borderColor: 
                  notification.type === 'error' ? 'error.main' : 
                  notification.type === 'warning' ? 'warning.main' : 
                  notification.type === 'success' ? 'success.main' : 
                  'info.main',
                py: 1,
              }}
            >
              <Box sx={{ width: '100%' }}>
                <Box sx={{ display: 'flex', justifyContent: 'space-between' }}>
                  <Typography variant="subtitle2">{notification.title}</Typography>
                  <Typography variant="caption" color="textSecondary">
                    {new Date(notification.id).toLocaleTimeString()}
                  </Typography>
                </Box>
                <Typography variant="body2" color="textSecondary">
                  {notification.message}
                </Typography>
              </Box>
            </MenuItem>
          ))
        )}
      </Menu>
    </>
  );
};

export default NotificationCenter;
