#!/usr/bin/env python3
"""
AR488 Utility for macOS
Cross-platform serial utility for AR488/Arduino GPIB adapters.

Run:
    python3 -m pip install pyserial
    python3 ar488_utility.py
"""
from __future__ import annotations

import csv
import queue
import sys
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

try:
    import serial
    from serial.tools import list_ports
except ImportError:  # handled in main UI
    serial = None
    list_ports = None


@dataclass
class LogRow:
    timestamp: str
    direction: str
    message: str
    status: str


class SerialWorker:
    def __init__(self, incoming: "queue.Queue[LogRow]") -> None:
        self.incoming = incoming
        self.ser = None
        self._reader: threading.Thread | None = None
        self._stop = threading.Event()

    @property
    def connected(self) -> bool:
        return self.ser is not None and self.ser.is_open

    def connect(
        self,
        port: str,
        baudrate: int,
        read_timeout_ms: int,
        write_timeout_ms: int,
        rts_enable: bool,
        handshake: str,
    ) -> None:
        if serial is None:
            raise RuntimeError("pyserial がインストールされていません。")

        self.disconnect()
        xonxoff = handshake == "XON/XOFF"
        rtscts = handshake == "RTS/CTS"
        dsrdtr = handshake == "DSR/DTR"

        self.ser = serial.Serial(
            port=port,
            baudrate=baudrate,
            timeout=max(read_timeout_ms, 1) / 1000,
            write_timeout=max(write_timeout_ms, 1) / 1000,
            xonxoff=xonxoff,
            rtscts=rtscts,
            dsrdtr=dsrdtr,
        )
        self.ser.rts = bool(rts_enable)
        self._stop.clear()
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()

    def disconnect(self) -> None:
        self._stop.set()
        if self.ser is not None:
            try:
                if self.ser.is_open:
                    self.ser.close()
            finally:
                self.ser = None

    def write_line(self, text: str) -> None:
        if not self.connected:
            raise RuntimeError("シリアルポートに接続されていません。")
        payload = (text.rstrip("\r\n") + "\n").encode("utf-8", errors="replace")
        self.ser.write(payload)
        self.ser.flush()

    def _read_loop(self) -> None:
        while not self._stop.is_set() and self.connected:
            try:
                raw = self.ser.readline()
                if raw:
                    msg = raw.decode("utf-8", errors="replace").rstrip("\r\n")
                    self.incoming.put(LogRow(now(), "RX", msg, "OK"))
                else:
                    time.sleep(0.02)
            except Exception as exc:
                self.incoming.put(LogRow(now(), "RX", str(exc), "ERROR"))
                break


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class AR488Utility(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("AR488 Utility for macOS")
        self.geometry("980x640")
        self.minsize(860, 540)

        self.incoming: "queue.Queue[LogRow]" = queue.Queue()
        self.worker = SerialWorker(self.incoming)
        self.rows: list[LogRow] = []

        self.port_var = tk.StringVar()
        self.baud_var = tk.StringVar(value="115200")
        self.read_timeout_var = tk.StringVar(value="1000")
        self.write_timeout_var = tk.StringVar(value="1000")
        self.rts_var = tk.BooleanVar(value=False)
        self.handshake_var = tk.StringVar(value="None")
        self.command_var = tk.StringVar(value="++ver")
        self.status_var = tk.StringVar(value="Disconnected")

        self._build_ui()
        self.refresh_ports()
        self.after(80, self._drain_incoming)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        outer = ttk.Frame(self, padding=10)
        outer.pack(fill=tk.BOTH, expand=True)

        conn = ttk.LabelFrame(outer, text="Serial connection", padding=10)
        conn.pack(fill=tk.X)

        ttk.Label(conn, text="Port").grid(row=0, column=0, sticky=tk.W)
        self.port_combo = ttk.Combobox(conn, textvariable=self.port_var, width=30, state="readonly")
        self.port_combo.grid(row=0, column=1, padx=6, sticky=tk.W)
        ttk.Button(conn, text="Refresh", command=self.refresh_ports).grid(row=0, column=2, padx=3)

        ttk.Label(conn, text="Baud").grid(row=0, column=3, padx=(16, 0), sticky=tk.W)
        ttk.Combobox(
            conn,
            textvariable=self.baud_var,
            width=10,
            values=("9600", "19200", "38400", "57600", "115200", "230400"),
        ).grid(row=0, column=4, padx=6)

        ttk.Label(conn, text="Handshake").grid(row=0, column=5, padx=(16, 0), sticky=tk.W)
        ttk.Combobox(
            conn,
            textvariable=self.handshake_var,
            width=10,
            state="readonly",
            values=("None", "RTS/CTS", "DSR/DTR", "XON/XOFF"),
        ).grid(row=0, column=6, padx=6)

        ttk.Button(conn, text="Connect", command=self.connect).grid(row=0, column=7, padx=(16, 3))
        ttk.Button(conn, text="Disconnect", command=self.disconnect).grid(row=0, column=8, padx=3)

        ttk.Label(conn, text="Read timeout ms").grid(row=1, column=0, pady=(8, 0), sticky=tk.W)
        ttk.Entry(conn, textvariable=self.read_timeout_var, width=10).grid(row=1, column=1, pady=(8, 0), sticky=tk.W, padx=6)
        ttk.Label(conn, text="Write timeout ms").grid(row=1, column=3, pady=(8, 0), sticky=tk.W)
        ttk.Entry(conn, textvariable=self.write_timeout_var, width=10).grid(row=1, column=4, pady=(8, 0), sticky=tk.W, padx=6)
        ttk.Checkbutton(conn, text="RTS enable", variable=self.rts_var).grid(row=1, column=5, columnspan=2, pady=(8, 0), sticky=tk.W)

        cmd = ttk.LabelFrame(outer, text="AR488 command", padding=10)
        cmd.pack(fill=tk.X, pady=(10, 0))

        entry = ttk.Entry(cmd, textvariable=self.command_var)
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        entry.bind("<Return>", lambda _e: self.send_command())
        ttk.Button(cmd, text="Send", command=self.send_command).pack(side=tk.LEFT, padx=6)
        ttk.Button(cmd, text="++ver", command=lambda: self.quick("++ver")).pack(side=tk.LEFT, padx=3)
        ttk.Button(cmd, text="++addr", command=lambda: self.quick("++addr")).pack(side=tk.LEFT, padx=3)
        ttk.Button(cmd, text="++read", command=lambda: self.quick("++read")).pack(side=tk.LEFT, padx=3)

        table_frame = ttk.Frame(outer)
        table_frame.pack(fill=tk.BOTH, expand=True, pady=(10, 0))

        columns = ("date", "direction", "message", "status")
        self.table = ttk.Treeview(table_frame, columns=columns, show="headings")
        self.table.heading("date", text="Date")
        self.table.heading("direction", text="I/O")
        self.table.heading("message", text="Message")
        self.table.heading("status", text="Status")
        self.table.column("date", width=170, stretch=False)
        self.table.column("direction", width=70, stretch=False)
        self.table.column("message", width=600, stretch=True)
        self.table.column("status", width=100, stretch=False)
        yscroll = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.table.yview)
        self.table.configure(yscrollcommand=yscroll.set)
        self.table.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        yscroll.pack(side=tk.RIGHT, fill=tk.Y)

        bottom = ttk.Frame(outer)
        bottom.pack(fill=tk.X, pady=(10, 0))
        ttk.Label(bottom, textvariable=self.status_var).pack(side=tk.LEFT)
        ttk.Button(bottom, text="Clear", command=self.clear_log).pack(side=tk.RIGHT, padx=3)
        ttk.Button(bottom, text="Export CSV", command=self.export_csv).pack(side=tk.RIGHT, padx=3)
        ttk.Button(bottom, text="About AR488", command=self.about).pack(side=tk.RIGHT, padx=3)

    def refresh_ports(self) -> None:
        if list_ports is None:
            messagebox.showerror("Missing dependency", "pyserial をインストールしてください:\npython3 -m pip install pyserial")
            return

        ports = []
        for port in list_ports.comports():
            label = port.device
            if port.description and port.description != "n/a":
                label = f"{port.device} — {port.description}"
            ports.append(label)

        self.port_combo["values"] = ports
        if ports and not self.port_var.get():
            self.port_var.set(ports[0])
        self._log("SYS", f"{len(ports)} port(s) found", "OK")

    def _selected_device(self) -> str:
        value = self.port_var.get().strip()
        return value.split(" — ", 1)[0]

    def _int_setting(self, var: tk.StringVar, name: str) -> int:
        try:
            value = int(var.get())
            if value < 0:
                raise ValueError
            return value
        except ValueError as exc:
            raise ValueError(f"{name} は 0 以上の整数で指定してください。") from exc

    def connect(self) -> None:
        try:
            port = self._selected_device()
            if not port:
                raise ValueError("ポートを選択してください。")
            baud = self._int_setting(self.baud_var, "Baud")
            read_timeout = self._int_setting(self.read_timeout_var, "Read timeout")
            write_timeout = self._int_setting(self.write_timeout_var, "Write timeout")
            self.worker.connect(
                port=port,
                baudrate=baud,
                read_timeout_ms=read_timeout,
                write_timeout_ms=write_timeout,
                rts_enable=self.rts_var.get(),
                handshake=self.handshake_var.get(),
            )
            self.status_var.set(f"Connected: {port} @ {baud}")
            self._log("SYS", f"Connected to {port} @ {baud}", "OK")
        except Exception as exc:
            self._log("SYS", str(exc), "ERROR")
            messagebox.showerror("Connection error", str(exc))

    def disconnect(self) -> None:
        self.worker.disconnect()
        self.status_var.set("Disconnected")
        self._log("SYS", "Disconnected", "OK")

    def send_command(self) -> None:
        text = self.command_var.get().strip()
        if not text:
            return
        try:
            self.worker.write_line(text)
            self._log("TX", text, "OK")
        except Exception as exc:
            self._log("TX", f"{text} / {exc}", "ERROR")
            messagebox.showerror("Send error", str(exc))

    def quick(self, command: str) -> None:
        self.command_var.set(command)
        self.send_command()

    def clear_log(self) -> None:
        self.rows.clear()
        for item in self.table.get_children():
            self.table.delete(item)

    def export_csv(self) -> None:
        if not self.rows:
            messagebox.showinfo("Export CSV", "ログがありません。")
            return
        path = filedialog.asksaveasfilename(
            title="Export CSV",
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv"), ("All files", "*.*")],
            initialfile=f"ar488-log-{datetime.now().strftime('%Y%m%d-%H%M%S')}.csv",
        )
        if not path:
            return
        with Path(path).open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Date", "I/O", "Message", "Status"])
            for row in self.rows:
                writer.writerow([row.timestamp, row.direction, row.message, row.status])
        self._log("SYS", f"Exported CSV: {path}", "OK")

    def about(self) -> None:
        messagebox.showinfo(
            "About AR488 Utility",
            "AR488 Utility for macOS\n\n"
            "Serial helper for AR488/Arduino GPIB adapters.\n"
            "Common commands: ++ver, ++addr, ++read.\n\n"
            "macOS ports usually look like /dev/cu.usbserial-* or /dev/cu.usbmodem*.",
        )

    def _log(self, direction: str, message: str, status: str) -> None:
        row = LogRow(now(), direction, message, status)
        self.rows.append(row)
        self.table.insert("", tk.END, values=(row.timestamp, row.direction, row.message, row.status))
        self.table.yview_moveto(1.0)

    def _drain_incoming(self) -> None:
        while True:
            try:
                row = self.incoming.get_nowait()
            except queue.Empty:
                break
            self.rows.append(row)
            self.table.insert("", tk.END, values=(row.timestamp, row.direction, row.message, row.status))
            self.table.yview_moveto(1.0)
        self.after(80, self._drain_incoming)

    def _on_close(self) -> None:
        self.worker.disconnect()
        self.destroy()


def main() -> int:
    app = AR488Utility()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
