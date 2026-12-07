import json
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk
from typing import Any, Dict

from src.controller import TelemetryController


class TelemetryAppGUI:
    def __init__(self, root: tk.Tk, controller: TelemetryController) -> None:
        self.root = root
        self.controller = controller
        self.current_record: Dict[str, Any] | None = None

        self.root.title("PCLP — Grammar-Constrained SLM Network Telemetry Parser")
        self.root.geometry("1080x640")
        self.root.minsize(900, 540)

        self._build_layout()
        self._refresh_history_table()

    def _build_layout(self) -> None:
        toolbar = ttk.Frame(self.root, padding=(10, 8))
        toolbar.pack(fill=tk.X)

        ttk.Button(toolbar, text="Load Dump (.txt/.log)", command=self._on_load_file).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(toolbar, text="Insert Sample", command=self._on_insert_sample).pack(side=tk.LEFT, padx=(0, 12))

        ttk.Label(toolbar, text="Command Type:").pack(side=tk.LEFT, padx=(0, 4))
        self.cmd_var = tk.StringVar(value="auto")
        cmd_combo = ttk.Combobox(
            toolbar,
            textvariable=self.cmd_var,
            values=["auto", "traceroute", "ping", "ifconfig", "ss"],
            state="readonly",
            width=12,
        )
        cmd_combo.pack(side=tk.LEFT, padx=(0, 12))

        ttk.Button(toolbar, text="Parse & Save", command=self._on_parse).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(toolbar, text="Export JSON", command=self._on_export_json).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(toolbar, text="Clear", command=self._on_clear).pack(side=tk.LEFT)

        paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=4)

        left_frame = ttk.Labelframe(paned, text="Raw Terminal Telemetry Input", padding=8)
        paned.add(left_frame, weight=1)

        self.input_text = scrolledtext.ScrolledText(left_frame, wrap=tk.NONE, font=("Consolas", 10))
        self.input_text.pack(fill=tk.BOTH, expand=True)

        right_frame = ttk.Frame(paned)
        paned.add(right_frame, weight=1)

        self.notebook = ttk.Notebook(right_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        table_tab = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(table_tab, text="Structured Entries")

        cols = ("index", "host", "ip", "metric")
        self.entries_tree = ttk.Treeview(table_tab, columns=cols, show="headings", height=12)
        for col, title, width in [
            ("index", "#", 50),
            ("host", "Host / Interface", 180),
            ("ip", "IP Address", 140),
            ("metric", "Latency / State", 120),
        ]:
            self.entries_tree.heading(col, text=title)
            self.entries_tree.column(col, width=width, anchor=tk.W)
        self.entries_tree.pack(fill=tk.BOTH, expand=True)

        json_tab = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(json_tab, text="Validated JSON")

        self.json_output = scrolledtext.ScrolledText(json_tab, wrap=tk.NONE, font=("Consolas", 10), state=tk.DISABLED)
        self.json_output.pack(fill=tk.BOTH, expand=True)

        history_tab = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(history_tab, text="Saved History")

        filter_bar = ttk.Frame(history_tab)
        filter_bar.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(filter_bar, text="Filter:").pack(side=tk.LEFT, padx=(0, 6))
        self.filter_var = tk.StringVar()
        self.filter_var.trace_add("write", lambda *_: self._refresh_history_table())
        ttk.Entry(filter_bar, textvariable=self.filter_var).pack(side=tk.LEFT, fill=tk.X, expand=True)

        h_cols = ("id", "timestamp", "command", "latency")
        self.history_tree = ttk.Treeview(history_tab, columns=h_cols, show="headings", height=10)
        for col, title, width in [
            ("id", "ID", 45),
            ("timestamp", "Timestamp", 150),
            ("command", "Command", 100),
            ("latency", "Latency (ms)", 100),
        ]:
            self.history_tree.heading(col, text=title)
            self.history_tree.column(col, width=width, anchor=tk.W)
        self.history_tree.pack(fill=tk.BOTH, expand=True)
        self.history_tree.bind("<<TreeviewSelect>>", self._on_select_history)

        self.status_var = tk.StringVar(value="Ready | Model: SmolLM-135M-Instruct (llama-server @ 127.0.0.1:9931)")
        status_bar = ttk.Label(self.root, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W, padding=(8, 4))
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)

    def _on_load_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Select Terminal Dump File",
            filetypes=[("Log & Text Files", "*.log *.txt"), ("All Files", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
            self.input_text.delete("1.0", tk.END)
            self.input_text.insert("1.0", content)
            self.status_var.set(f"Loaded file: {path}")
        except OSError as exc:
            messagebox.showerror("File Error", f"Failed to read file:\n{exc}")

    def _on_insert_sample(self) -> None:
        sample = (
            "traceroute to google.com (142.250.180.206), 30 hops max, 60 byte packets\n"
            " 1  gateway (192.168.1.1)  1.124 ms\n"
            " 2  10.0.0.1 (10.0.0.1)  4.312 ms\n"
            " 3  142.250.180.206 (142.250.180.206)  12.451 ms\n"
        )
        self.input_text.delete("1.0", tk.END)
        self.input_text.insert("1.0", sample)
        self.status_var.set("Inserted sample traceroute output.")

    def _on_parse(self) -> None:
        raw_dump = self.input_text.get("1.0", tk.END)
        try:
            record = self.controller.parse_and_save(raw_dump, self.cmd_var.get())
            self._render_record(record)
            self._refresh_history_table()
            self.status_var.set(
                f"Parsed [{record['command']}] in {record['latency_ms']} ms | Record #{record['id']} saved."
            )
        except ValueError as exc:
            messagebox.showwarning("Invalid Input", str(exc))
            self.status_var.set(f"Validation error: {exc}")
        except Exception as exc:
            messagebox.showerror("Inference Error", f"Failed to parse dump:\n{exc}")
            self.status_var.set("Error during parsing.")

    def _render_record(self, record: Dict[str, Any]) -> None:
        self.current_record = record
        payload = record["payload"]

        for item in self.entries_tree.get_children():
            self.entries_tree.delete(item)
        for entry in payload.get("entries", []):
            self.entries_tree.insert(
                "",
                tk.END,
                values=(
                    entry.get("index", ""),
                    entry.get("host", ""),
                    entry.get("ip", ""),
                    entry.get("metric", ""),
                ),
            )

        formatted_json = json.dumps(payload, indent=2)
        self.json_output.config(state=tk.NORMAL)
        self.json_output.delete("1.0", tk.END)
        self.json_output.insert("1.0", formatted_json)
        self.json_output.config(state=tk.DISABLED)

    def _refresh_history_table(self) -> None:
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)
        for rec in self.controller.get_history(self.filter_var.get()):
            self.history_tree.insert(
                "",
                tk.END,
                iid=str(rec["id"]),
                values=(rec["id"], rec["timestamp"], rec["command"], rec["latency_ms"]),
            )

    def _on_select_history(self, _event: tk.Event) -> None:
        selected = self.history_tree.selection()
        if not selected:
            return
        rec_id = int(selected[0])
        for rec in self.controller.get_history():
            if rec["id"] == rec_id:
                self._render_record(rec)
                self.status_var.set(f"Loaded historical record #{rec_id}")
                break

    def _on_export_json(self) -> None:
        if not self.current_record:
            messagebox.showinfo("Nothing to Export", "Parse or select a record before exporting.")
            return
        path = filedialog.asksaveasfilename(
            title="Export Parsed JSON",
            defaultextension=".json",
            filetypes=[("JSON Files", "*.json")],
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.current_record, f, indent=2)
            self.status_var.set(f"Exported JSON to {path}")
        except OSError as exc:
            messagebox.showerror("Export Error", f"Failed to write JSON:\n{exc}")

    def _on_clear(self) -> None:
        self.input_text.delete("1.0", tk.END)
        for item in self.entries_tree.get_children():
            self.entries_tree.delete(item)
        self.json_output.config(state=tk.NORMAL)
        self.json_output.delete("1.0", tk.END)
        self.json_output.config(state=tk.DISABLED)
        self.current_record = None
        self.status_var.set("Cleared workspace.")
