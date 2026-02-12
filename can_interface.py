"""CAN bus interface wrapper for NavQ Plus using python-can SocketCAN."""

import can


def setup_bus(channel="can0", bitrate=500000):
    """Create and return a python-can Bus instance for classical CAN.

    Args:
        channel: CAN interface name (e.g. 'can0', 'can1', 'vcan0').
        bitrate: Bitrate (used for info display only; actual bitrate
                 is configured via 'ip link set' before running this tool).

    Returns:
        can.Bus instance.

    Raises:
        can.CanError: If the interface is not available or not up.
    """
    return can.Bus(channel=channel, interface="socketcan", fd=False)


def send_message(bus, arb_id, data, is_extended=False):
    """Send a single CAN message.

    Args:
        bus: Active can.Bus instance.
        arb_id: Arbitration ID (integer).
        data: Bytes-like payload (max 8 bytes for classical CAN).
        is_extended: Use extended (29-bit) arbitration ID.

    Raises:
        can.CanError: On send failure.
    """
    msg = can.Message(
        arbitration_id=arb_id,
        data=data,
        is_extended_id=is_extended,
        is_fd=False,
    )
    bus.send(msg)
    return msg


def send_periodic(bus, arb_id, data, period, is_extended=False):
    """Start periodically sending a CAN message.

    Args:
        bus: Active can.Bus instance.
        arb_id: Arbitration ID (integer).
        data: Bytes-like payload (max 8 bytes for classical CAN).
        period: Send interval in seconds.
        is_extended: Use extended (29-bit) arbitration ID.

    Returns:
        Periodic task handle (can.CyclicSendTaskABC).
    """
    msg = can.Message(
        arbitration_id=arb_id,
        data=data,
        is_extended_id=is_extended,
        is_fd=False,
    )
    task = bus.send_periodic(msg, period)
    return task


def stop_periodic(task):
    """Stop a periodic send task.

    Args:
        task: Task handle returned by send_periodic().
    """
    task.stop()


def modify_periodic(task, arb_id, data, is_extended=False):
    """Update the data of a running periodic send task.

    Args:
        task: Active periodic task handle.
        arb_id: Arbitration ID (integer).
        data: New bytes-like payload (max 8 bytes for classical CAN).
        is_extended: Use extended (29-bit) arbitration ID.
    """
    msg = can.Message(
        arbitration_id=arb_id,
        data=data,
        is_extended_id=is_extended,
        is_fd=False,
    )
    task.modify_data(msg)
