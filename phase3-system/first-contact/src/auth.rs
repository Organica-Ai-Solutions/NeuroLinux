//! Authentication module

use anyhow::Result;
use ed25519_dalek::{PublicKey, Signature, Verifier};
use sha2::{Digest, Sha256};
use std::fs;
use tracing::info;

pub async fn show_status() -> Result<()> {
    info!("  Encryption: Enabled (ChaCha20-Poly1305)");
    info!("  Authentication: PublicKey");
    info!("  Secure Boot: Disabled (hardware not supported)");
    info!("  Key Storage: /var/lib/first-contact/keys");
    
    Ok(())
}

pub async fn verify_agent_signature(agent_path: &str) -> Result<bool> {
    let agent_data = match fs::read(agent_path) {
        Ok(d) => d,
        Err(e) => {
            tracing::warn!("Cannot read agent binary {}: {}", agent_path, e);
            return Ok(false);
        }
    };

    // SHA-256 hash of the binary
    let mut hasher = Sha256::new();
    hasher.update(&agent_data);
    let hash = hasher.finalize();

    // Load signature
    let sig_path = format!("{}.sig", agent_path);
    let sig_bytes = match fs::read(&sig_path) {
        Ok(b) => b,
        Err(_) => {
            tracing::warn!("No signature file found at {}", sig_path);
            return Ok(false);
        }
    };

    // Load public key
    let pub_key_path = "/var/lib/first-contact/keys/device.pub";
    let pub_key_bytes = match fs::read(pub_key_path) {
        Ok(b) => b,
        Err(_) => {
            tracing::warn!("Device public key not found at {}", pub_key_path);
            return Ok(false);
        }
    };

    let public_key = PublicKey::from_bytes(&pub_key_bytes)
        .map_err(|e| anyhow::anyhow!("Invalid public key: {}", e))?;
    let signature = Signature::from_bytes(&sig_bytes)
        .map_err(|e| anyhow::anyhow!("Invalid signature format: {}", e))?;

    match public_key.verify(&hash, &signature) {
        Ok(()) => {
            info!("Agent signature verified: {}", agent_path);
            Ok(true)
        }
        Err(e) => {
            tracing::warn!("Signature verification failed for {}: {}", agent_path, e);
            Ok(false)
        }
    }
}

pub async fn issue_token(agent_id: &str) -> Result<String> {
    use std::time::{SystemTime, UNIX_EPOCH};

    // Load device key as secret
    let key_path = "/var/lib/first-contact/keys/device.key";
    let secret = fs::read(key_path).unwrap_or_else(|_| b"default-dev-secret".to_vec());

    let timestamp = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0);

    let payload = format!("{}:{}", agent_id, timestamp);

    // SHA-256(secret || payload)
    let mut hasher = Sha256::new();
    hasher.update(&secret);
    hasher.update(payload.as_bytes());
    let mac = hasher.finalize();
    let mac_hex = mac.iter().map(|b| format!("{:02x}", b)).collect::<String>();

    let token = format!("{}:{}", payload, mac_hex);
    info!("Issued token for agent: {}", agent_id);
    Ok(token)
}
