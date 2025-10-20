import React, { useState } from 'react';
import { useSelector } from 'react-redux';
import {
  Box,
  Button,
  Typography,
  CircularProgress,
  Alert,
  AlertTitle,
  Paper,
  Divider,
  Chip,
  Stack,
  LinearProgress,
  Collapse,
  IconButton,
} from '@mui/material';
import {
  CloudUpload as UploadIcon,
  Security as SecurityIcon,
  ExpandMore as ExpandMoreIcon,
  ExpandLess as ExpandLessIcon,
  CheckCircle as CheckCircleIcon,
  Error as ErrorIcon,
  Warning as WarningIcon,
  Info as InfoIcon,
} from '@mui/icons-material';
import { styled } from '@mui/material/styles';
import api from '../utils/api';

const VisuallyHiddenInput = styled('input')({
  clip: 'rect(0 0 0 0)',
  clipPath: 'inset(50%)',
  height: 1,
  overflow: 'hidden',
  position: 'absolute',
  bottom: 0,
  left: 0,
  whiteSpace: 'nowrap',
  width: 1,
});

const SecurityScanner = ({ packageId, onScanComplete }) => {
  const { isAuthenticated } = useSelector((state) => state.auth);
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [scanResult, setScanResult] = useState(null);
  const [expanded, setExpanded] = useState(false);

  const handleFileChange = (event) => {
    const selectedFile = event.target.files[0];
    setFile(selectedFile);
    setError(null);
  };

  const handleScan = async () => {
    if (!file) {
      setError('Please select a file to scan');
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('package_id', packageId);

      const response = await api.post('/security/scan', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      });

      setScanResult(response.data);
      if (onScanComplete) {
        onScanComplete(response.data);
      }
    } catch (err) {
      setError(err.response?.data?.detail || 'An error occurred during the scan');
    } finally {
      setLoading(false);
    }
  };

  const handleToggleExpand = () => {
    setExpanded(!expanded);
  };

  const getSeverityColor = (severity) => {
    switch (severity) {
      case 'critical':
        return 'error';
      case 'high':
        return 'error';
      case 'medium':
        return 'warning';
      case 'low':
        return 'info';
      case 'info':
        return 'success';
      default:
        return 'default';
    }
  };

  const getSeverityIcon = (severity) => {
    switch (severity) {
      case 'critical':
      case 'high':
        return <ErrorIcon color="error" />;
      case 'medium':
        return <WarningIcon color="warning" />;
      case 'low':
        return <InfoIcon color="info" />;
      case 'info':
        return <InfoIcon color="success" />;
      default:
        return null;
    }
  };

  const renderRiskScore = (score) => {
    let color = 'success.main';
    if (score > 75) color = 'error.main';
    else if (score > 50) color = 'warning.main';
    else if (score > 25) color = 'info.main';

    return (
      <Box sx={{ display: 'flex', alignItems: 'center', mt: 2, mb: 1 }}>
        <Box sx={{ width: '100%', mr: 1 }}>
          <LinearProgress
            variant="determinate"
            value={score}
            sx={{
              height: 10,
              borderRadius: 5,
              backgroundColor: 'background.paper',
              '& .MuiLinearProgress-bar': {
                backgroundColor: color,
              },
            }}
          />
        </Box>
        <Box sx={{ minWidth: 35 }}>
          <Typography variant="body2" color="text.secondary">{`${Math.round(score)}%`}</Typography>
        </Box>
      </Box>
    );
  };

  if (!isAuthenticated) {
    return (
      <Alert severity="info">
        <AlertTitle>Authentication Required</AlertTitle>
        You need to be logged in to use the security scanner.
      </Alert>
    );
  }

  return (
    <Paper sx={{ p: 3, mb: 3 }}>
      <Box display="flex" alignItems="center" mb={2}>
        <SecurityIcon sx={{ mr: 1 }} />
        <Typography variant="h6">Security Scanner</Typography>
      </Box>

      <Divider sx={{ mb: 2 }} />

      {!scanResult && (
        <Box>
          <Typography variant="body2" color="text.secondary" paragraph>
            Upload a package file to scan for security vulnerabilities, malware, and license compliance issues.
          </Typography>

          <Box sx={{ display: 'flex', flexDirection: 'column', alignItems: 'center', py: 2 }}>
            <Button
              component="label"
              variant="outlined"
              startIcon={<UploadIcon />}
              sx={{ mb: 2 }}
            >
              Select Package File
              <VisuallyHiddenInput type="file" onChange={handleFileChange} />
            </Button>

            {file && (
              <Typography variant="body2" color="text.secondary">
                Selected file: {file.name}
              </Typography>
            )}

            <Button
              variant="contained"
              color="primary"
              onClick={handleScan}
              disabled={!file || loading}
              startIcon={loading ? <CircularProgress size={20} color="inherit" /> : <SecurityIcon />}
              sx={{ mt: 2 }}
            >
              {loading ? 'Scanning...' : 'Start Scan'}
            </Button>
          </Box>

          {error && (
            <Alert severity="error" sx={{ mt: 2 }}>
              {error}
            </Alert>
          )}
        </Box>
      )}

      {scanResult && (
        <Box>
          <Alert severity={scanResult.passed ? 'success' : 'error'}>
            <AlertTitle>
              {scanResult.passed ? 'Package Passed Security Scan' : 'Security Issues Detected'}
            </AlertTitle>
            {scanResult.passed
              ? 'No critical security issues were found in this package.'
              : 'This package contains security issues that need attention.'}
          </Alert>

          <Box sx={{ mt: 3 }}>
            <Typography variant="subtitle1" gutterBottom>
              Risk Score
            </Typography>
            {renderRiskScore(scanResult.overall_risk_score)}

            <Typography variant="subtitle1" gutterBottom sx={{ mt: 2 }}>
              Summary
            </Typography>
            <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap sx={{ mb: 2 }}>
              {Object.entries(scanResult.summary).map(([severity, count]) => {
                if (severity === 'total') return null;
                if (count === 0) return null;
                return (
                  <Chip
                    key={severity}
                    label={`${severity}: ${count}`}
                    color={getSeverityColor(severity)}
                    size="small"
                    icon={getSeverityIcon(severity)}
                  />
                );
              })}
            </Stack>

            <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mt: 2 }}>
              <Typography variant="subtitle1">
                Details
              </Typography>
              <IconButton onClick={handleToggleExpand} size="small">
                {expanded ? <ExpandLessIcon /> : <ExpandMoreIcon />}
              </IconButton>
            </Box>

            <Collapse in={expanded}>
              <Box sx={{ mt: 1, p: 2, bgcolor: 'background.paper', borderRadius: 1 }}>
                <Typography variant="body2" paragraph>
                  <strong>Scan ID:</strong> {scanResult.scan_id}
                </Typography>
                <Typography variant="body2" paragraph>
                  <strong>Package:</strong> {scanResult.package_name} v{scanResult.package_version}
                </Typography>
                <Typography variant="body2" paragraph>
                  <strong>Scan Time:</strong> {new Date(scanResult.scan_timestamp).toLocaleString()}
                </Typography>
                <Typography variant="body2" paragraph>
                  <strong>Duration:</strong> {scanResult.scan_duration_seconds.toFixed(2)} seconds
                </Typography>
                <Typography variant="body2" paragraph>
                  <strong>Issues Found:</strong> {scanResult.issues_count}
                </Typography>
              </Box>
            </Collapse>

            <Box sx={{ display: 'flex', justifyContent: 'flex-end', mt: 2 }}>
              <Button
                variant="outlined"
                onClick={() => {
                  setScanResult(null);
                  setFile(null);
                }}
              >
                Scan Another Package
              </Button>
            </Box>
          </Box>
        </Box>
      )}
    </Paper>
  );
};

export default SecurityScanner;
