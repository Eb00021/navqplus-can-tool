#!/usr/bin/env python3
"""NavQ Plus CAN Sender — Interactive CLI for sending CAN messages."""

import sys
import os

import can

from dbc_manager import (
    load_dbc,
    list_messages,
    get_message_details,
    encode_message,
)
from can_interface import (
    setup_bus,
    send_message,
    send_periodic,
    stop_periodic,
    modify_periodic,
)


class CANSenderApp:
    def __init__(self):
        self.db = None
        self.dbc_path = None
        self.bus = None
        self.channel = "can0"
        self.fd = True
        self.bitrate = 500000
        self.dbitrate = 2000000
        self.periodic_tasks = {}  # label -> {task, arb_id, data, period, msg_name}

    # ── Bus Management ───────────────────────────────────────────────

    def connect_bus(self):
        """Create or recreate the CAN bus connection."""
        if self.bus is not None:
            self._stop_all_periodic()
            self.bus.shutdown()
        try:
            self.bus = setup_bus(
                channel=self.channel,
                fd=self.fd,
                bitrate=self.bitrate,
                dbitrate=self.dbitrate,
            )
            print(f"\n  Connected to {self.channel} (FD: {'on' if self.fd else 'off'})")
        except (can.CanError, OSError) as e:
            self.bus = None
            print(f"\n  ERROR: Could not open {self.channel}: {e}")
            print(f"  Make sure the interface is up:")
            if self.fd:
                print(f"    sudo ip link set {self.channel} up type can "
                      f"bitrate {self.bitrate} dbitrate {self.dbitrate} fd on")
            else:
                print(f"    sudo ip link set {self.channel} up type can "
                      f"bitrate {self.bitrate}")

    def _ensure_bus(self):
        """Check that bus is connected, prompt to connect if not."""
        if self.bus is None:
            print("\n  No CAN bus connected. Connecting now...")
            self.connect_bus()
        return self.bus is not None

    # ── DBC Loading ──────────────────────────────────────────────────

    def menu_load_dbc(self):
        path = input("\n  Enter path to DBC file: ").strip()
        if not path:
            return
        path = os.path.expanduser(path)
        if not os.path.isfile(path):
            print(f"  File not found: {path}")
            return
        try:
            self.db = load_dbc(path)
            self.dbc_path = path
            msgs = list_messages(self.db)
            print(f"  Loaded {len(msgs)} messages from {os.path.basename(path)}")
        except Exception as e:
            print(f"  Failed to load DBC: {e}")

    # ── Interface Configuration ──────────────────────────────────────

    def menu_select_interface(self):
        print(f"\n  Current: {self.channel} | FD: {'on' if self.fd else 'off'} "
              f"| Bitrate: {self.bitrate} | Data bitrate: {self.dbitrate}")
        print()
        print("  1. can0")
        print("  2. can1")
        print("  3. vcan0 (virtual, for testing)")
        print("  4. Custom")
        choice = input("  Select channel [1]: ").strip()
        if choice == "2":
            self.channel = "can1"
        elif choice == "3":
            self.channel = "vcan0"
        elif choice == "4":
            custom = input("  Enter interface name: ").strip()
            if custom:
                self.channel = custom
        else:
            self.channel = "can0"

        fd_choice = input(f"  Enable CAN FD? (y/n) [{'y' if self.fd else 'n'}]: ").strip().lower()
        if fd_choice == "y":
            self.fd = True
        elif fd_choice == "n":
            self.fd = False

        br = input(f"  Nominal bitrate [{self.bitrate}]: ").strip()
        if br:
            try:
                self.bitrate = int(br)
            except ValueError:
                print("  Invalid bitrate, keeping current value.")

        if self.fd:
            dbr = input(f"  Data bitrate [{self.dbitrate}]: ").strip()
            if dbr:
                try:
                    self.dbitrate = int(dbr)
                except ValueError:
                    print("  Invalid data bitrate, keeping current value.")

        self.connect_bus()

    # ── Browse Messages ──────────────────────────────────────────────

    def menu_browse_messages(self):
        if self.db is None:
            print("\n  No DBC loaded. Load one first.")
            return

        msgs = list_messages(self.db)
        print(f"\n  {'#':<4} {'ID':<10} {'Name':<35} {'DLC':<5} Signals")
        print("  " + "-" * 75)
        for i, m in enumerate(msgs, 1):
            sig_str = ", ".join(m["signals"][:3])
            if len(m["signals"]) > 3:
                sig_str += f", ... (+{len(m['signals']) - 3})"
            print(f"  {i:<4} {m['id_hex']:<10} {m['name']:<35} {m['length']:<5} {sig_str}")

        sel = input("\n  Enter message # for details (or Enter to go back): ").strip()
        if not sel:
            return
        try:
            idx = int(sel) - 1
            if 0 <= idx < len(msgs):
                self._show_message_details(msgs[idx]["name"])
            else:
                print("  Invalid selection.")
        except ValueError:
            print("  Invalid input.")

    def _show_message_details(self, msg_name):
        details = get_message_details(self.db, msg_name)
        print(f"\n  Message: {details['name']}")
        print(f"  ID: {details['id_hex']} ({details['id']})")
        print(f"  Length: {details['length']} bytes")
        print(f"  Extended ID: {details['is_extended']}")
        print()
        if details["signals"]:
            print(f"  {'Signal':<25} {'Bits':<8} {'Range':<25} {'Unit':<10} Choices")
            print("  " + "-" * 80)
            for s in details["signals"]:
                range_str = f"[{s['minimum']}, {s['maximum']}]"
                choices_str = ""
                if s["choices"]:
                    items = list(s["choices"].items())[:3]
                    choices_str = ", ".join(f"{v}={k}" for k, v in items)
                    if len(s["choices"]) > 3:
                        choices_str += " ..."
                print(f"  {s['name']:<25} {s['length']:<8} {range_str:<25} "
                      f"{s['unit']:<10} {choices_str}")
        else:
            print("  (no signals defined)")

    # ── Send Message ─────────────────────────────────────────────────

    def menu_send_message(self):
        if self.db is None:
            print("\n  No DBC loaded. Load one first.")
            return
        if not self._ensure_bus():
            return

        msgs = list_messages(self.db)
        print(f"\n  {'#':<4} {'ID':<10} {'Name':<35}")
        print("  " + "-" * 50)
        for i, m in enumerate(msgs, 1):
            print(f"  {i:<4} {m['id_hex']:<10} {m['name']}")

        sel = input("\n  Select message #: ").strip()
        try:
            idx = int(sel) - 1
            if not (0 <= idx < len(msgs)):
                print("  Invalid selection.")
                return
        except ValueError:
            print("  Invalid input.")
            return

        msg_name = msgs[idx]["name"]
        details = get_message_details(self.db, msg_name)
        signal_values = {}

        print(f"\n  Enter signal values for '{msg_name}':")
        print(f"  (Press Enter to use 0 or minimum value)\n")
        for s in details["signals"]:
            default = s["minimum"] if s["minimum"] is not None and s["minimum"] > 0 else 0
            prompt = f"    {s['name']}"
            if s["unit"]:
                prompt += f" ({s['unit']})"
            prompt += f" [{s['minimum']}..{s['maximum']}]"
            if s["choices"]:
                items = list(s["choices"].items())
                choice_str = ", ".join(f"{k}={v}" for k, v in items)
                prompt += f"\n      Choices: {choice_str}"
            prompt += f" [{default}]: "
            val_str = input(prompt).strip()
            if val_str == "":
                signal_values[s["name"]] = default
            else:
                try:
                    signal_values[s["name"]] = float(val_str)
                    if signal_values[s["name"]] == int(signal_values[s["name"]]):
                        signal_values[s["name"]] = int(signal_values[s["name"]])
                except ValueError:
                    print(f"      Invalid value, using {default}")
                    signal_values[s["name"]] = default

        try:
            data = encode_message(self.db, msg_name, signal_values)
        except Exception as e:
            print(f"\n  Encoding error: {e}")
            return

        print(f"\n  Encoded: {data.hex(' ')}")
        print(f"  ID: {details['id_hex']}  Length: {len(data)} bytes")

        mode = input("\n  Send mode — (s)ingle / (p)eriodic / (b)oth [s]: ").strip().lower()

        if mode in ("s", ""):
            try:
                send_message(self.bus, details["id"], data,
                             is_fd=self.fd, is_extended=details["is_extended"])
                print(f"  Sent {details['id_hex']} [{data.hex(' ')}]")
            except can.CanError as e:
                print(f"  Send failed: {e}")

        elif mode == "p":
            self._start_periodic(msg_name, details, data)

        elif mode == "b":
            try:
                send_message(self.bus, details["id"], data,
                             is_fd=self.fd, is_extended=details["is_extended"])
                print(f"  Sent single: {details['id_hex']} [{data.hex(' ')}]")
            except can.CanError as e:
                print(f"  Single send failed: {e}")
            self._start_periodic(msg_name, details, data)

    def _start_periodic(self, msg_name, details, data):
        period_str = input("  Period in ms [100]: ").strip()
        try:
            period_ms = int(period_str) if period_str else 100
        except ValueError:
            period_ms = 100
        period_s = period_ms / 1000.0

        try:
            task = send_periodic(self.bus, details["id"], data,
                                 period_s, is_fd=self.fd,
                                 is_extended=details["is_extended"])
            label = f"{msg_name} ({details['id_hex']}) @ {period_ms}ms"
            self.periodic_tasks[label] = {
                "task": task,
                "arb_id": details["id"],
                "data": data,
                "period": period_s,
                "msg_name": msg_name,
                "is_extended": details["is_extended"],
            }
            print(f"  Periodic send started: {label}")
        except can.CanError as e:
            print(f"  Periodic send failed: {e}")

    # ── Manage Periodic Sends ────────────────────────────────────────

    def menu_manage_periodic(self):
        if not self.periodic_tasks:
            print("\n  No active periodic sends.")
            return

        print(f"\n  Active periodic sends:")
        labels = list(self.periodic_tasks.keys())
        for i, label in enumerate(labels, 1):
            info = self.periodic_tasks[label]
            print(f"  {i}. {label}  data=[{info['data'].hex(' ')}]")

        print(f"\n  (s)top one / (a)ll stop / (m)odify data / Enter to go back")
        choice = input("  Action: ").strip().lower()

        if choice == "a":
            self._stop_all_periodic()
            print("  All periodic sends stopped.")

        elif choice == "s":
            sel = input("  Stop which #: ").strip()
            try:
                idx = int(sel) - 1
                if 0 <= idx < len(labels):
                    label = labels[idx]
                    stop_periodic(self.periodic_tasks[label]["task"])
                    del self.periodic_tasks[label]
                    print(f"  Stopped: {label}")
                else:
                    print("  Invalid selection.")
            except ValueError:
                print("  Invalid input.")

        elif choice == "m":
            sel = input("  Modify which #: ").strip()
            try:
                idx = int(sel) - 1
                if 0 <= idx < len(labels):
                    label = labels[idx]
                    self._modify_periodic_data(label)
                else:
                    print("  Invalid selection.")
            except ValueError:
                print("  Invalid input.")

    def _modify_periodic_data(self, label):
        info = self.periodic_tasks[label]
        msg_name = info["msg_name"]

        if self.db is None:
            print("  No DBC loaded, enter raw hex data.")
            hex_str = input(f"  New data (hex) [{info['data'].hex(' ')}]: ").strip()
            if not hex_str:
                return
            try:
                new_data = bytes.fromhex(hex_str.replace(" ", ""))
            except ValueError:
                print("  Invalid hex data.")
                return
        else:
            details = get_message_details(self.db, msg_name)
            signal_values = {}
            print(f"\n  Enter new signal values for '{msg_name}':")
            for s in details["signals"]:
                default = 0
                prompt = f"    {s['name']} [{s['minimum']}..{s['maximum']}] [{default}]: "
                val_str = input(prompt).strip()
                if val_str == "":
                    signal_values[s["name"]] = default
                else:
                    try:
                        val = float(val_str)
                        signal_values[s["name"]] = int(val) if val == int(val) else val
                    except ValueError:
                        signal_values[s["name"]] = default
            try:
                new_data = encode_message(self.db, msg_name, signal_values)
            except Exception as e:
                print(f"  Encoding error: {e}")
                return

        try:
            modify_periodic(info["task"], info["arb_id"], new_data,
                            is_fd=self.fd, is_extended=info["is_extended"])
            info["data"] = new_data
            print(f"  Updated data: [{new_data.hex(' ')}]")
        except Exception as e:
            print(f"  Modify failed: {e}")

    def _stop_all_periodic(self):
        for label, info in self.periodic_tasks.items():
            try:
                stop_periodic(info["task"])
            except Exception:
                pass
        self.periodic_tasks.clear()

    # ── Send Raw Message ─────────────────────────────────────────────

    def menu_send_raw(self):
        if not self._ensure_bus():
            return

        id_str = input("\n  CAN ID (hex, e.g. 1A3): ").strip()
        if not id_str:
            return
        try:
            arb_id = int(id_str, 16)
        except ValueError:
            print("  Invalid hex ID.")
            return

        data_str = input("  Data bytes (hex, e.g. 01 FF A3 00): ").strip()
        if not data_str:
            data = b""
        else:
            try:
                data = bytes.fromhex(data_str.replace(" ", ""))
            except ValueError:
                print("  Invalid hex data.")
                return

        ext = input("  Extended ID? (y/n) [n]: ").strip().lower() == "y"

        mode = input("  Send mode — (s)ingle / (p)eriodic [s]: ").strip().lower()

        if mode == "p":
            period_str = input("  Period in ms [100]: ").strip()
            try:
                period_ms = int(period_str) if period_str else 100
            except ValueError:
                period_ms = 100
            try:
                task = send_periodic(self.bus, arb_id, data,
                                     period_ms / 1000.0, is_fd=self.fd,
                                     is_extended=ext)
                label = f"RAW 0x{arb_id:03X} @ {period_ms}ms"
                self.periodic_tasks[label] = {
                    "task": task,
                    "arb_id": arb_id,
                    "data": data,
                    "period": period_ms / 1000.0,
                    "msg_name": f"RAW_0x{arb_id:03X}",
                    "is_extended": ext,
                }
                print(f"  Periodic send started: {label}")
            except can.CanError as e:
                print(f"  Periodic send failed: {e}")
        else:
            try:
                send_message(self.bus, arb_id, data, is_fd=self.fd, is_extended=ext)
                print(f"  Sent 0x{arb_id:03X} [{data.hex(' ')}]")
            except can.CanError as e:
                print(f"  Send failed: {e}")

    # ── Main Loop ────────────────────────────────────────────────────

    def run(self):
        print("=" * 50)
        print("  NavQ Plus CAN Sender")
        print("=" * 50)

        dbc_status = "none"
        bus_status = "not connected"

        while True:
            dbc_status = os.path.basename(self.dbc_path) if self.dbc_path else "none"
            bus_status = (f"{self.channel} (FD: {'on' if self.fd else 'off'})"
                          if self.bus else "not connected")
            periodic_count = len(self.periodic_tasks)

            print(f"\n  DBC: {dbc_status}  |  Bus: {bus_status}  |  "
                  f"Periodic: {periodic_count} active")
            print()
            print("  1. Load DBC file")
            print("  2. Select CAN interface")
            print("  3. Browse messages")
            print("  4. Send message (from DBC)")
            print("  5. Manage periodic sends")
            print("  6. Send raw message (no DBC)")
            print("  7. Quit")

            choice = input("\n  > ").strip()

            if choice == "1":
                self.menu_load_dbc()
            elif choice == "2":
                self.menu_select_interface()
            elif choice == "3":
                self.menu_browse_messages()
            elif choice == "4":
                self.menu_send_message()
            elif choice == "5":
                self.menu_manage_periodic()
            elif choice == "6":
                self.menu_send_raw()
            elif choice == "7":
                self._shutdown()
                break
            else:
                print("  Invalid choice.")

    def _shutdown(self):
        self._stop_all_periodic()
        if self.bus:
            self.bus.shutdown()
        print("\n  Goodbye.")


if __name__ == "__main__":
    app = CANSenderApp()
    try:
        app.run()
    except KeyboardInterrupt:
        print()
        app._shutdown()
        sys.exit(0)
