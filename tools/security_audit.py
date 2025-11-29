#!/usr/bin/env python3
"""
NeuroLinux Security Audit Tool

This script performs security audits on the NeuroLinux system's communication channels.
"""

import argparse
import asyncio
import json
import os
import socket
import ssl
import subprocess
import sys
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple

try:
    import aiohttp
    AIOHTTP_AVAILABLE = True
except ImportError:
    AIOHTTP_AVAILABLE = False
    print("⚠️  aiohttp not available. Install: pip install aiohttp")

try:
    import cryptography
    from cryptography.hazmat.primitives.asymmetric import rsa, padding
    from cryptography.hazmat.primitives import hashes, serialization
    CRYPTO_AVAILABLE = True
except ImportError:
    CRYPTO_AVAILABLE = False
    print("⚠️  cryptography not available. Install: pip install cryptography")

try:
    import zmq
    import zmq.asyncio
    ZMQ_AVAILABLE = True
except ImportError:
    ZMQ_AVAILABLE = False
    print("⚠️  ZeroMQ not available. Install: pip install pyzmq")

# Configure logging
import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("security_audit")


class SecurityVulnerability:
    """Represents a security vulnerability"""
    
    SEVERITY_LOW = "LOW"
    SEVERITY_MEDIUM = "MEDIUM"
    SEVERITY_HIGH = "HIGH"
    SEVERITY_CRITICAL = "CRITICAL"
    
    def __init__(self, title: str, description: str, severity: str, component: str):
        self.title = title
        self.description = description
        self.severity = severity
        self.component = component
        self.recommendations: List[str] = []
        self.references: List[str] = []
    
    def add_recommendation(self, recommendation: str):
        """Add a recommendation to fix the vulnerability"""
        self.recommendations.append(recommendation)
    
    def add_reference(self, reference: str):
        """Add a reference for the vulnerability"""
        self.references.append(reference)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "title": self.title,
            "description": self.description,
            "severity": self.severity,
            "component": self.component,
            "recommendations": self.recommendations,
            "references": self.references,
        }


class SecurityAuditResult:
    """Stores results of a security audit"""
    
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
        self.start_time = datetime.now()
        self.end_time: Optional[datetime] = None
        self.vulnerabilities: List[SecurityVulnerability] = []
        self.notes: List[str] = []
        self.metadata: Dict[str, Any] = {}
    
    def add_vulnerability(self, vulnerability: SecurityVulnerability):
        """Add a vulnerability"""
        self.vulnerabilities.append(vulnerability)
    
    def add_note(self, note: str):
        """Add a note"""
        self.notes.append(note)
    
    def complete(self):
        """Mark the audit as complete"""
        self.end_time = datetime.now()
    
    def summary(self) -> Dict[str, Any]:
        """Get a summary of the audit results"""
        duration = (self.end_time - self.start_time).total_seconds() if self.end_time else 0
        
        # Count vulnerabilities by severity
        severity_counts = {
            SecurityVulnerability.SEVERITY_LOW: 0,
            SecurityVulnerability.SEVERITY_MEDIUM: 0,
            SecurityVulnerability.SEVERITY_HIGH: 0,
            SecurityVulnerability.SEVERITY_CRITICAL: 0,
        }
        
        for vuln in self.vulnerabilities:
            if vuln.severity in severity_counts:
                severity_counts[vuln.severity] += 1
        
        return {
            "name": self.name,
            "description": self.description,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": duration,
            "vulnerability_count": len(self.vulnerabilities),
            "severity_counts": severity_counts,
            "notes": self.notes,
            "metadata": self.metadata,
        }


