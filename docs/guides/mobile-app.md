# Mobile App Setup Guide

Build and run the NeuroLinux mobile app for iOS and Android.

## Overview

The NeuroLinux mobile app provides remote monitoring for NIS Car deployments:

- Real-time telemetry dashboard
- GPS vehicle tracking
- Maintenance alerts
- Push notifications

**Tech Stack:** React Native, Expo, TypeScript

## Prerequisites

- Node.js 18+
- npm or yarn
- Expo CLI
- iOS Simulator (Mac) or Android Emulator

## Quick Start

### 1. Install Dependencies

```bash
cd mobile-app
npm install
```

### 2. Start Development Server

```bash
npm start
```

### 3. Run on Device/Simulator

```bash
# iOS (Mac only)
npm run ios

# Android
npm run android

# Web preview
npm run web
```

## Project Structure

```text
mobile-app/
├── app.json              # Expo configuration
├── package.json          # Dependencies
├── src/
│   ├── components/       # Reusable UI components
│   │   ├── GaugeCard.tsx
│   │   ├── AlertCard.tsx
│   │   └── StatusBadge.tsx
│   ├── screens/          # App screens
│   │   ├── DashboardScreen.tsx
│   │   └── MapScreen.tsx
│   ├── hooks/            # Custom React hooks
│   │   └── useTelemetry.ts
│   ├── services/         # API services
│   │   └── api.ts
│   └── assets/           # Images, fonts
└── README.md
```

## Configuration

### Environment Setup

Create `.env` file:

```bash
NIS_HUB_URL=https://hub.neurolinux.io
NIS_DEVICE_ID=your-vehicle-id
```

### API Configuration

Edit `src/services/api.ts`:

```typescript
// Cloud API
this.hubClient = axios.create({
  baseURL: 'https://hub.neurolinux.io/api/v1',
  timeout: 10000,
});

// Local connection (when on same WiFi)
this.localClient = axios.create({
  baseURL: 'http://192.168.1.100:8000',
  timeout: 5000,
});
```

## Features

### Dashboard Screen

Real-time vehicle telemetry:

- Speed gauge
- RPM gauge
- Coolant temperature
- Fuel level
- Engine load
- Battery voltage

### Map Screen

Vehicle location tracking:

- Real-time GPS position
- Trip history path
- Heading indicator

### Alerts

Maintenance notifications:

- Oil change reminders
- Brake wear warnings
- DTC alerts
- Geofence notifications

## Components

### GaugeCard

Circular gauge for displaying metrics:

```tsx
<GaugeCard
  label="Speed"
  value={telemetry.speed}
  unit="mph"
  max={160}
  color="#3b82f6"
  warning={80}
/>
```

### AlertCard

Maintenance alert display:

```tsx
<AlertCard
  alert={{
    component: "Engine Oil",
    severity: "warning",
    message: "Oil change recommended",
    estimatedRemaining: "500 miles"
  }}
/>
```

### StatusBadge

Connection status indicator:

```tsx
<StatusBadge connected={isConnected} />
```

## Hooks

### useTelemetry

Real-time telemetry subscription:

```tsx
const { telemetry, connected, error, refresh } = useTelemetry({
  pollInterval: 1000,
  useWebSocket: true
});
```

### useVehicleStatus

Vehicle status polling:

```tsx
const { status, loading, error, refresh } = useVehicleStatus();
```

### useMaintenanceAlerts

Alert subscription:

```tsx
const { alerts, loading } = useMaintenanceAlerts();
```

## API Service

### Available Methods

```typescript
// Set authentication
api.setAuthToken(token);
api.setDeviceId(deviceId);

// Connect to local vehicle
api.connectLocal('192.168.1.100', 8000);

// WebSocket for real-time data
api.connectWebSocket(url, onTelemetry);

// REST endpoints
await api.getVehicleStatus();
await api.getLatestTelemetry();
await api.getTelemetryHistory(24); // hours
await api.getMaintenanceReport();
await api.getAlerts();
await api.getLocation();
await api.getLocationHistory(24);
await api.sendCommand('lock_doors');
await api.getTrips(10);
```

## Building for Production

### Install EAS CLI

```bash
npm install -g eas-cli
eas login
```

### Build Android APK

```bash
eas build --platform android --profile preview
```

### Build iOS IPA

```bash
eas build --platform ios --profile preview
```

### Submit to Stores

```bash
# Google Play
eas submit --platform android

# App Store
eas submit --platform ios
```

## Customization

### Theming

Edit colors in components:

```typescript
const colors = {
  background: '#0f0f1a',
  card: '#1a1a2e',
  primary: '#3b82f6',
  success: '#22c55e',
  warning: '#eab308',
  danger: '#ef4444',
  text: '#ffffff',
  textMuted: '#9ca3af',
};
```

### Adding Screens

1. Create screen in `src/screens/`
2. Add to navigation in `App.tsx`
3. Add tab icon if needed

## Troubleshooting

### Metro Bundler Issues

```bash
# Clear cache
npm start -- --clear

# Reset Metro
rm -rf node_modules/.cache
```

### iOS Build Fails

```bash
# Update pods
cd ios && pod install && cd ..

# Clean build
rm -rf ios/build
```

### Android Build Fails

```bash
# Clean gradle
cd android && ./gradlew clean && cd ..
```

### WebSocket Not Connecting

```typescript
// Check URL format
const ws = new WebSocket('wss://hub.neurolinux.io');

// Enable debug logging
socket.on('connect_error', (err) => {
  console.log('Connection error:', err);
});
```

## Related

- [Fleet Manager](../agents/fleet-manager.md)
- [LTE Agent](../agents/lte-agent.md)
- [API Reference](../api/core-api.md)
