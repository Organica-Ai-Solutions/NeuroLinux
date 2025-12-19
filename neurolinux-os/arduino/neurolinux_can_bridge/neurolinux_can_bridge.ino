/*
 * NeuroLinux CAN Bridge Firmware
 * 
 * Runs on Arduino Uno with MCP2515 CAN Shield
 * Implements SLCAN protocol over USB serial for communication with Pi
 * 
 * Hardware: Arduino Uno + MCP2515 CAN Shield (SPI)
 * Protocol: SLCAN (Serial Line CAN)
 * 
 * SLCAN Commands:
 *   S0-S8  - Set CAN bitrate
 *   O      - Open CAN channel
 *   C      - Close CAN channel
 *   tiiildd..  - Transmit standard frame
 *   Tiiiiiiiildd.. - Transmit extended frame
 *   V      - Get version
 *   N      - Get serial number
 * 
 * Wiring (MCP2515 CAN Shield):
 *   CS   -> Pin 10
 *   SI   -> Pin 11 (MOSI)
 *   SO   -> Pin 12 (MISO)
 *   SCK  -> Pin 13
 *   INT  -> Pin 2
 */

#include <SPI.h>
#include <mcp_can.h>

// Pin definitions
#define CAN_CS_PIN 10
#define CAN_INT_PIN 2

// SLCAN settings
#define SERIAL_BAUD 115200
#define SLCAN_MTU 32

// CAN controller
MCP_CAN CAN(CAN_CS_PIN);

// State
bool canOpen = false;
uint8_t canSpeed = CAN_500KBPS;  // Default 500kbps
char slcanBuffer[SLCAN_MTU];
uint8_t slcanIndex = 0;

// LED for status
#define LED_PIN 13

void setup() {
  // Initialize serial
  Serial.begin(SERIAL_BAUD);
  while (!Serial) {
    ; // Wait for serial port
  }
  
  // Initialize LED
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, LOW);
  
  // Initialize CAN interrupt pin
  pinMode(CAN_INT_PIN, INPUT);
  
  // Flash LED to indicate ready
  for (int i = 0; i < 3; i++) {
    digitalWrite(LED_PIN, HIGH);
    delay(100);
    digitalWrite(LED_PIN, LOW);
    delay(100);
  }
}

void loop() {
  // Process serial commands
  while (Serial.available()) {
    char c = Serial.read();
    
    if (c == '\r' || c == '\n') {
      if (slcanIndex > 0) {
        slcanBuffer[slcanIndex] = '\0';
        processSlcanCommand(slcanBuffer);
        slcanIndex = 0;
      }
    } else if (slcanIndex < SLCAN_MTU - 1) {
      slcanBuffer[slcanIndex++] = c;
    }
  }
  
  // Check for received CAN messages
  if (canOpen && !digitalRead(CAN_INT_PIN)) {
    receiveCAN();
  }
}

void processSlcanCommand(char* cmd) {
  switch (cmd[0]) {
    case 'S':  // Set speed
      setCanSpeed(cmd[1]);
      Serial.print('\r');
      break;
      
    case 'O':  // Open channel
      openCAN();
      break;
      
    case 'C':  // Close channel
      closeCAN();
      break;
      
    case 't':  // Transmit standard frame
      transmitStandardFrame(cmd);
      break;
      
    case 'T':  // Transmit extended frame
      transmitExtendedFrame(cmd);
      break;
      
    case 'r':  // Transmit standard RTR
      transmitStandardRTR(cmd);
      break;
      
    case 'R':  // Transmit extended RTR
      transmitExtendedRTR(cmd);
      break;
      
    case 'V':  // Version
      Serial.print("V1020\r");  // Version 1.02.0
      break;
      
    case 'N':  // Serial number
      Serial.print("NNLNX\r");  // NeuroLinux
      break;
      
    case 'F':  // Status flags
      Serial.print("F00\r");
      break;
      
    default:
      Serial.print('\a');  // Bell for unknown command
      break;
  }
}

void setCanSpeed(char speedCode) {
  switch (speedCode) {
    case '0': canSpeed = CAN_10KBPS; break;
    case '1': canSpeed = CAN_20KBPS; break;
    case '2': canSpeed = CAN_50KBPS; break;
    case '3': canSpeed = CAN_100KBPS; break;
    case '4': canSpeed = CAN_125KBPS; break;
    case '5': canSpeed = CAN_250KBPS; break;
    case '6': canSpeed = CAN_500KBPS; break;
    case '7': canSpeed = CAN_500KBPS; break;  // 800k not supported, use 500k
    case '8': canSpeed = CAN_1000KBPS; break;
    default: break;
  }
}

void openCAN() {
  if (CAN.begin(MCP_ANY, canSpeed, MCP_8MHZ) == CAN_OK) {
    CAN.setMode(MCP_NORMAL);
    canOpen = true;
    digitalWrite(LED_PIN, HIGH);
    Serial.print('\r');
  } else {
    Serial.print('\a');
  }
}

