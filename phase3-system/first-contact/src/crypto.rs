//! Cryptography module

use anyhow::Result;
use chacha20poly1305::{
    aead::{Aead, AeadCore, KeyInit, OsRng},
    ChaCha20Poly1305,
};
use std::fs;
use std::path::Path;
use tracing::info;

pub async fn generate_keys(output: &Path) -> Result<()> {
    // Mock key generation for now
    // In production, this would use proper Ed25519 key generation

    // Create output directory
    if let Some(parent) = output.parent() {
        fs::create_dir_all(parent)?;
    }

    // Generate mock keys
    let private_key = b"MOCK_PRIVATE_KEY_32_BYTES_______";
    let public_key = b"MOCK_PUBLIC_KEY_32_BYTES________";

    // Save private key
    let private_path = output.join("device.key");
    fs::write(&private_path, private_key)?;
    info!("Private key saved to {:?}", private_path);

    // Save public key
    let public_path = output.join("device.pub");
    fs::write(&public_path, public_key)?;
    info!("Public key saved to {:?}", public_path);

    // Set secure permissions (Unix only)
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let mut perms = fs::metadata(&private_path)?.permissions();
        perms.set_mode(0o600);
        fs::set_permissions(&private_path, perms)?;
    }

    info!("Note: Using mock keys for development");

    Ok(())
}

pub fn encrypt_data(data: &[u8], key: &[u8]) -> Result<Vec<u8>> {
    anyhow::ensure!(key.len() == 32, "Key must be exactly 32 bytes for ChaCha20-Poly1305");
    let cipher = ChaCha20Poly1305::new_from_slice(key)
        .map_err(|e| anyhow::anyhow!("Invalid key: {:?}", e))?;
    let nonce = ChaCha20Poly1305::generate_nonce(&mut OsRng);
    let ciphertext = cipher
        .encrypt(&nonce, data)
        .map_err(|e| anyhow::anyhow!("Encryption failed: {:?}", e))?;
    // Output: 12-byte nonce || ciphertext+tag
    let mut output = Vec::with_capacity(12 + ciphertext.len());
    output.extend_from_slice(&nonce);
    output.extend_from_slice(&ciphertext);
    Ok(output)
}

pub fn decrypt_data(data: &[u8], key: &[u8]) -> Result<Vec<u8>> {
    anyhow::ensure!(key.len() == 32, "Key must be exactly 32 bytes for ChaCha20-Poly1305");
    anyhow::ensure!(data.len() > 12, "Ciphertext too short (must be > 12 bytes)");
    let cipher = ChaCha20Poly1305::new_from_slice(key)
        .map_err(|e| anyhow::anyhow!("Invalid key: {:?}", e))?;
    let (nonce_bytes, ciphertext) = data.split_at(12);
    let nonce = chacha20poly1305::Nonce::from_slice(nonce_bytes);
    let plaintext = cipher
        .decrypt(nonce, ciphertext)
        .map_err(|e| anyhow::anyhow!("Decryption failed (bad key or corrupted data): {:?}", e))?;
    Ok(plaintext)
}