class NetworkScanner:
    """Scans network ports and services"""
    
    def __init__(self, target_host: str, port_range: Tuple[int, int] = (1, 10000)):
        self.target_host = target_host
        self.port_range = port_range
    
    async def scan_ports(self) -> SecurityAuditResult:
        """Scan ports on the target host"""
        result = SecurityAuditResult(
            name="port_scan",
            description=f"Port scan of {self.target_host} (ports {self.port_range[0]}-{self.port_range[1]})"
        )
        
        open_ports = []
        start_port, end_port = self.port_range
        
        logger.info(f"Scanning ports {start_port}-{end_port} on {self.target_host}...")
        
        # Use asyncio for faster scanning
        async def check_port(port):
            try:
                # Create socket connection
                future = asyncio.open_connection(self.target_host, port)
                reader, writer = await asyncio.wait_for(future, timeout=0.5)
                
                # Port is open
                open_ports.append(port)
                
                # Try to get banner
                try:
                    data = await asyncio.wait_for(reader.read(1024), timeout=0.5)
                    banner = data.decode('utf-8', errors='ignore').strip()
                    if banner:
                        result.add_note(f"Port {port}: Banner: {banner}")
                except (asyncio.TimeoutError, UnicodeDecodeError):
                    pass
                
                # Close the connection
                writer.close()
                await writer.wait_closed()
                
            except (asyncio.TimeoutError, ConnectionRefusedError, OSError):
                # Port is closed or filtered
                pass
        
        # Scan ports in batches to avoid opening too many connections
        batch_size = 100
        for batch_start in range(start_port, end_port + 1, batch_size):
            batch_end = min(batch_start + batch_size, end_port + 1)
            tasks = [check_port(port) for port in range(batch_start, batch_end)]
            await asyncio.gather(*tasks)
        
        # Add open ports to result
        result.metadata["open_ports"] = sorted(open_ports)
        
        # Check for vulnerabilities
        for port in open_ports:
            # Check for common services on non-standard ports
            if port not in [22, 80, 443, 8000, 8080] and port < 1024:
                vuln = SecurityVulnerability(
                    title=f"Service on privileged port {port}",
                    description=f"A service is running on privileged port {port}, which may indicate a security risk.",
                    severity=SecurityVulnerability.SEVERITY_MEDIUM,
                    component="Network"
                )
                vuln.add_recommendation("Verify that this service is legitimate and required.")
                vuln.add_recommendation("Consider moving services to non-privileged ports (>1024).")
                result.add_vulnerability(vuln)
            
            # Check for specific known vulnerable services
            if port == 23:  # Telnet
                vuln = SecurityVulnerability(
                    title="Telnet service detected",
                    description="Telnet transmits data in cleartext and is vulnerable to eavesdropping.",
                    severity=SecurityVulnerability.SEVERITY_HIGH,
                    component="Network"
                )
                vuln.add_recommendation("Replace Telnet with SSH for secure remote access.")
                vuln.add_reference("https://owasp.org/www-community/vulnerabilities/Telnet_service")
                result.add_vulnerability(vuln)
        
        result.complete()
        return result