void closeCAN() {
  CAN.setMode(MCP_SLEEP);
  canOpen = false;
  digitalWrite(LED_PIN, LOW);
  Serial.print('\r');
}

void transmitStandardFrame(char* cmd) {
  // Format: tiiildd...
  // iii = 3 hex digits for ID
  // l = 1 hex digit for length
  // dd = data bytes
  
  if (strlen(cmd) < 5) {
    Serial.print('\a');
    return;
  }
  
  // Parse ID (3 hex digits)
  unsigned long id = hexToLong(cmd + 1, 3);
  
  // Parse length
  uint8_t len = hexToByte(cmd[4]);
  if (len > 8) len = 8;
  
  // Parse data
  uint8_t data[8] = {0};
  for (uint8_t i = 0; i < len; i++) {
    data[i] = hexToByte2(cmd + 5 + i * 2);
  }
  
  // Send
  if (CAN.sendMsgBuf(id, 0, len, data) == CAN_OK) {
    Serial.print("z\r");  // Success
  } else {
    Serial.print('\a');
  }
}

void transmitExtendedFrame(char* cmd) {
  // Format: Tiiiiiiiildd...
  // iiiiiiii = 8 hex digits for ID
  // l = 1 hex digit for length
  // dd = data bytes
  
  if (strlen(cmd) < 10) {
    Serial.print('\a');
    return;
  }
  
  // Parse ID (8 hex digits)
  unsigned long id = hexToLong(cmd + 1, 8);
  
  // Parse length
  uint8_t len = hexToByte(cmd[9]);
  if (len > 8) len = 8;
  
  // Parse data
  uint8_t data[8] = {0};
  for (uint8_t i = 0; i < len; i++) {
    data[i] = hexToByte2(cmd + 10 + i * 2);
  }
  
  // Send with extended ID
  if (CAN.sendMsgBuf(id, 1, len, data) == CAN_OK) {
    Serial.print("Z\r");  // Success
  } else {
    Serial.print('\a');
  }
}

void transmitStandardRTR(char* cmd) {
  // Format: riiil
  if (strlen(cmd) < 5) {
    Serial.print('\a');
    return;
  }
  
  unsigned long id = hexToLong(cmd + 1, 3);
  uint8_t len = hexToByte(cmd[4]);
  
  // RTR frame - use sendMsgBuf with 3 args (id, len, data)
  // Note: MCP_CAN 1.5.x doesn't support RTR directly, send empty frame
  uint8_t data[8] = {0};
  if (CAN.sendMsgBuf(id, len, data) == CAN_OK) {
    Serial.print("z\r");
  } else {
    Serial.print('\a');
  }
}

void transmitExtendedRTR(char* cmd) {
  // Format: Riiiiiiiil
  if (strlen(cmd) < 10) {
    Serial.print('\a');
    return;
  }
  
  unsigned long id = hexToLong(cmd + 1, 8);
  uint8_t len = hexToByte(cmd[9]);
  
  // Extended RTR - use sendMsgBuf with extended ID flag
  uint8_t data[8] = {0};
  if (CAN.sendMsgBuf(id, 1, len, data) == CAN_OK) {
    Serial.print("Z\r");
  } else {
    Serial.print('\a');
  }
}

void receiveCAN() {
  unsigned long id;
  uint8_t len;
  uint8_t data[8];
  uint8_t ext;
  
  while (CAN.readMsgBuf(&id, &ext, &len, data) == CAN_OK) {
    // Format response
    if (ext) {
      // Extended frame
      Serial.print('T');
      printHex8(id);
    } else {
      // Standard frame
      Serial.print('t');
      printHex3(id);
    }
    
    // Length
    Serial.print(len, HEX);
    
    // Data
    for (uint8_t i = 0; i < len; i++) {
      printHex2(data[i]);
    }
    
    Serial.print('\r');
  }
}

// Utility functions
unsigned long hexToLong(char* str, uint8_t len) {
  unsigned long result = 0;
  for (uint8_t i = 0; i < len; i++) {
    result = (result << 4) | hexToByte(str[i]);
  }
  return result;
}

uint8_t hexToByte(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  return 0;
}

uint8_t hexToByte2(char* str) {
  return (hexToByte(str[0]) << 4) | hexToByte(str[1]);
}

void printHex2(uint8_t val) {
  if (val < 16) Serial.print('0');
  Serial.print(val, HEX);
}

void printHex3(unsigned long val) {
  if (val < 0x100) Serial.print('0');
  if (val < 0x10) Serial.print('0');
  Serial.print(val, HEX);
}

void printHex8(unsigned long val) {
  for (int i = 7; i >= 0; i--) {
    Serial.print((val >> (i * 4)) & 0xF, HEX);
  }
}
