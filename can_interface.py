"""CAN bus interface wrapper for NavQ Plus using python-can SocketCAN."""

import can


def setup_bus(channel="can0", fd=False, bitrate=500000, dbitrate=2000000):
    """Create and return a python-can Bus instance.

    Args:
        channel: CAN interface name (e.g. 'can0', 'can1', 'vcan0').
        fd: Enable CAN FD support.
        bitrate: Nominal bitrate (used for info display only; actual bitrate
                 is configured via 'ip link set' before running this tool).
        dbitrate: Data bitrate for CAN FD (info display only).

    Returns:
        can.Bus instance.

    Raises:
        can.CanError: If the interface is not available or not up.
    """
    return can.Bus(channel=channel, interface="socketcan", fd=fd)


def send_message(bus, arb_id, data, is_fd=False, is_extended=False):
    """Send a single CAN message.

    Args:
        bus: Active can.Bus instance.
        arb_id: Arbitration ID (integer).
        data: Bytes-like payload.
        is_fd: Send as CAN FD frame.
        is_extended: Use extended (29-bit) arbitration ID.

    Raises:
        can.CanError: On send failure.
    """
    msg = can.Message(
        arbitration_id=arb_id,
        data=data,
        is_extended_id=is_extended,
        is_fd=is_fd,
    )
    bus.send(msg)
    return msg


def send_periodic(bus, arb_id, data, period, is_fd=False, is_extended=False):
    """Start periodically sending a CAN message.

    Args:
        bus: Active can.Bus instance.
        arb_id: Arbitration ID (integer).
        data: Bytes-like payload.
        period: Send interval in seconds.
        is_fd: Send as CAN FD frame.
        is_extended: Use extended (29-bit) arbitration ID.

    Returns:
        Periodic task handle (can.CyclicSendTaskABC).
    """
    msg = can.Message(
        arbitration_id=arb_id,
        data=data,
        is_extended_id=is_extended,
        is_fd=is_fd,
    )
    task = bus.send_periodic(msg, period)
    return task


def stop_periodic(task):
    """Stop a periodic send task.

    Args:
        task: Task handle returned by send_periodic().
    """
    task.stop()


def modify_periodic(task, arb_id, data, is_fd=False, is_extended=False):
    """Update the data of a running periodic send task.

    Args:
        task: Active periodic task handle.
        arb_id: Arbitration ID (integer).
        data: New bytes-like payload.
        is_fd: Send as CAN FD frame.
        is_extended: Use extended (29-bit) arbitration ID.
    """
    msg = can.Message(
        arbitration_id=arb_id,
        data=data,
        is_extended_id=is_extended,
        is_fd=is_fd,
    )
    task.modify_data(msg)
