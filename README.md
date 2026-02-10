# NavQ Plus CAN Sender

Interactive CLI tool for sending CAN/CAN FD messages from an NXP NavQ Plus board. Load a DBC file, browse messages, set signal values, and send single-shot or periodic frames.

## Hardware

The NavQ Plus has two CAN interfaces with TJA1463 SIC PHY transceivers:

| Interface | Linux Name | Connectors |
|-----------|-----------|------------|
| CAN1      | `can0`    | J21, J22   |
| CAN2      | `can1`    | J19, J20   |

## Setup

### 1. Bring up the CAN interface

```bash
# Classic CAN at 500 kbit/s
sudo ip link set can0 up type can bitrate 500000

# CAN FD at 500k nominal / 2M data
sudo ip link set can0 up type can bitrate 500000 dbitrate 2000000 fd on
```

To bring the interface down:

```bash
sudo ip link set can0 down
```

### 2. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the tool

```bash
python3 can_sender.py
```

## Usage

The interactive menu lets you:

1. **Load DBC file** — Parse a `.dbc` file to get message and signal definitions
2. **Select CAN interface** — Choose `can0`, `can1`, `vcan0`, or custom; toggle CAN FD; set bitrates
3. **Browse messages** — List all messages from the DBC, view signal details (range, unit, choices)
4. **Send message** — Pick a DBC message, enter signal values, send single-shot or periodic
5. **Manage periodic sends** — List active cyclic sends, stop or modify data on the fly
6. **Send raw message** — Send arbitrary CAN ID and hex data without a DBC file

## Testing without hardware (virtual CAN)

You can test on any Linux machine using a virtual CAN interface:

```bash
sudo modprobe vcan
sudo ip link add dev vcan0 type vcan
sudo ip link set vcan0 up
```

Run the tool with `vcan0` as the interface. Monitor traffic in another terminal:

```bash
candump vcan0
```
