import React from 'react';
import { Routes, Route } from 'react-router-dom';
import { Box } from '@mui/material';

import Dashboard from './pages/Dashboard';
import Cosmos from './pages/Cosmos';
import Devices from './pages/Devices';
import DeviceDetail from './pages/DeviceDetail';
import Telemetry from './pages/Telemetry';
import Updates from './pages/Updates';
import Settings from './pages/Settings';
import Layout from './components/Layout';
import NotFound from './pages/NotFound';

function App() {
  return (
    <Box sx={{ display: 'flex' }}>
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="cosmos" element={<Cosmos />} />
          <Route path="devices" element={<Devices />} />
          <Route path="devices/:id" element={<DeviceDetail />} />
          <Route path="telemetry" element={<Telemetry />} />
          <Route path="updates" element={<Updates />} />
          <Route path="settings" element={<Settings />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </Box>
  );
}

export default App;