class TLSScanner:
    """Scans TLS/SSL configurations"""
    
    def __init__(self, target_host: str, target_port: int = 443):
        self.target_host = target_host
        self.target_port = target_port
    
    async def scan_tls(self) -> SecurityAuditResult:
        """Scan TLS configuration"""
        result = SecurityAuditResult(
            name="tls_scan",
            description=f"TLS configuration scan of {self.target_host}:{self.target_port}"
        )
        
        # List of protocols to test
        protocols = [
            ssl.PROTOCOL_TLS,
            ssl.PROTOCOL_TLSv1,
            ssl.PROTOCOL_TLSv1_1,
            ssl.PROTOCOL_TLSv1_2,
        ]
        
        # Try to connect with each protocol
        supported_protocols = []
        
        for protocol in protocols:
            try:
                context = ssl.SSLContext(protocol)
                
                # Try to establish connection
                with socket.create_connection((self.target_host, self.target_port), timeout=5) as sock:
                    with context.wrap_socket(sock, server_hostname=self.target_host) as ssock:
                        # Get certificate info
                        cert = ssock.getpeercert()
                        cipher = ssock.cipher()
                        
                        # Protocol is supported
                        protocol_name = self._get_protocol_name(protocol)
                        supported_protocols.append(protocol_name)
                        
                        result.add_note(f"Protocol {protocol_name} is supported")
                        result.add_note(f"Cipher: {cipher[0]} ({cipher[2]} bits)")
                        
                        # Check certificate
                        if cert:
                            subject = dict(x[0] for x in cert['subject'])
                            issuer = dict(x[0] for x in cert['issuer'])
                            
                            result.metadata["certificate"] = {
                                "subject": subject,
                                "issuer": issuer,
                                "version": cert.get('version'),
                                "notBefore": cert.get('notBefore'),
                                "notAfter": cert.get('notAfter'),
                            }
            
            except (socket.error, ssl.SSLError) as e:
                # Protocol not supported or other error
                protocol_name = self._get_protocol_name(protocol)
                result.add_note(f"Protocol {protocol_name} error: {str(e)}")
        
        result.metadata["supported_protocols"] = supported_protocols
        
        # Check for vulnerabilities
        if "TLSv1.0" in supported_protocols:
            vuln = SecurityVulnerability(
                title="TLS 1.0 supported",
                description="TLS 1.0 is deprecated and has known vulnerabilities.",
                severity=SecurityVulnerability.SEVERITY_HIGH,
                component="TLS"
            )
            vuln.add_recommendation("Disable TLS 1.0 support.")
            vuln.add_reference("https://datatracker.ietf.org/doc/html/rfc8996")
            result.add_vulnerability(vuln)
        
        if "TLSv1.1" in supported_protocols:
            vuln = SecurityVulnerability(
                title="TLS 1.1 supported",
                description="TLS 1.1 is deprecated and has known vulnerabilities.",
                severity=SecurityVulnerability.SEVERITY_MEDIUM,
                component="TLS"
            )
            vuln.add_recommendation("Disable TLS 1.1 support.")
            vuln.add_reference("https://datatracker.ietf.org/doc/html/rfc8996")
            result.add_vulnerability(vuln)
        
        if not any(p in supported_protocols for p in ["TLSv1.2", "TLSv1.3"]):
            vuln = SecurityVulnerability(
                title="Modern TLS not supported",
                description="Neither TLS 1.2 nor TLS 1.3 is supported, which are the current secure standards.",
                severity=SecurityVulnerability.SEVERITY_CRITICAL,
                component="TLS"
            )
            vuln.add_recommendation("Enable TLS 1.2 and TLS 1.3 support.")
            vuln.add_reference("https://datatracker.ietf.org/doc/html/rfc8446")
            result.add_vulnerability(vuln)
        
        result.complete()
        return result
    
    def _get_protocol_name(self, protocol):
        """Get protocol name from protocol constant"""
        if protocol == ssl.PROTOCOL_TLS:
            return "TLS"
        elif protocol == ssl.PROTOCOL_TLSv1:
            return "TLSv1.0"
        elif protocol == ssl.PROTOCOL_TLSv1_1:
            return "TLSv1.1"
        elif protocol == ssl.PROTOCOL_TLSv1_2:
            return "TLSv1.2"
        else:
            return f"Unknown ({protocol})"


