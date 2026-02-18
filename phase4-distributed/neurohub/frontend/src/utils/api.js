import axios from 'axios';

// Create an axios instance with default config
const api = axios.create({
  baseURL: '/api',
  headers: {
    'Content-Type': 'application/json',
  },
});

// Add a request interceptor to inject the token
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Add a response interceptor to handle common errors
api.interceptors.response.use(
  (response) => {
    return response;
  },
  (error) => {
    // Handle 401 Unauthorized errors
    if (error.response && error.response.status === 401) {
      localStorage.removeItem('token');
      window.location.href = '/login';
    }
    
    // Handle 403 Forbidden errors
    if (error.response && error.response.status === 403) {
      console.error('Permission denied');
    }
    
    // Handle 500 Internal Server Error
    if (error.response && error.response.status >= 500) {
      console.error('Server error', error.response.data);
    }
    
    return Promise.reject(error);
  }
);

export default api;

// ─────────────────────────────────────────────────────────────────
//  NIS Protocol direct client (bypasses /api proxy for direct calls)
// ─────────────────────────────────────────────────────────────────
const NIS_BASE = process.env.REACT_APP_NIS_URL || 'http://localhost:8000';

export const nisApi = axios.create({
  baseURL: NIS_BASE,
  headers: { 'Content-Type': 'application/json' },
  timeout: 30000,
});

// ── OpenClaw Bridge ────────────────────────────────────────────────

/** Invoke a NIS Protocol tool via OpenClaw bridge */
export const invokeOpenClawTool = (tool, args = {}) =>
  nisApi.post('/openclaw/invoke', { tool, args });

/** Get Cosmos robot action plan */
export const cosmosRobotPlan = (query, robotState = {}, imageBase64 = null) =>
  nisApi.post('/cookoff/robot-plan', {
    query,
    robot_state: robotState,
    ...(imageBase64 ? { image_base64: imageBase64 } : {}),
  });

/** Chat with NIS Protocol LLM */
export const nisChat = (message, userId = 'neurohub') =>
  nisApi.post('/chat/simple', { message, user_id: userId });

/** List available OpenClaw-compatible skills */
export const listSkills = () => nisApi.get('/v4/skills');

/** Get skill content by name */
export const getSkill = (name, includeBody = true) =>
  nisApi.get(`/v4/skills/${name}`, { params: { include_body: includeBody } });

/** OpenClaw bridge status */
export const openClawStatus = () => nisApi.get('/openclaw/status');

// ── NeuroLinux Core (port 8080) ────────────────────────────────────
const NEURO_BASE = process.env.REACT_APP_NEUROLINUX_URL || 'http://localhost:8080';

export const neuroApi = axios.create({
  baseURL: NEURO_BASE,
  headers: { 'Content-Type': 'application/json' },
  timeout: 10000,
});

/** Get connected devices */
export const getDevices = () => neuroApi.get('/v4/devices');

/** Get xArm status */
export const getXArmStatus = () => neuroApi.get('/v4/xarm/status');

/** Get available serial ports for xArm */
export const getXArmPorts = () => neuroApi.get('/v4/xarm/ports');
