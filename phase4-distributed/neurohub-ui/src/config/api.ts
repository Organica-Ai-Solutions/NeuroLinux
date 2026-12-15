/**
 * NeuroLinux API Configuration
 * 
 * Service Architecture:
 * - HARDWARE_API (8080): neurolinux-core - CAN, Camera, GPIO, System metrics
 * - AI_API (8000): NIS Protocol Docker - Chat, Agents, Consciousness, Voice
 * - MCP_API (8090): Model Context Protocol server
 * - BITNET_API (8091): BitNet local LLM inference
 */

const getHostname = () => {
  if (typeof window !== 'undefined') {
    return window.location.hostname;
  }
  return 'localhost';
};

// Service endpoints
export const API_CONFIG = {
  // Hardware APIs (neurolinux-core)
  HARDWARE_API: `http://${getHostname()}:8080`,

  // Agent API (OpenClaw-style agentic microservice — primary interface)
  AGENT_API: `http://${getHostname()}:8085`,
  
  // AI/ML APIs (NIS Protocol Docker on PC at 192.168.1.160)
  AI_API: `http://${getHostname()}:8000`,
  
  // Cosmos Full Stack (Reason 2, Predict 2.5, Transfer 2.5)
  COSMOS_API: `http://${getHostname()}:8009`,
  
  // MCP Server
  MCP_API: `http://${getHostname()}:8090`,
  
  // BitNet Service
  BITNET_API: `http://${getHostname()}:8091`,
  
  // NeuroStore package manager
  NEUROSTORE_API: `http://${getHostname()}:8006`,

  // Cognitive service
  COGNITIVE_API: `http://${getHostname()}:8007`,

  // WebSocket endpoints
  WS_HARDWARE: `ws://${getHostname()}:8080/ws`,
  WS_AI: `ws://${getHostname()}:8000/ws`,
  WS_AI_AGENTIC: `ws://${getHostname()}:8000/ws/agentic`,
  WS_AI_BASE: `ws://${getHostname()}:8000`,
};

// Endpoint routing - which service handles which endpoint
export const ENDPOINT_ROUTING = {
  // Hardware endpoints -> HARDWARE_API (8080)
  hardware: [
    '/v4/can/*',
    '/v4/camera/*',
    '/v4/gpio/*',
    '/v4/system/metrics',
    '/v4/system/reboot',
    '/v4/system/shutdown',
    '/v4/devices',
    '/v4/agents',  // Agent list from hardware
    '/health',
  ],
  
  // AI endpoints -> AI_API (8000)
  ai: [
    '/chat/*',
    '/v4/consciousness/*',
    '/voice/*',
    '/robotics/*',
    '/memory/*',
    '/research/*',
    '/reasoning/*',
    '/unified/*',
    '/cosmos/*',
    '/cookoff/*',
  ],
};

// Helper to get the right API base for an endpoint
export const getApiForEndpoint = (endpoint: string): string => {
  // Check if it's an AI endpoint
  for (const pattern of ENDPOINT_ROUTING.ai) {
    const regex = new RegExp('^' + pattern.replace('*', '.*'));
    if (regex.test(endpoint)) {
      return API_CONFIG.AI_API;
    }
  }
  // Default to hardware API
  return API_CONFIG.HARDWARE_API;
};

// Legacy support - default API base (NIS Protocol on 8000)
export const getApiBase = () => API_CONFIG.AI_API;

// AI API base
export const getAiApiBase = () => API_CONFIG.AI_API;

// Export API_BASE_URL for backward compatibility — points to NIS Protocol (8000)
export const API_BASE_URL = API_CONFIG.AI_API;

export default API_CONFIG;
