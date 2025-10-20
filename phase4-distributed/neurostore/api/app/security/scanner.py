"""
NeuroStore Package Security Scanner

This module provides security scanning functionality for packages uploaded to NeuroStore.
It performs various checks including:
- Malware detection
- Vulnerability scanning
- License compliance
- Dependency analysis
- Code quality assessment
"""

import asyncio
import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

import aiofiles
import magic
import tarfile
import yaml
from fastapi import UploadFile
from pydantic import BaseModel

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("neurostore.security")


class SeverityLevel(str, Enum):
    """Severity levels for security issues."""
    
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class SecurityIssue(BaseModel):
    """Model representing a security issue found in a package."""
    
    type: str
    severity: SeverityLevel
    description: str
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    recommendation: Optional[str] = None
    cve_id: Optional[str] = None
    references: Optional[List[str]] = None


class ScanResult(BaseModel):
    """Model representing the result of a security scan."""
    
    package_id: str
    package_name: str
    package_version: str
    scan_id: str
    scan_timestamp: datetime
    issues: List[SecurityIssue]
    summary: Dict[str, int]  # Count of issues by severity
    overall_risk_score: float  # 0-100, higher is riskier
    passed: bool  # Whether the package passed security checks
    scan_duration_seconds: float


class SecurityScanner:
    """Security scanner for NeuroStore packages."""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize the security scanner with configuration."""
        self.config = self._load_config(config_path)
        self.temp_dir = Path(self.config.get("temp_dir", "/tmp/neurostore-security"))
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize scan engines
        self.malware_scanner = self._init_malware_scanner()
        self.vulnerability_scanner = self._init_vulnerability_scanner()
        self.license_scanner = self._init_license_scanner()
        
        logger.info("Security scanner initialized")
    
    def _load_config(self, config_path: Optional[str]) -> Dict:
        """Load configuration from YAML file."""
        default_config = {
            "temp_dir": "/tmp/neurostore-security",
            "max_file_size_mb": 100,
            "scan_timeout_seconds": 300,
            "malware_db_path": "/var/lib/neurostore/security/malware-signatures.db",
            "vulnerability_db_path": "/var/lib/neurostore/security/vulnerabilities.db",
            "license_db_path": "/var/lib/neurostore/security/licenses.json",
            "allowed_file_types": [".py", ".js", ".rs", ".go", ".c", ".cpp", ".h", ".hpp", ".json", ".yaml", ".yml", ".md", ".txt"],
            "blocked_file_patterns": [r"\.exe$", r"\.dll$", r"\.so$", r"\.dylib$"],
            "risk_threshold": 75,  # Risk score threshold for failing a scan
            "severity_weights": {
                "critical": 100,
                "high": 50,
                "medium": 10,
                "low": 2,
                "info": 0
            }
        }
        
        if not config_path:
            return default_config
        
        try:
            with open(config_path, "r") as f:
                config = yaml.safe_load(f)
            
            # Merge with defaults
            merged_config = {**default_config, **config}
            logger.info(f"Loaded configuration from {config_path}")
            return merged_config
        except Exception as e:
            logger.error(f"Failed to load configuration from {config_path}: {e}")
            logger.info("Using default configuration")
            return default_config
    
    def _init_malware_scanner(self):
        """Initialize malware scanning engine."""
        # In a real implementation, this would initialize ClamAV or another scanner
        logger.info("Initializing malware scanner")
        return None
    
    def _init_vulnerability_scanner(self):
        """Initialize vulnerability scanning engine."""
        # In a real implementation, this would initialize a vulnerability scanner
        logger.info("Initializing vulnerability scanner")
        return None
    
    def _init_license_scanner(self):
        """Initialize license scanning engine."""
        # In a real implementation, this would initialize a license scanner
        logger.info("Initializing license scanner")
        return None
    
    async def scan_package(self, package_file: UploadFile, package_id: str, package_name: str, package_version: str) -> ScanResult:
        """
        Scan a package file for security issues.
        
        Args:
            package_file: The uploaded package file
            package_id: The package ID
            package_name: The package name
            package_version: The package version
            
        Returns:
            ScanResult: The result of the security scan
        """
        scan_id = f"scan_{package_id}_{int(datetime.now().timestamp())}"
        scan_start_time = datetime.now()
        
        logger.info(f"Starting security scan for package {package_name} v{package_version} (ID: {package_id})")
        
        # Create a temporary directory for this scan
        scan_dir = self.temp_dir / scan_id
        scan_dir.mkdir(parents=True, exist_ok=True)
        
        try:
            # Save the package file to the temporary directory
            package_path = scan_dir / f"{package_name}-{package_version}.tar.gz"
            async with aiofiles.open(package_path, "wb") as f:
                content = await package_file.read()
                await f.write(content)
            
            # Extract the package
            extract_dir = scan_dir / "extracted"
            extract_dir.mkdir(parents=True, exist_ok=True)
            
            # Check file type before extraction
            file_type = magic.from_file(str(package_path), mime=True)
            if not file_type.startswith("application/"):
                raise ValueError(f"Invalid file type: {file_type}")
            
            # Extract the package
            with tarfile.open(package_path, "r:gz") as tar:
                # Check for path traversal vulnerabilities
                for member in tar.getmembers():
                    if member.name.startswith("/") or ".." in member.name:
                        raise ValueError(f"Invalid path in archive: {member.name}")
                
                tar.extractall(path=extract_dir)
            
            # Run security checks
            issues = []
            
            # 1. Malware scan
            malware_issues = await self._scan_for_malware(extract_dir)
            issues.extend(malware_issues)
            
            # 2. Vulnerability scan
            vulnerability_issues = await self._scan_for_vulnerabilities(extract_dir)
            issues.extend(vulnerability_issues)
            
            # 3. License compliance check
            license_issues = await self._check_license_compliance(extract_dir)
            issues.extend(license_issues)
            
            # 4. Check for banned file types
            file_type_issues = await self._check_file_types(extract_dir)
            issues.extend(file_type_issues)
            
            # 5. Static code analysis
            code_issues = await self._static_code_analysis(extract_dir)
            issues.extend(code_issues)
            
            # 6. Dependency analysis
            dependency_issues = await self._analyze_dependencies(extract_dir)
            issues.extend(dependency_issues)
            
            # Calculate summary and risk score
            summary = self._calculate_summary(issues)
            risk_score = self._calculate_risk_score(issues)
            passed = risk_score < self.config["risk_threshold"]
            
            scan_end_time = datetime.now()
            scan_duration = (scan_end_time - scan_start_time).total_seconds()
            
            # Create scan result
            result = ScanResult(
                package_id=package_id,
                package_name=package_name,
                package_version=package_version,
                scan_id=scan_id,
                scan_timestamp=scan_start_time,
                issues=issues,
                summary=summary,
                overall_risk_score=risk_score,
                passed=passed,
                scan_duration_seconds=scan_duration
            )
            
            logger.info(f"Completed security scan for package {package_name} v{package_version}: "
                       f"Risk score: {risk_score:.2f}, Passed: {passed}")
            
            return result
        
        except Exception as e:
            logger.error(f"Error during security scan for package {package_name} v{package_version}: {e}")
            raise
        
        finally:
            # Clean up temporary files
            try:
                shutil.rmtree(scan_dir)
            except Exception as e:
                logger.warning(f"Failed to clean up temporary directory {scan_dir}: {e}")
    
    async def _scan_for_malware(self, directory: Path) -> List[SecurityIssue]:
        """Scan for malware in the package."""
        logger.info(f"Scanning for malware in {directory}")
        issues = []
        
        # In a real implementation, this would use ClamAV or another scanner
        # For demonstration, we'll simulate finding suspicious patterns
        
        suspicious_patterns = [
            (r"eval\s*\(", "Suspicious eval() usage"),
            (r"exec\s*\(", "Suspicious exec() usage"),
            (r"os\.system\s*\(", "Suspicious os.system() call"),
            (r"subprocess\.call\s*\(", "Subprocess call"),
            (r"__import__\s*\(", "Dynamic import"),
            (r"base64\.b64decode\s*\(", "Base64 decoding"),
        ]
        
        for file_path in directory.glob("**/*"):
            if file_path.is_file() and file_path.suffix in [".py", ".js"]:
                try:
                    async with aiofiles.open(file_path, "r", errors="ignore") as f:
                        content = await f.read()
                        
                        for pattern, description in suspicious_patterns:
                            matches = re.finditer(pattern, content)
                            for match in matches:
                                # Calculate line number
                                line_number = content[:match.start()].count("\n") + 1
                                
                                issues.append(SecurityIssue(
                                    type="malware_pattern",
                                    severity=SeverityLevel.HIGH,
                                    description=f"{description} detected",
                                    file_path=str(file_path.relative_to(directory)),
                                    line_number=line_number,
                                    recommendation="Review this code to ensure it's not malicious"
                                ))
                except Exception as e:
                    logger.warning(f"Error scanning file {file_path}: {e}")
        
        return issues
    
    async def _scan_for_vulnerabilities(self, directory: Path) -> List[SecurityIssue]:
        """Scan for vulnerabilities in the package."""
        logger.info(f"Scanning for vulnerabilities in {directory}")
        issues = []
        
        # Check for requirements.txt or package.json to analyze dependencies
        requirements_file = directory / "requirements.txt"
        package_json = directory / "package.json"
        cargo_toml = directory / "Cargo.toml"
        
        # Python dependencies
        if requirements_file.exists():
            try:
                async with aiofiles.open(requirements_file, "r") as f:
                    content = await f.read()
                    
                    # Check for vulnerable dependencies (simplified example)
                    vulnerable_deps = {
                        "django<2.2.28": {
                            "severity": SeverityLevel.HIGH,
                            "cve": "CVE-2022-28346",
                            "description": "SQL injection vulnerability in Django",
                        },
                        "flask<2.0.0": {
                            "severity": SeverityLevel.MEDIUM,
                            "cve": "CVE-2021-26296",
                            "description": "Open redirect vulnerability in Flask",
                        },
                        "requests<2.26.0": {
                            "severity": SeverityLevel.MEDIUM,
                            "cve": "CVE-2021-33503",
                            "description": "CRLF injection vulnerability in Requests",
                        }
                    }
                    
                    for line in content.splitlines():
                        line = line.strip()
                        if not line or line.startswith("#"):
                            continue
                        
                        for vuln_pattern, vuln_info in vulnerable_deps.items():
                            package_name, version_constraint = vuln_pattern.split("<", 1)
                            if line.startswith(package_name) and "<" not in line:
                                issues.append(SecurityIssue(
                                    type="vulnerable_dependency",
                                    severity=vuln_info["severity"],
                                    description=f"Potentially vulnerable dependency: {line}",
                                    file_path="requirements.txt",
                                    recommendation=f"Update to {package_name}>={version_constraint}",
                                    cve_id=vuln_info["cve"],
                                    references=[f"https://nvd.nist.gov/vuln/detail/{vuln_info['cve']}"]
                                ))
            except Exception as e:
                logger.warning(f"Error analyzing requirements.txt: {e}")
        
        # JavaScript dependencies
        if package_json.exists():
            try:
                async with aiofiles.open(package_json, "r") as f:
                    content = await f.read()
                    data = json.loads(content)
                    
                    # Check dependencies and devDependencies
                    dependencies = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
                    
                    # Check for vulnerable dependencies (simplified example)
                    vulnerable_deps = {
                        "lodash": {
                            "version": "4.17.20",
                            "severity": SeverityLevel.HIGH,
                            "cve": "CVE-2021-23337",
                            "description": "Prototype pollution in Lodash",
                        },
                        "axios": {
                            "version": "0.21.1",
                            "severity": SeverityLevel.MEDIUM,
                            "cve": "CVE-2021-3749",
                            "description": "Server-side request forgery in Axios",
                        }
                    }
                    
                    for dep_name, dep_version in dependencies.items():
                        if dep_name in vulnerable_deps:
                            vuln_info = vulnerable_deps[dep_name]
                            # Remove version prefix characters
                            clean_version = dep_version.lstrip("^~=v")
                            
                            # Simple version comparison (in a real implementation, use semver)
                            if clean_version <= vuln_info["version"]:
                                issues.append(SecurityIssue(
                                    type="vulnerable_dependency",
                                    severity=vuln_info["severity"],
                                    description=f"Vulnerable dependency: {dep_name}@{dep_version}",
                                    file_path="package.json",
                                    recommendation=f"Update {dep_name} to a version newer than {vuln_info['version']}",
                                    cve_id=vuln_info["cve"],
                                    references=[f"https://nvd.nist.gov/vuln/detail/{vuln_info['cve']}"]
                                ))
            except Exception as e:
                logger.warning(f"Error analyzing package.json: {e}")
        
        # Rust dependencies
        if cargo_toml.exists():
            try:
                async with aiofiles.open(cargo_toml, "r") as f:
                    content = await f.read()
                    
                    # Simple regex-based parsing (in a real implementation, use a proper TOML parser)
                    dependencies_section = re.search(r"\[dependencies\](.*?)(\[|\Z)", content, re.DOTALL)
                    if dependencies_section:
                        deps_content = dependencies_section.group(1)
                        
                        # Check for vulnerable dependencies (simplified example)
                        vulnerable_deps = {
                            "serde": {
                                "version": "1.0.136",
                                "severity": SeverityLevel.MEDIUM,
                                "cve": "RUSTSEC-2022-0013",
                                "description": "Vulnerability in Serde",
                            },
                            "tokio": {
                                "version": "1.15.0",
                                "severity": SeverityLevel.LOW,
                                "cve": "RUSTSEC-2021-0124",
                                "description": "Memory leak in Tokio",
                            }
                        }
                        
                        for dep_name, vuln_info in vulnerable_deps.items():
                            dep_pattern = rf"{dep_name}\s*=\s*[\"']([^\"']+)[\"']"
                            dep_match = re.search(dep_pattern, deps_content)
                            if dep_match:
                                dep_version = dep_match.group(1)
                                
                                # Simple version comparison (in a real implementation, use semver)
                                if dep_version <= vuln_info["version"]:
                                    issues.append(SecurityIssue(
                                        type="vulnerable_dependency",
                                        severity=vuln_info["severity"],
                                        description=f"Vulnerable dependency: {dep_name} {dep_version}",
                                        file_path="Cargo.toml",
                                        recommendation=f"Update {dep_name} to a version newer than {vuln_info['version']}",
                                        cve_id=vuln_info["cve"],
                                        references=[f"https://rustsec.org/advisories/{vuln_info['cve']}.html"]
                                    ))
            except Exception as e:
                logger.warning(f"Error analyzing Cargo.toml: {e}")
        
        return issues
    
    async def _check_license_compliance(self, directory: Path) -> List[SecurityIssue]:
        """Check license compliance in the package."""
        logger.info(f"Checking license compliance in {directory}")
        issues = []
        
        # Look for license files
        license_files = list(directory.glob("LICENSE*")) + list(directory.glob("COPYING*"))
        
        if not license_files:
            issues.append(SecurityIssue(
                type="license_missing",
                severity=SeverityLevel.MEDIUM,
                description="No license file found",
                recommendation="Add a LICENSE file to clarify the terms of use"
            ))
            return issues
        
        # Check license content
        for license_file in license_files:
            try:
                async with aiofiles.open(license_file, "r", errors="ignore") as f:
                    content = await f.read()
                    
                    # Check for GPL license (which might require special handling)
                    if re.search(r"GNU\s+General\s+Public\s+License", content, re.IGNORECASE):
                        issues.append(SecurityIssue(
                            type="license_gpl",
                            severity=SeverityLevel.INFO,
                            description="GPL license detected",
                            file_path=str(license_file.relative_to(directory)),
                            recommendation="Verify compliance with GPL requirements"
                        ))
                    
                    # Check for proprietary license
                    if re.search(r"proprietary|confidential|not\s+for\s+distribution", content, re.IGNORECASE):
                        issues.append(SecurityIssue(
                            type="license_proprietary",
                            severity=SeverityLevel.HIGH,
                            description="Proprietary license detected",
                            file_path=str(license_file.relative_to(directory)),
                            recommendation="Review license terms for compatibility with NeuroStore policies"
                        ))
            except Exception as e:
                logger.warning(f"Error analyzing license file {license_file}: {e}")
        
        return issues
    
    async def _check_file_types(self, directory: Path) -> List[SecurityIssue]:
        """Check for banned file types in the package."""
        logger.info(f"Checking file types in {directory}")
        issues = []
        
        blocked_patterns = [re.compile(pattern) for pattern in self.config["blocked_file_patterns"]]
        
        for file_path in directory.glob("**/*"):
            if file_path.is_file():
                # Check against blocked patterns
                file_name = file_path.name.lower()
                for pattern in blocked_patterns:
                    if pattern.search(file_name):
                        issues.append(SecurityIssue(
                            type="blocked_file_type",
                            severity=SeverityLevel.HIGH,
                            description=f"Blocked file type detected: {file_name}",
                            file_path=str(file_path.relative_to(directory)),
                            recommendation="Remove this file or replace it with an allowed alternative"
                        ))
                        break
                
                # Check file size
                if file_path.stat().st_size > self.config["max_file_size_mb"] * 1024 * 1024:
                    issues.append(SecurityIssue(
                        type="file_too_large",
                        severity=SeverityLevel.MEDIUM,
                        description=f"File exceeds maximum size limit: {file_name}",
                        file_path=str(file_path.relative_to(directory)),
                        recommendation=f"Reduce file size to under {self.config['max_file_size_mb']} MB"
                    ))
        
        return issues
    
    async def _static_code_analysis(self, directory: Path) -> List[SecurityIssue]:
        """Perform static code analysis on the package."""
        logger.info(f"Performing static code analysis on {directory}")
        issues = []
        
        # Define security patterns to check
        security_patterns = {
            "sql_injection": {
                "pattern": r"SELECT\s+.*\s+FROM\s+.*\s+WHERE\s+.*\s*\+\s*",
                "description": "Potential SQL injection",
                "severity": SeverityLevel.CRITICAL,
                "recommendation": "Use parameterized queries",
                "file_types": [".py", ".js", ".php"]
            },
            "hardcoded_credentials": {
                "pattern": r"password\s*=\s*['\"][^'\"]+['\"]|api_key\s*=\s*['\"][^'\"]+['\"]",
                "description": "Hardcoded credentials",
                "severity": SeverityLevel.HIGH,
                "recommendation": "Use environment variables or a secure vault",
                "file_types": [".py", ".js", ".ts", ".java", ".php", ".rb", ".go"]
            },
            "insecure_random": {
                "pattern": r"random\.|Math\.random\(\)",
                "description": "Insecure random number generation",
                "severity": SeverityLevel.MEDIUM,
                "recommendation": "Use cryptographically secure random functions",
                "file_types": [".py", ".js", ".ts", ".java"]
            },
            "xss_vulnerability": {
                "pattern": r"innerHTML\s*=|document\.write\(|eval\(",
                "description": "Potential XSS vulnerability",
                "severity": SeverityLevel.HIGH,
                "recommendation": "Use safe DOM manipulation methods",
                "file_types": [".js", ".ts", ".html"]
            },
            "command_injection": {
                "pattern": r"exec\s*\(.*\$|system\s*\(.*\$|shell_exec\s*\(.*\$",
                "description": "Potential command injection",
                "severity": SeverityLevel.CRITICAL,
                "recommendation": "Avoid shell commands with user input",
                "file_types": [".php", ".py", ".js", ".rb"]
            }
        }
        
        for file_path in directory.glob("**/*"):
            if file_path.is_file():
                file_suffix = file_path.suffix.lower()
                
                for check_name, check_info in security_patterns.items():
                    if file_suffix in check_info["file_types"]:
                        try:
                            async with aiofiles.open(file_path, "r", errors="ignore") as f:
                                content = await f.read()
                                
                                pattern = re.compile(check_info["pattern"])
                                matches = pattern.finditer(content)
                                
                                for match in matches:
                                    # Calculate line number
                                    line_number = content[:match.start()].count("\n") + 1
                                    
                                    issues.append(SecurityIssue(
                                        type=check_name,
                                        severity=check_info["severity"],
                                        description=check_info["description"],
                                        file_path=str(file_path.relative_to(directory)),
                                        line_number=line_number,
                                        recommendation=check_info["recommendation"]
                                    ))
                        except Exception as e:
                            logger.warning(f"Error analyzing file {file_path}: {e}")
        
        return issues
    
    async def _analyze_dependencies(self, directory: Path) -> List[SecurityIssue]:
        """Analyze dependencies for security issues."""
        logger.info(f"Analyzing dependencies in {directory}")
        issues = []
        
        # Check for dependency files
        dependency_files = {
            "requirements.txt": "python",
            "package.json": "javascript",
            "Cargo.toml": "rust",
            "go.mod": "go",
            "pom.xml": "java",
            "build.gradle": "java"
        }
        
        for filename, language in dependency_files.items():
            file_path = directory / filename
            if file_path.exists():
                logger.info(f"Found {language} dependency file: {filename}")
                
                # In a real implementation, this would use language-specific tools
                # to analyze dependencies (e.g., safety for Python, npm audit for JavaScript)
                
                # For demonstration, we'll add a generic issue
                issues.append(SecurityIssue(
                    type="dependency_check",
                    severity=SeverityLevel.INFO,
                    description=f"Dependency file found: {filename}",
                    file_path=filename,
                    recommendation="Run a dependency vulnerability scan"
                ))
        
        return issues
    
    def _calculate_summary(self, issues: List[SecurityIssue]) -> Dict[str, int]:
        """Calculate summary statistics for the scan results."""
        summary = {
            "critical": 0,
            "high": 0,
            "medium": 0,
            "low": 0,
            "info": 0,
            "total": len(issues)
        }
        
        for issue in issues:
            summary[issue.severity] += 1
        
        return summary
    
    def _calculate_risk_score(self, issues: List[SecurityIssue]) -> float:
        """Calculate an overall risk score based on the issues found."""
        if not issues:
            return 0.0
        
        weights = self.config["severity_weights"]
        total_weight = sum(weights[issue.severity] for issue in issues)
        max_possible_weight = 100 * len(issues)  # Assuming all issues could be critical
        
        # Scale to 0-100
        if max_possible_weight == 0:
            return 0.0
        
        return min(100.0, (total_weight / max_possible_weight) * 100)


# Create a singleton instance
scanner = SecurityScanner()

async def scan_package_file(package_file: UploadFile, package_id: str, package_name: str, package_version: str) -> ScanResult:
    """
    Scan a package file for security issues.
    
    Args:
        package_file: The uploaded package file
        package_id: The package ID
        package_name: The package name
        package_version: The package version
        
    Returns:
        ScanResult: The result of the security scan
    """
    return await scanner.scan_package(package_file, package_id, package_name, package_version)
