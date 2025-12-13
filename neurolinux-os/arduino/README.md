# NeuroLinux Arduino CAN Bridge Firmware

Firmware for Arduino Uno + MCP2515 CAN Shield to act as a USB-to-CAN bridge.

## Hardware Required

- Arduino Uno (or compatible)
- MCP2515 CAN Shield (uses SPI)
- CAN bus connection (CAN-H, CAN-L, GND)

## Wiring

The MCP2515 CAN Shield connects via SPI:

| MCP2515 Pin | Arduino Pin |
|-------------|-------------|
| CS          | 10          |
| SI (MOSI)   | 11          |
| SO (MISO)   | 12          |
| SCK         | 13          |
| INT         | 2           |
| VCC         | 5V          |
| GND         | GND         |

## Dependencies

Install the MCP_CAN library:

1. Open Arduino IDE
2. Go to **Sketch** → **Include Library** → **Manage Libraries**
3. Search for "mcp_can"
4. Install **MCP_CAN** by Cory J. Fowler

## Upload Firmware

1. Open `neurolinux_can_bridge.ino` in Arduino IDE
2. Select **Tools** → **Board** → **Arduino Uno**
3. Select the correct **Port**
4. Click **Upload**

## Testing

After upload, the Arduino LED will blink 3 times to indicate ready.

Test with the Pi:

```bash
# Check Arduino is detected
ls -l /dev/ttyACM0

# Test with Python
python3 -c "
import serial
ser = serial.Serial('/dev/ttyACM0', 115200, timeout=1)
import time
time.sleep(2)
ser.write(b'V\r')
time.sleep(0.1)
print('Version:', ser.read(20))
ser.close()
"
```

## SLCAN Protocol

The firmware implements SLCAN (Serial Line CAN) protocol:

| Command | Description | Example |
|---------|-------------|---------|
| `S0-S8` | Set CAN speed | `S6\r` (500kbps) |
| `O` | Open CAN channel | `O\r` |
| `C` | Close CAN channel | `C\r` |
| `tiiildd..` | Send standard frame | `t1234DEADBEEF\r` |
| `Tiiiiiiiildd..` | Send extended frame | `T123456784DEADBEEF\r` |
| `V` | Get version | `V\r` → `V1020\r` |
| `N` | Get serial | `N\r` → `NNLNX\r` |

## CAN Speed Codes

| Code | Bitrate |
|------|---------|
| S0 | 10 kbps |
| S1 | 20 kbps |
| S2 | 50 kbps |
| S3 | 100 kbps |
| S4 | 125 kbps |
| S5 | 250 kbps |
| S6 | 500 kbps |
| S7 | 800 kbps |
| S8 | 1000 kbps |

## Integration with NeuroLinux

The Arduino CAN bridge integrates with NeuroLinux via:

```python
from neurolinux.can.arduino_can_bridge import ArduinoCANBridge, ArduinoCANConfig

config = ArduinoCANConfig(
    port="/dev/ttyACM0",
    can_bitrate=500000
)

bridge = ArduinoCANBridge(config)
await bridge.connect()

# Send NIS Protocol message
await bridge.send_nis(NISMessageID.HEARTBEAT, uptime_sec=1)

await bridge.disconnect()
```