class ZeroMQSecurityScanner:
    """Scans ZeroMQ security configuration"""
    
    def __init__(self, target_host: str, target_port: int = 5555):
        self.target_host = target_host
        self.target_port = target_port
    
    async def scan_zeromq(self) -> SecurityAuditResult:
        """Scan ZeroMQ security"""
        if not ZMQ_AVAILABLE:
            raise RuntimeError("ZeroMQ not available")
        
        result = SecurityAuditResult(
            name="zeromq_security",
            description=f"ZeroMQ security scan of {self.target_host}:{self.target_port}"
        )
        
        context = zmq.asyncio.Context()
        
        # Try to connect with different socket types
        socket_types = [
            ("SUB", zmq.SUB),
            ("REQ", zmq.REQ),
            ("DEALER", zmq.DEALER),
        ]
        
        for name, socket_type in socket_types:
            socket = context.socket(socket_type)
            
            try:
                # Set short timeout
                socket.setsockopt(zmq.LINGER, 0)
                socket.setsockopt(zmq.RCVTIMEO, 1000)
                
                # Try to connect
                socket.connect(f"tcp://{self.target_host}:{self.target_port}")
                
                # For SUB socket, subscribe to everything
                if socket_type == zmq.SUB:
                    socket.setsockopt_string(zmq.SUBSCRIBE, "")
                
                # Try to receive data
                if socket_type == zmq.REQ:
                    await socket.send(b"PING")
                
                try:
                    await asyncio.wait_for(socket.recv(), timeout=1.0)
                    result.add_note(f"{name} socket can receive data")
                except asyncio.TimeoutError:
                    result.add_note(f"{name} socket connection succeeded but no data received")
                
            except zmq.error.ZMQError as e:
                result.add_note(f"{name} socket error: {str(e)}")
            
            finally:
                socket.close()
        
        # Check for vulnerabilities
        vuln = SecurityVulnerability(
            title="ZeroMQ without security",
            description="ZeroMQ is configured without CURVE encryption or authentication.",
            severity=SecurityVulnerability.SEVERITY_HIGH,
            component="ZeroMQ"
        )
        vuln.add_recommendation("Enable CURVE encryption for ZeroMQ connections.")
        vuln.add_recommendation("Implement proper authentication mechanisms.")
        vuln.add_reference("https://zeromq.org/socket-api/#security")
        result.add_vulnerability(vuln)
        
        result.complete()
        return result


class APISecurityScanner:
    """Scans API security configuration"""
    
    def __init__(self, base_url: str):
        self.base_url = base_url
    
    async def scan_api(self) -> SecurityAuditResult:
        """Scan API security"""
        if not AIOHTTP_AVAILABLE:
            raise RuntimeError("aiohttp not available")
        
        result = SecurityAuditResult(
            name="api_security",
            description=f"API security scan of {self.base_url}"
        )
        
        # List of endpoints to test
        endpoints = [
            "/",
            "/health",
            "/api/devices",
            "/api/models",
        ]
        
        # Headers to check
        headers_to_check = [
            "Server",
            "X-Powered-By",
            "X-AspNet-Version",
            "X-AspNetMvc-Version",
            "X-Content-Type-Options",
            "X-Frame-Options",
            "Content-Security-Policy",
            "Strict-Transport-Security",
        ]
        
        async with aiohttp.ClientSession() as session:
            for endpoint in endpoints:
                url = f"{self.base_url}{endpoint}"
                
                try:
                    async with session.get(url) as response:
                        result.add_note(f"Endpoint {endpoint}: Status {response.status}")
                        
                        # Check headers
                        headers = {k.lower(): v for k, v in response.headers.items()}
                        result.metadata[f"headers_{endpoint}"] = dict(headers)
                        
                        for header in headers_to_check:
                            header_lower = header.lower()
                            if header_lower in headers:
                                result.add_note(f"Endpoint {endpoint}: {header}: {headers[header_lower]}")
                
                except Exception as e:
                    result.add_note(f"Endpoint {endpoint} error: {str(e)}")
        
        # Check for vulnerabilities
        
        # Check for information disclosure
        for endpoint, headers in result.metadata.items():
            if not endpoint.startswith("headers_"):
                continue
            
            if "server" in headers:
                vuln = SecurityVulnerability(
                    title="Server header disclosure",
                    description=f"The Server header reveals server software information: {headers['server']}",
                    severity=SecurityVulnerability.SEVERITY_LOW,
                    component="API"
                )
                vuln.add_recommendation("Remove or sanitize the Server header.")
                result.add_vulnerability(vuln)
            
            if "x-powered-by" in headers:
                vuln = SecurityVulnerability(
                    title="X-Powered-By header disclosure",
                    description=f"The X-Powered-By header reveals backend technology: {headers['x-powered-by']}",
                    severity=SecurityVulnerability.SEVERITY_LOW,
                    component="API"
                )
                vuln.add_recommendation("Remove the X-Powered-By header.")
                result.add_vulnerability(vuln)
        
        # Check for missing security headers
        for endpoint, headers in result.metadata.items():
            if not endpoint.startswith("headers_"):
                continue
            
            if "x-content-type-options" not in headers:
                vuln = SecurityVulnerability(
                    title="Missing X-Content-Type-Options header",
                    description="The X-Content-Type-Options header is missing, which can lead to MIME type sniffing attacks.",
                    severity=SecurityVulnerability.SEVERITY_MEDIUM,
                    component="API"
                )
                vuln.add_recommendation("Add the X-Content-Type-Options: nosniff header.")
                vuln.add_reference("https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/X-Content-Type-Options")
                result.add_vulnerability(vuln)
            
            if "x-frame-options" not in headers:
                vuln = SecurityVulnerability(
                    title="Missing X-Frame-Options header",
                    description="The X-Frame-Options header is missing, which can lead to clickjacking attacks.",
                    severity=SecurityVulnerability.SEVERITY_MEDIUM,
                    component="API"
                )
                vuln.add_recommendation("Add the X-Frame-Options: DENY header.")
                vuln.add_reference("https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/X-Frame-Options")
                result.add_vulnerability(vuln)
            
            if "content-security-policy" not in headers:
                vuln = SecurityVulnerability(
                    title="Missing Content-Security-Policy header",
                    description="The Content-Security-Policy header is missing, which can lead to XSS attacks.",
                    severity=SecurityVulnerability.SEVERITY_MEDIUM,
                    component="API"
                )
                vuln.add_recommendation("Add a Content-Security-Policy header.")
                vuln.add_reference("https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP")
                result.add_vulnerability(vuln)
            
            if self.base_url.startswith("https://") and "strict-transport-security" not in headers:
                vuln = SecurityVulnerability(
                    title="Missing Strict-Transport-Security header",
                    description="The Strict-Transport-Security header is missing, which can lead to protocol downgrade attacks.",
                    severity=SecurityVulnerability.SEVERITY_MEDIUM,
                    component="API"
                )
                vuln.add_recommendation("Add the Strict-Transport-Security header.")
                vuln.add_reference("https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security")
                result.add_vulnerability(vuln)
        
        result.complete()
        return result


