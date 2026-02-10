"""DBC file manager using cantools for message/signal operations."""

import cantools


def load_dbc(filepath):
    """Load a DBC file and return the database object.

    Args:
        filepath: Path to the .dbc file.

    Returns:
        cantools.database.Database object.

    Raises:
        FileNotFoundError: If the file doesn't exist.
        cantools.database.UnsupportedDatabaseFormatError: On parse failure.
    """
    return cantools.database.load_file(filepath)


def list_messages(db):
    """List all messages in the database.

    Args:
        db: cantools Database object.

    Returns:
        List of dicts with keys: name, id, id_hex, length, signals.
    """
    results = []
    for msg in db.messages:
        results.append({
            "name": msg.name,
            "id": msg.frame_id,
            "id_hex": f"0x{msg.frame_id:03X}",
            "length": msg.length,
            "signals": [s.name for s in msg.signals],
        })
    return sorted(results, key=lambda m: m["id"])


def get_message_details(db, msg_name):
    """Get full details for a specific message.

    Args:
        db: cantools Database object.
        msg_name: Message name string.

    Returns:
        Dict with message info and a list of signal detail dicts.

    Raises:
        KeyError: If message name not found.
    """
    msg = db.get_message_by_name(msg_name)
    signals = []
    for s in msg.signals:
        sig_info = {
            "name": s.name,
            "start_bit": s.start,
            "length": s.length,
            "byte_order": s.byte_order,
            "scale": s.scale,
            "offset": s.offset,
            "minimum": s.minimum,
            "maximum": s.maximum,
            "unit": s.unit or "",
            "choices": s.choices,
        }
        signals.append(sig_info)
    return {
        "name": msg.name,
        "id": msg.frame_id,
        "id_hex": f"0x{msg.frame_id:03X}",
        "length": msg.length,
        "is_extended": msg.is_extended_frame,
        "signals": signals,
    }


def encode_message(db, msg_name, signal_values):
    """Encode signal values into raw CAN data bytes.

    Args:
        db: cantools Database object.
        msg_name: Message name string.
        signal_values: Dict mapping signal names to numeric values.

    Returns:
        bytes: Encoded CAN payload.

    Raises:
        KeyError: If message or signal name not found.
        cantools.database.EncodeError: On encoding failure.
    """
    msg = db.get_message_by_name(msg_name)
    return msg.encode(signal_values)


def decode_message(db, msg_name_or_id, data):
    """Decode raw CAN data bytes back to signal values.

    Args:
        db: cantools Database object.
        msg_name_or_id: Message name (str) or arbitration ID (int).
        data: Raw CAN payload bytes.

    Returns:
        Dict mapping signal names to decoded values.
    """
    if isinstance(msg_name_or_id, str):
        msg = db.get_message_by_name(msg_name_or_id)
        return msg.decode(data)
    return db.decode_message(msg_name_or_id, data)
