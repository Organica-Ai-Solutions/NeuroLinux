# NeuroLinux Mobile App

React Native / Expo app for remote vehicle monitoring.

## Features

- 📊 **Real-time Dashboard** - Live telemetry (speed, RPM, temp, fuel)
- 🗺️ **GPS Tracking** - Vehicle location and trip history
- 🔧 **Maintenance Alerts** - Predictive maintenance notifications
- 📱 **Push Notifications** - Critical alerts even when app is closed
- 🌐 **Dual Connectivity** - Local (WiFi) or cloud (LTE) connection

## Quick Start

```bash
# Install dependencies
npm install

# Start development server
npm start

# Run on iOS simulator
npm run ios

# Run on Android emulator
npm run android
```

## Building for Production

```bash
# Install EAS CLI
npm install -g eas-cli

# Login to Expo
eas login

# Build for Android
eas build --platform android

# Build for iOS
eas build --platform ios
```

## Configuration

Create `.env` file:

```env
NIS_HUB_URL=https://hub.neurolinux.io
NIS_DEVICE_ID=your-device-id
```

## Screens

### Dashboard
Main screen showing:
- Vehicle health score
- Speed, RPM, coolant temp, fuel gauges
- Engine load, throttle, battery stats
- Active maintenance alerts

### Map
- Real-time vehicle location
- Trip history path
- Heading indicator

### Maintenance
- Full maintenance report
- Component health breakdown
- Service history

### Settings
- Device pairing
- Notification preferences
- Local network configuration

## Architecture

```
src/
├── components/     # Reusable UI components
├── screens/        # App screens
├── hooks/          # Custom React hooks
├── services/       # API and WebSocket services
└── assets/         # Images, fonts
```

## API Integration

The app connects to:
1. **NIS Hub** (cloud) - For remote monitoring via LTE
2. **Local Vehicle** (WiFi) - Direct connection when on same network

WebSocket is used for real-time telemetry updates.