async def run_all_audits(args):
    """Run all security audits"""
    results = []
    
    # Create output directory
    os.makedirs(args.output_dir, exist_ok=True)
    
    # Run network scan
    if args.network:
        logger.info(f"Running network scan on {args.target_host}...")
        scanner = NetworkScanner(
            target_host=args.target_host,
            port_range=(args.port_min, args.port_max)
        )
        
        try:
            result = await scanner.scan_ports()
            results.append(result)
            
            # Print open ports
            open_ports = result.metadata.get("open_ports", [])
            if open_ports:
                logger.info(f"Found {len(open_ports)} open ports:")
                for port in open_ports:
                    logger.info(f"  - Port {port}")
            else:
                logger.info("No open ports found.")
        
        except Exception as e:
            logger.error(f"Network scan failed: {e}")
    
    # Run TLS scan
    if args.tls and args.tls_port > 0:
        logger.info(f"Running TLS scan on {args.target_host}:{args.tls_port}...")
        scanner = TLSScanner(
            target_host=args.target_host,
            target_port=args.tls_port
        )
        
        try:
            result = await scanner.scan_tls()
            results.append(result)
        except Exception as e:
            logger.error(f"TLS scan failed: {e}")
    
    # Run ZeroMQ scan
    if args.zeromq and ZMQ_AVAILABLE:
        logger.info(f"Running ZeroMQ security scan on {args.target_host}:{args.zmq_port}...")
        scanner = ZeroMQSecurityScanner(
            target_host=args.target_host,
            target_port=args.zmq_port
        )
        
        try:
            result = await scanner.scan_zeromq()
            results.append(result)
        except Exception as e:
            logger.error(f"ZeroMQ scan failed: {e}")
    
    # Run API scan
    if args.api and AIOHTTP_AVAILABLE:
        logger.info(f"Running API security scan on {args.api_url}...")
        scanner = APISecurityScanner(
            base_url=args.api_url
        )
        
        try:
            result = await scanner.scan_api()
            results.append(result)
        except Exception as e:
            logger.error(f"API scan failed: {e}")
    
    # Save results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results_file = f"{args.output_dir}/security_audit_{timestamp}.json"
    
    with open(results_file, 'w') as f:
        json.dump({
            "timestamp": timestamp,
            "target_host": args.target_host,
            "results": [r.summary() for r in results],
            "vulnerabilities": [v.to_dict() for r in results for v in r.vulnerabilities],
        }, f, indent=2)
    
    logger.info(f"Security audit results saved to {results_file}")
    
    # Print summary
    print("\n=== Security Audit Summary ===")
    
    total_vulns = sum(len(r.vulnerabilities) for r in results)
    severity_counts = {
        SecurityVulnerability.SEVERITY_LOW: 0,
        SecurityVulnerability.SEVERITY_MEDIUM: 0,
        SecurityVulnerability.SEVERITY_HIGH: 0,
        SecurityVulnerability.SEVERITY_CRITICAL: 0,
    }
    
    for result in results:
        for vuln in result.vulnerabilities:
            if vuln.severity in severity_counts:
                severity_counts[vuln.severity] += 1
    
    print(f"Total vulnerabilities found: {total_vulns}")
    print(f"  Critical: {severity_counts[SecurityVulnerability.SEVERITY_CRITICAL]}")
    print(f"  High:     {severity_counts[SecurityVulnerability.SEVERITY_HIGH]}")
    print(f"  Medium:   {severity_counts[SecurityVulnerability.SEVERITY_MEDIUM]}")
    print(f"  Low:      {severity_counts[SecurityVulnerability.SEVERITY_LOW]}")
    
    if total_vulns > 0:
        print("\nTop vulnerabilities:")
        
        # Print critical and high vulnerabilities
        for result in results:
            for vuln in result.vulnerabilities:
                if vuln.severity in [SecurityVulnerability.SEVERITY_CRITICAL, SecurityVulnerability.SEVERITY_HIGH]:
                    print(f"\n[{vuln.severity}] {vuln.title}")
                    print(f"  {vuln.description}")
                    if vuln.recommendations:
                        print("  Recommendations:")
                        for rec in vuln.recommendations:
                            print(f"    - {rec}")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="NeuroLinux Security Audit Tool")
    
    # General options
    parser.add_argument("--target-host", default="localhost",
                        help="Target host to audit")
    parser.add_argument("--output-dir", default="security_audit_results",
                        help="Directory to save audit results")
    
    # Network scan options
    parser.add_argument("--network", action="store_true",
                        help="Run network port scan")
    parser.add_argument("--port-min", type=int, default=1,
                        help="Minimum port for network scan")
    parser.add_argument("--port-max", type=int, default=10000,
                        help="Maximum port for network scan")
    
    # TLS scan options
    parser.add_argument("--tls", action="store_true",
                        help="Run TLS configuration scan")
    parser.add_argument("--tls-port", type=int, default=443,
                        help="Port for TLS scan")
    
    # ZeroMQ scan options
    parser.add_argument("--zeromq", action="store_true",
                        help="Run ZeroMQ security scan")
    parser.add_argument("--zmq-port", type=int, default=5555,
                        help="Port for ZeroMQ scan")
    
    # API scan options
    parser.add_argument("--api", action="store_true",
                        help="Run API security scan")
    parser.add_argument("--api-url", default="http://localhost:8000",
                        help="Base URL for API scan")
    
    # Parse arguments
    args = parser.parse_args()
    
    # Run all audits
    asyncio.run(run_all_audits(args))


if __name__ == "__main__":
    main()
