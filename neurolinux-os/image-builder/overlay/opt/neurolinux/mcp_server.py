#!/usr/bin/env python3
import json
import subprocess
import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, Any

app = FastAPI(title='NeuroLinux MCP Server', version='1.0.0')

TOOLS = {
    'shell_execute': {'name': 'shell_execute', 'description': 'Execute shell command', 'parameters': {'command': 'string'}},
    'file_read': {'name': 'file_read', 'description': 'Read file contents', 'parameters': {'path': 'string'}},
    'system_info': {'name': 'system_info', 'description': 'Get system info', 'parameters': {}},
    'process_list': {'name': 'process_list', 'description': 'List processes', 'parameters': {}},
}

class ToolRequest(BaseModel):
    tool: str
    parameters: Dict[str, Any] = {}

@app.get('/health')
async def health():
    return {'status': 'healthy', 'server': 'neurolinux-mcp'}

@app.get('/mcp/tools')
async def list_tools():
    return {'tools': list(TOOLS.values())}

@app.post('/mcp/initialize')
async def initialize():
    return {'protocol_version': '1.0', 'server_info': {'name': 'neurolinux-mcp'}, 'capabilities': {'tools': True}}

@app.post('/mcp/invoke')
async def invoke_tool(request: ToolRequest):
    tool_name = request.tool
    params = request.parameters
    if tool_name not in TOOLS:
        raise HTTPException(status_code=404, detail=f'Tool {tool_name} not found')
    try:
        if tool_name == 'shell_execute':
            cmd = params.get('command', 'echo hello')
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
            return {'success': True, 'result': {'stdout': result.stdout, 'stderr': result.stderr, 'returncode': result.returncode}}
        elif tool_name == 'file_read':
            path = params.get('path', '')
            if not os.path.exists(path):
                return {'success': False, 'error': 'File not found'}
            with open(path, 'r') as f:
                return {'success': True, 'result': {'content': f.read()[:10000]}}
        elif tool_name == 'system_info':
            return {'success': True, 'result': {'cpu': subprocess.getoutput('cat /proc/loadavg'), 'memory': subprocess.getoutput('free -h | grep Mem'), 'disk': subprocess.getoutput('df -h / | tail -1')}}
        elif tool_name == 'process_list':
            return {'success': True, 'result': {'processes': subprocess.getoutput('ps aux --sort=-%mem | head -10')}}
    except Exception as e:
        return {'success': False, 'error': str(e)}

if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app, host='0.0.0.0', port=8090)
