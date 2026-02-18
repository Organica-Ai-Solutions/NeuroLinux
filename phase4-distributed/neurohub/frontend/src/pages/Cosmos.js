import React, { useState, useEffect } from 'react';
import {
  Box,
  Card,
  CardContent,
  CardHeader,
  Typography,
  Button,
  TextField,
  Grid,
  Chip,
  List,
  ListItem,
  ListItemText,
  Divider,
  CircularProgress,
  Alert,
} from '@mui/material';
import { Psychology as PsychologyIcon, Send as SendIcon, CheckCircle, Cancel } from '@mui/icons-material';
import { cosmosRobotPlan, openClawStatus } from '../utils/api';

const COSMOS_BASE = `http://${typeof window !== 'undefined' ? window.location.hostname : 'localhost'}:8009`;

const SUGGESTIONS = ['Pick up the red cube', 'Place the cube in the green zone', 'Wave hello', 'Return home'];

function Cosmos() {
  const [command, setCommand] = useState('');
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState({ mode: 'unknown', cosmos_stack: {} });
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [bridgeStatus, setBridgeStatus] = useState(null);

  useEffect(() => {
    // Fetch cosmos agent status
    fetch(`${COSMOS_BASE}/status`)
      .then((r) => (r.ok ? r.json() : {}))
      .then((d) => setStatus(d))
      .catch(() => setStatus({ mode: 'offline', cosmos_stack: {} }));
    // Fetch OpenClaw bridge status
    openClawStatus()
      .then((r) => setBridgeStatus(r.data))
      .catch(() => setBridgeStatus({ status: 'offline' }));
  }, []);

  const runReason = async (cmd) => {
    setLoading(true);
    setResult(null);
    try {
      // First try cosmos agent directly
      let data;
      try {
        const r = await fetch(`${COSMOS_BASE}/reason`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ query: cmd, robot_state: {} }),
        });
        if (r.ok) data = await r.json();
      } catch (_) { /* fall through */ }

      // Fall back to NIS Protocol cookoff/robot-plan
      if (!data) {
        const resp = await cosmosRobotPlan(cmd);
        const c = resp.data;
        data = {
          reasoning_chain: c.cosmos_reasoning?.reasoning_chain || '',
          action_plan: c.action_recommendations || [],
          confidence: c.combined_confidence,
          mode: 'nis_protocol',
          simulation: c.simulation,
        };
      }

      setResult(data);
      setHistory((prev) => [{ cmd, result: data }, ...prev].slice(0, 10));
    } catch (e) {
      const errData = { error: String(e) };
      setResult(errData);
      setHistory((prev) => [{ cmd, result: errData }, ...prev].slice(0, 10));
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!command.trim() || loading) return;
    runReason(command.trim());
    setCommand('');
  };

  const stack = status.cosmos_stack || {};
  const reasonOk = stack.reason?.available;
  const caps = bridgeStatus?.capabilities || {};

  return (
    <Box>
      <Typography variant="h4" gutterBottom sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
        <PsychologyIcon color="primary" />
        Cosmos Cookoff
      </Typography>
      <Typography variant="body2" color="text.secondary" gutterBottom>
        Natural language → Cosmos Reason 2 → NIS PINN Physics → xArm
      </Typography>

      {bridgeStatus?.status === 'offline' && (
        <Alert severity="warning" sx={{ mb: 2 }}>
          NIS Protocol offline — some features may be unavailable.
          Start the server with <code>python main.py</code>
        </Alert>
      )}

      <Grid container spacing={3} sx={{ mt: 2 }}>
        <Grid item xs={12} md={6}>
          <Card>
            <CardHeader
              title="Stack Status"
              subheader="Reason 2 (8100) • Predict 2.5 (8200) • Transfer 2.5 (8300)"
              action={
                <Chip
                  label={status.mode || 'unknown'}
                  color={reasonOk ? 'success' : 'default'}
                  size="small"
                />
              }
            />
            <CardContent>
              <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
                <Chip label={`Reason: ${reasonOk ? 'Online' : 'Offline'}`} size="small" color={reasonOk ? 'success' : 'default'} />
                <Chip label={`Predict: ${stack.predict?.available ? 'Online' : 'Offline'}`} size="small" />
                <Chip label={`Transfer: ${stack.transfer?.available ? 'Online' : 'Offline'}`} size="small" />
              </Box>
            </CardContent>
          </Card>

          <Card sx={{ mt: 2 }}>
            <CardHeader title="Natural Language Command" />
            <CardContent>
              <form onSubmit={handleSubmit}>
                <TextField
                  fullWidth
                  value={command}
                  onChange={(e) => setCommand(e.target.value)}
                  placeholder="e.g. Pick up the red cube..."
                  disabled={loading}
                  sx={{ mb: 2 }}
                />
                <Button type="submit" variant="contained" disabled={loading} startIcon={loading ? <CircularProgress size={16} /> : <SendIcon />}>
                  Run
                </Button>
              </form>
              <Box sx={{ mt: 2, display: 'flex', gap: 1, flexWrap: 'wrap' }}>
                {SUGGESTIONS.map((s) => (
                  <Button key={s} size="small" variant="outlined" onClick={() => runReason(s)} disabled={loading}>
                    {s}
                  </Button>
                ))}
              </Box>
              {result && (
                <Box sx={{ mt: 2, p: 2, bgcolor: 'action.hover', borderRadius: 1 }}>
                  {result.error ? (
                    <Typography color="error">{result.error}</Typography>
                  ) : (
                    <>
                      {result.reasoning_chain && (
                        <Typography variant="body2" sx={{ mb: 1 }}>{result.reasoning_chain}</Typography>
                      )}
                      {result.action_plan?.length > 0 && (
                        <Box sx={{ display: 'flex', gap: 0.5, flexWrap: 'wrap', mt: 1 }}>
                          {result.action_plan.map((a, i) => (
                            <Chip key={i} label={`${i + 1}. ${a}`} size="small" />
                          ))}
                        </Box>
                      )}
                      {result.confidence != null && (
                        <Typography variant="caption" color="text.secondary" sx={{ mt: 1, display: 'block' }}>
                          Confidence: {(result.confidence * 100).toFixed(0)}% | Mode: {result.mode}
                        </Typography>
                      )}
                    </>
                  )}
                </Box>
              )}
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} md={6}>
          {/* OpenClaw Bridge Status */}
          {bridgeStatus && (
            <Card sx={{ mb: 2 }}>
              <CardHeader
                title="OpenClaw Bridge"
                subheader={`v${bridgeStatus.bridge_version || '?'} · Skills: ${bridgeStatus.skills_loaded ?? '?'}`}
                action={
                  <Chip
                    label={bridgeStatus.status === 'ok' ? 'Connected' : 'Offline'}
                    color={bridgeStatus.status === 'ok' ? 'success' : 'default'}
                    size="small"
                  />
                }
              />
              <CardContent>
                <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
                  {Object.entries(caps).map(([k, v]) => (
                    <Chip
                      key={k}
                      icon={v ? <CheckCircle sx={{ fontSize: 14 }} /> : <Cancel sx={{ fontSize: 14 }} />}
                      label={k.replace('nis_', '')}
                      size="small"
                      color={v ? 'success' : 'default'}
                      variant={v ? 'filled' : 'outlined'}
                    />
                  ))}
                </Box>
              </CardContent>
            </Card>
          )}

          <Card sx={{ height: 'auto' }}>
            <CardHeader title="Command History" />
            <Divider />
            <List sx={{ overflow: 'auto', maxHeight: 400 }}>
              {history.length === 0 ? (
                <ListItem>
                  <ListItemText primary="No commands yet" secondary="Try one of the suggestions" />
                </ListItem>
              ) : (
                history.map((h, i) => (
                  <React.Fragment key={i}>
                    <ListItem>
                      <ListItemText
                        primary={`> ${h.cmd}`}
                        secondary={h.result.error || h.result.action_plan?.join(' → ')}
                      />
                    </ListItem>
                    <Divider />
                  </React.Fragment>
                ))
              )}
            </List>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}

export default Cosmos;
