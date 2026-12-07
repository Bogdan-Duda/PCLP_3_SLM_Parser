import csv
import json
import threading
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, scrolledtext, ttk
from typing import Any, Dict

from src.controller import TelemetryController

# Dark Terminal Color Palette (GitHub Dark / Phosphor Console)
BG_ROOT = "#0d1117"
BG_PANEL = "#161b22"
BG_TERM = "#090c10"
BORDER_COLOR = "#30363d"
FG_TEXT = "#e6edf3"
FG_MUTED = "#8b949e"
FG_GREEN = "#3fb950"
FG_CYAN = "#58a6ff"
FG_AMBER = "#d29922"
FG_RED = "#f85149"

SPINNER_FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]


class TelemetryAppGUI:
    def __init__(self, root: tk.Tk, controller: TelemetryController) -> None:
        self.root = root
        self.controller = controller
        self.current_record: Dict[str, Any] | None = None
        self._busy = False
        self._anim_running = False
        self._anim_idx = 0
        self._anim_label_text = ""

        self.root.title("PCLP_3_SLM_Parser // Local Grammar-Constrained Telemetry Console")
        self.root.geometry("1260x780")
        self.root.minsize(1040, 660)
        self.root.configure(bg=BG_ROOT)

        self._configure_styles()
        self._build_layout()
        self._refresh_history_table()
        self._append_llm_console(
            "[BOOT] llama-server daemon connected at http://127.0.0.1:9931\n"
            "[MODEL] SmolLM-135M-Instruct (Q8_0 GGUF) | Context: 4096 | JSON-Schema Mask: ARMED\n"
            "[READY] Click any preset button above to run the 4-stage pipeline.\n",
            FG_GREEN,
        )

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")

        style.configure("TFrame", background=BG_ROOT)
        style.configure("Panel.TFrame", background=BG_PANEL)
        style.configure("TLabel", background=BG_ROOT, foreground=FG_TEXT, font=("Consolas", 10))
        style.configure("Panel.TLabel", background=BG_PANEL, foreground=FG_TEXT, font=("Consolas", 10))
        style.configure("Header.TLabel", background=BG_PANEL, foreground=FG_CYAN, font=("Consolas", 10, "bold"))

        style.configure(
            "Preset.TButton",
            background="#21262d",
            foreground=FG_GREEN,
            bordercolor=BORDER_COLOR,
            font=("Consolas", 10, "bold"),
            padding=(10, 6),
        )
        style.map(
            "Preset.TButton",
            background=[("active", "#2ea043"), ("disabled", "#161b22")],
            foreground=[("active", "#ffffff"), ("disabled", FG_MUTED)],
        )

        style.configure(
            "Action.TButton",
            background="#21262d",
            foreground=FG_CYAN,
            bordercolor=BORDER_COLOR,
            font=("Consolas", 9, "bold"),
            padding=(8, 5),
        )
        style.map(
            "Action.TButton",
            background=[("active", "#1f6feb"), ("disabled", "#161b22")],
            foreground=[("active", "#ffffff"), ("disabled", FG_MUTED)],
        )

        style.configure("TNotebook", background=BG_ROOT, borderwidth=0)
        style.configure(
            "TNotebook.Tab",
            background="#21262d",
            foreground=FG_MUTED,
            font=("Consolas", 9, "bold"),
            padding=(12, 5),
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", BG_PANEL)],
            foreground=[("selected", FG_GREEN)],
        )

        style.configure(
            "Dark.Treeview",
            background=BG_TERM,
            foreground=FG_TEXT,
            fieldbackground=BG_TERM,
            bordercolor=BORDER_COLOR,
            font=("Consolas", 10),
            rowheight=26,
        )
        style.configure(
            "Dark.Treeview.Heading",
            background="#21262d",
            foreground=FG_CYAN,
            font=("Consolas", 9, "bold"),
            relief="flat",
        )
        style.map("Dark.Treeview", background=[("selected", "#1f6feb")], foreground=[("selected", "#ffffff")])

    def _build_layout(self) -> None:
        # === TOP CONTROL DECK (Dumb-Proof One-Click Presets) ===
        top_deck = tk.Frame(self.root, bg=BG_PANEL, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=12, pady=10)
        top_deck.pack(fill=tk.X, padx=10, pady=(10, 6))

        tk.Label(
            top_deck,
            text="ONE-CLICK PIPELINE RUNNERS:",
            bg=BG_PANEL,
            fg=FG_AMBER,
            font=("Consolas", 10, "bold"),
        ).pack(side=tk.LEFT, padx=(0, 10))

        self.preset_buttons: list[ttk.Button] = []
        presets = [
            ("▶ PING HOST", "ping"),
            ("▶ TRACEROUTE", "traceroute"),
            ("▶ INTERFACES", "ifconfig"),
            ("▶ OPEN SOCKETS", "ss"),
        ]
        for label, cmd in presets:
            btn = ttk.Button(
                top_deck,
                text=label,
                style="Preset.TButton",
                command=lambda c=cmd: self._run_full_pipeline(c),
            )
            btn.pack(side=tk.LEFT, padx=(0, 6))
            self.preset_buttons.append(btn)

        tk.Label(top_deck, text="TARGET:", bg=BG_PANEL, fg=FG_MUTED, font=("Consolas", 9, "bold")).pack(side=tk.LEFT, padx=(10, 4))
        self.target_var = tk.StringVar(value="1.1.1.1")
        target_entry = tk.Entry(
            top_deck,
            textvariable=self.target_var,
            bg=BG_TERM,
            fg=FG_GREEN,
            insertbackground=FG_GREEN,
            relief=tk.FLAT,
            highlightbackground=BORDER_COLOR,
            highlightthickness=1,
            font=("Consolas", 10, "bold"),
            width=15,
        )
        target_entry.pack(side=tk.LEFT, padx=(0, 10), ipady=4)

        btn_file = ttk.Button(top_deck, text="📂 LOAD FILE & PARSE", style="Action.TButton", command=self._on_load_file_and_parse)
        btn_file.pack(side=tk.LEFT, padx=(0, 6))
        self.preset_buttons.append(btn_file)

        btn_clear = ttk.Button(top_deck, text="⌫ CLEAR", style="Action.TButton", command=self._on_clear)
        btn_clear.pack(side=tk.RIGHT)

        # === MAIN 2-COLUMN WORKSPACE ===
        workspace = tk.PanedWindow(self.root, orient=tk.HORIZONTAL, bg=BG_ROOT, sashwidth=6, sashrelief=tk.FLAT)
        workspace.pack(fill=tk.BOTH, expand=True, padx=10, pady=4)

        # LEFT COLUMN: STEPS 1, 2, 3 (Command -> Terminal Output -> LLM Processing)
        left_col = tk.Frame(workspace, bg=BG_ROOT)
        workspace.add(left_col, width=620)

        # --- STEP 1: TERMINAL COMMAND VIEW ---
        step1_box = tk.Frame(left_col, bg=BG_PANEL, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=8, pady=6)
        step1_box.pack(fill=tk.X, pady=(0, 6))

        tk.Label(
            step1_box,
            text="STEP 1 // OS TERMINAL COMMAND",
            bg=BG_PANEL,
            fg=FG_CYAN,
            font=("Consolas", 9, "bold"),
        ).pack(anchor=tk.W)

        self.cmd_prompt_var = tk.StringVar(value="student@pclp-host:~$ [waiting for command selection...]")
        tk.Label(
            step1_box,
            textvariable=self.cmd_prompt_var,
            bg=BG_TERM,
            fg=FG_GREEN,
            font=("Consolas", 11, "bold"),
            anchor=tk.W,
            padx=8,
            pady=6,
        ).pack(fill=tk.X, pady=(4, 0))

        # --- STEP 2: RAW TERMINAL OUTPUT ---
        step2_box = tk.Frame(left_col, bg=BG_PANEL, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=8, pady=6)
        step2_box.pack(fill=tk.BOTH, expand=True, pady=(0, 6))

        step2_hdr = tk.Frame(step2_box, bg=BG_PANEL)
        step2_hdr.pack(fill=tk.X)
        tk.Label(
            step2_hdr,
            text="STEP 2 // RAW TERMINAL OUTPUT (UNFORMATTED STDOUT)",
            bg=BG_PANEL,
            fg=FG_CYAN,
            font=("Consolas", 9, "bold"),
        ).pack(side=tk.LEFT)

        self.reparse_btn = ttk.Button(step2_hdr, text="↻ Re-Parse Edited Text", style="Action.TButton", command=self._on_reparse_edited)
        self.reparse_btn.pack(side=tk.RIGHT)
        self.preset_buttons.append(self.reparse_btn)

        self.raw_output_box = scrolledtext.ScrolledText(
            step2_box,
            bg=BG_TERM,
            fg=FG_TEXT,
            insertbackground=FG_GREEN,
            relief=tk.FLAT,
            font=("Consolas", 10),
            height=11,
            wrap=tk.NONE,
        )
        self.raw_output_box.pack(fill=tk.BOTH, expand=True, pady=(4, 0))

        # --- STEP 3: LLAMA-SERVER & SLM PROCESSING CONSOLE ---
        step3_box = tk.Frame(left_col, bg=BG_PANEL, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=8, pady=6)
        step3_box.pack(fill=tk.BOTH, expand=True)

        step3_hdr = tk.Frame(step3_box, bg=BG_PANEL)
        step3_hdr.pack(fill=tk.X)
        tk.Label(
            step3_hdr,
            text="STEP 3 // llama-server & SmolLM-135M GRAMMAR ENGINE",
            bg=BG_PANEL,
            fg=FG_AMBER,
            font=("Consolas", 9, "bold"),
        ).pack(side=tk.LEFT)

        self.anim_status_var = tk.StringVar(value="● IDLE")
        self.anim_label = tk.Label(
            step3_hdr,
            textvariable=self.anim_status_var,
            bg=BG_PANEL,
            fg=FG_GREEN,
            font=("Consolas", 9, "bold"),
        )
        self.anim_label.pack(side=tk.RIGHT)

        self.llm_console = scrolledtext.ScrolledText(
            step3_box,
            bg=BG_TERM,
            fg=FG_GREEN,
            relief=tk.FLAT,
            font=("Consolas", 9),
            height=9,
            wrap=tk.WORD,
            state=tk.DISABLED,
        )
        self.llm_console.pack(fill=tk.BOTH, expand=True, pady=(4, 0))

        # RIGHT COLUMN: STEP 4 (Plain-English Interpretation, Table, JSON, History & Export)
        right_col = tk.Frame(workspace, bg=BG_PANEL, highlightbackground=BORDER_COLOR, highlightthickness=1, padx=8, pady=6)
        workspace.add(right_col, width=600)

        step4_hdr = tk.Frame(right_col, bg=BG_PANEL)
        step4_hdr.pack(fill=tk.X, pady=(0, 6))
        tk.Label(
            step4_hdr,
            text="STEP 4 // DIAGNOSTIC INTERPRETATION, TABLE & EXPORT",
            bg=BG_PANEL,
            fg=FG_GREEN,
            font=("Consolas", 9, "bold"),
        ).pack(side=tk.LEFT)

        ttk.Button(step4_hdr, text="📋 EXPORT CSV", style="Action.TButton", command=self._on_export_csv).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(step4_hdr, text="💾 EXPORT JSON", style="Action.TButton", command=self._on_export_json).pack(side=tk.RIGHT)

        # Plain-English Diagnostic Interpretation Card
        interp_box = tk.Frame(right_col, bg="#131d2e", highlightbackground=FG_CYAN, highlightthickness=2, padx=12, pady=10)
        interp_box.pack(fill=tk.X, pady=(0, 10))

        tk.Label(
            interp_box,
            text="✦ PLAIN-ENGLISH DIAGNOSTIC INTERPRETATION",
            bg="#131d2e",
            fg=FG_AMBER,
            font=("Consolas", 10, "bold"),
        ).pack(anchor=tk.W)

        self.summary_var = tk.StringVar(value="Run any command above to generate a plain-English network summary.")
        self.summary_label = tk.Label(
            interp_box,
            textvariable=self.summary_var,
            bg="#131d2e",
            fg="#ffffff",
            font=("Consolas", 10, "bold"),
            justify=tk.LEFT,
            wraplength=520,
            anchor=tk.W,
        )
        self.summary_label.pack(fill=tk.X, pady=(6, 2))
        interp_box.bind(
            "<Configure>",
            lambda e: self.summary_label.config(wraplength=max(260, e.width - 28)),
        )

        self.notebook = ttk.Notebook(right_col)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        # Tab 1: Structured Table
        tab_table = ttk.Frame(self.notebook, style="Panel.TFrame", padding=6)
        self.notebook.add(tab_table, text="PARSED TABLE")

        cols = ("index", "host", "ip", "metric")
        self.entries_tree = ttk.Treeview(tab_table, columns=cols, show="headings", style="Dark.Treeview")
        for col, title, width in [
            ("index", "#", 45),
            ("host", "HOST / INTERFACE", 180),
            ("ip", "IP ADDRESS", 145),
            ("metric", "LATENCY / STATE", 140),
        ]:
            self.entries_tree.heading(col, text=title)
            self.entries_tree.column(col, width=width, anchor=tk.W)
        self.entries_tree.pack(fill=tk.BOTH, expand=True)

        # Tab 2: Validated JSON
        tab_json = ttk.Frame(self.notebook, style="Panel.TFrame", padding=6)
        self.notebook.add(tab_json, text="SCHEMA JSON")

        self.json_output = scrolledtext.ScrolledText(
            tab_json,
            bg=BG_TERM,
            fg=FG_CYAN,
            relief=tk.FLAT,
            font=("Consolas", 10),
            state=tk.DISABLED,
        )
        self.json_output.pack(fill=tk.BOTH, expand=True)

        # Tab 3: SQLite History
        tab_hist = ttk.Frame(self.notebook, style="Panel.TFrame", padding=6)
        self.notebook.add(tab_hist, text="SQLITE HISTORY")

        filter_row = tk.Frame(tab_hist, bg=BG_PANEL)
        filter_row.pack(fill=tk.X, pady=(0, 6))
        tk.Label(filter_row, text="FILTER DB:", bg=BG_PANEL, fg=FG_MUTED, font=("Consolas", 9, "bold")).pack(side=tk.LEFT, padx=(0, 6))
        self.filter_var = tk.StringVar()
        self.filter_var.trace_add("write", lambda *_: self._refresh_history_table())
        tk.Entry(
            filter_row,
            textvariable=self.filter_var,
            bg=BG_TERM,
            fg=FG_TEXT,
            insertbackground=FG_GREEN,
            relief=tk.FLAT,
            highlightbackground=BORDER_COLOR,
            highlightthickness=1,
            font=("Consolas", 10),
        ).pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=3)

        h_cols = ("id", "timestamp", "command", "target", "latency")
        self.history_tree = ttk.Treeview(tab_hist, columns=h_cols, show="headings", style="Dark.Treeview")
        for col, title, width in [
            ("id", "ID", 40),
            ("timestamp", "TIMESTAMP", 145),
            ("command", "CMD", 85),
            ("target", "TARGET", 110),
            ("latency", "SLM (ms)", 80),
        ]:
            self.history_tree.heading(col, text=title)
            self.history_tree.column(col, width=width, anchor=tk.W)
        self.history_tree.pack(fill=tk.BOTH, expand=True)
        self.history_tree.bind("<<TreeviewSelect>>", self._on_select_history)

        # === BOTTOM STATUS BAR ===
        self.status_var = tk.StringVar(value="STATUS: READY | llama-server: ONLINE (127.0.0.1:9931) | DB: data/telemetry.db")
        status_bar = tk.Label(
            self.root,
            textvariable=self.status_var,
            bg="#010409",
            fg=FG_MUTED,
            font=("Consolas", 9),
            anchor=tk.W,
            padx=10,
            pady=5,
        )
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)

    # === ANIMATION & CONSOLE HELPERS ===
    def _start_animation(self, label_text: str, color: str = FG_AMBER) -> None:
        self._anim_running = True
        self._anim_label_text = label_text
        self.anim_label.config(fg=color)
        self._tick_animation()

    def _tick_animation(self) -> None:
        if not self._anim_running:
            return
        frame = SPINNER_FRAMES[self._anim_idx % len(SPINNER_FRAMES)]
        self._anim_idx += 1
        self.anim_status_var.set(f"{frame} {self._anim_label_text}")
        self.root.after(90, self._tick_animation)

    def _stop_animation(self, final_text: str = "● DONE", color: str = FG_GREEN) -> None:
        self._anim_running = False
        self.anim_label.config(fg=color)
        self.anim_status_var.set(final_text)

    def _append_llm_console(self, text: str, color: str | None = None) -> None:
        self.llm_console.config(state=tk.NORMAL)
        if color:
            tag = f"tag_{color}"
            self.llm_console.tag_config(tag, foreground=color)
            self.llm_console.insert(tk.END, text, tag)
        else:
            self.llm_console.insert(tk.END, text)
        self.llm_console.see(tk.END)
        self.llm_console.config(state=tk.DISABLED)

    def _set_controls_enabled(self, enabled: bool) -> None:
        self._busy = not enabled
        state = tk.NORMAL if enabled else tk.DISABLED
        for btn in self.preset_buttons:
            btn.config(state=state)

    # === 4-STAGE PIPELINE EXECUTION ===
    def _run_full_pipeline(self, command_name: str) -> None:
        if self._busy:
            return
        target = self.target_var.get().strip() or "1.1.1.1"
        self._set_controls_enabled(False)

        preview_cmd = f"{command_name} {target}" if command_name in ("ping", "traceroute") else command_name
        self.cmd_prompt_var.set(f"student@pclp-host:~$ {preview_cmd}   [RUNNING...]")
        self.raw_output_box.delete("1.0", tk.END)
        self.raw_output_box.insert("1.0", f"Executing `{preview_cmd}` on local OS...\n")
        self.summary_var.set("Analyzing telemetry output...")

        self._start_animation("STAGE 1/3: CAPTURING OS STDOUT...", FG_CYAN)
        self._append_llm_console(f"\n[{datetime.now().strftime('%H:%M:%S')}] >>> PIPELINE START: {preview_cmd}\n", FG_CYAN)
        self.status_var.set(f"STEP 1/3: Running `{preview_cmd}`...")

        def worker() -> None:
            try:
                raw_out, meta = self.controller.capture_live_command(command_name, target)
                self.root.after(0, lambda: self._on_stage1_complete(command_name, raw_out, meta))
            except Exception as exc:
                self.root.after(0, lambda e=exc: self._on_pipeline_error("OS Command Failed", e))

        threading.Thread(target=worker, daemon=True).start()

    def _on_stage1_complete(self, command_name: str, raw_out: str, meta: Dict[str, Any]) -> None:
        self.cmd_prompt_var.set(
            f"student@pclp-host:~$ {meta['executed_argv']}   [EXIT {meta['exit_code']} | {meta['capture_ms']} ms]"
        )
        self.raw_output_box.delete("1.0", tk.END)
        self.raw_output_box.insert("1.0", raw_out)

        self._append_llm_console(
            f"[OS STDOUT] Captured {len(raw_out)} bytes in {meta['capture_ms']} ms.\n"
            f"[SLM INFER] Sending to llama-server (:9931) with strict JSON-Schema mask...\n",
            FG_TEXT,
        )
        self._dispatch_stage2_llm(raw_out, command_name)

    def _dispatch_stage2_llm(self, raw_dump: str, command_hint: str) -> None:
        self._start_animation("STAGE 2/3: SmolLM-135M SAMPLING TOKENS...", FG_AMBER)
        self.status_var.set("STEP 2/3: SmolLM-135M extracting structured JSON via llama-server...")

        def worker() -> None:
            try:
                record = self.controller.parse_and_save(raw_dump, command_hint=command_hint)
                self.root.after(0, lambda: self._on_stage2_complete(record))
            except ValueError as exc:
                self.root.after(0, lambda e=exc: self._on_pipeline_warning("Validation Error", e))
            except Exception as exc:
                self.root.after(0, lambda e=exc: self._on_pipeline_error("SLM Inference Error", e))

        threading.Thread(target=worker, daemon=True).start()

    def _on_stage2_complete(self, record: Dict[str, Any]) -> None:
        stats = record.get("slm_stats", {})
        raw_tokens = stats.get("raw_slm_output", "")

        self._append_llm_console(
            f"[SLM TOKENS] Prompt={stats.get('prompt_tokens', 0)} tok | "
            f"Generated={stats.get('completion_tokens', 0)} tok @ {stats.get('tokens_per_sec', 0.0)} tok/s\n",
            FG_AMBER,
        )
        if raw_tokens:
            self._append_llm_console(f"[GRAMMAR OUT] {raw_tokens}\n", FG_GREEN)
        self._append_llm_console(
            f"[SQLITE DB] Saved record #{record['id']} ({len(record['payload'].get('entries', []))} rows extracted).\n",
            FG_CYAN,
        )

        self._render_record(record)
        self._refresh_history_table()
        self.notebook.select(0)

        self._stop_animation(f"● COMPLETE ({record['latency_ms']} ms)", FG_GREEN)
        self._set_controls_enabled(True)
        self.status_var.set(
            f"DONE: Parsed `{record['command']}` -> {len(record['payload'].get('entries', []))} entries | "
            f"{stats.get('tokens_per_sec', 0.0)} tok/s | Saved SQLite ID #{record['id']}"
        )

    def _on_pipeline_warning(self, title: str, exc: Exception) -> None:
        self._stop_animation("● INVALID INPUT", FG_AMBER)
        self._append_llm_console(f"[WARN] {exc}\n", FG_AMBER)
        self._set_controls_enabled(True)
        messagebox.showwarning(title, str(exc))

    def _on_pipeline_error(self, title: str, exc: Exception) -> None:
        self._stop_animation("● ERROR", FG_RED)
        self._append_llm_console(f"[ERROR] {exc}\n", FG_RED)
        self._set_controls_enabled(True)
        messagebox.showerror(title, str(exc))

    # === MANUAL FILE / EDIT / EXPORT HANDLERS ===
    def _on_load_file_and_parse(self) -> None:
        if self._busy:
            return
        path = filedialog.askopenfilename(
            title="Select Terminal Dump File",
            filetypes=[("Log & Text Files", "*.log *.txt"), ("All Files", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
        except OSError as exc:
            messagebox.showerror("File Error", f"Failed to read file:\n{exc}")
            return

        self._set_controls_enabled(False)
        self.cmd_prompt_var.set(f"student@pclp-host:~$ cat {path}")
        self.raw_output_box.delete("1.0", tk.END)
        self.raw_output_box.insert("1.0", content)
        self._append_llm_console(f"\n[FILE LOAD] Loaded {len(content)} bytes from {path}\n", FG_CYAN)
        self._dispatch_stage2_llm(content, "auto")

    def _on_reparse_edited(self) -> None:
        if self._busy:
            return
        content = self.raw_output_box.get("1.0", tk.END)
        self._set_controls_enabled(False)
        self._append_llm_console("\n[MANUAL] Re-parsing buffer text with SmolLM-135M...\n", FG_CYAN)
        self._dispatch_stage2_llm(content, "auto")

    def _render_record(self, record: Dict[str, Any]) -> None:
        self.current_record = record
        payload = record["payload"]
        self.summary_var.set(record.get("summary", "Telemetry parsed successfully."))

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
                values=(rec["id"], rec["timestamp"], rec["command"], rec.get("target", ""), rec["latency_ms"]),
            )

    def _on_select_history(self, _event: tk.Event) -> None:
        selected = self.history_tree.selection()
        if not selected:
            return
        rec_id = int(selected[0])
        for rec in self.controller.get_history():
            if rec["id"] == rec_id:
                self.cmd_prompt_var.set(f"student@pclp-host:~$ [SQLite Record #{rec_id} | {rec['command']}]")
                if rec.get("raw_input"):
                    self.raw_output_box.delete("1.0", tk.END)
                    self.raw_output_box.insert("1.0", rec["raw_input"])
                self._render_record(rec)
                self.status_var.set(f"Restored SQLite record #{rec_id} ({rec['command']} -> {rec.get('target', '')})")
                break

    def _on_export_json(self) -> None:
        if not self.current_record:
            messagebox.showinfo("Nothing to Export", "Run a command or select a history row first.")
            return
        path = filedialog.asksaveasfilename(
            title="Export Schema-Validated JSON",
            defaultextension=".json",
            filetypes=[("JSON Files", "*.json")],
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.current_record["payload"], f, indent=2)
            self._append_llm_console(f"[EXPORT] Saved JSON to {path}\n", FG_GREEN)
            self.status_var.set(f"Exported JSON -> {path}")
        except OSError as exc:
            messagebox.showerror("Export Error", f"Failed to write JSON:\n{exc}")

    def _on_export_csv(self) -> None:
        if not self.current_record:
            messagebox.showinfo("Nothing to Export", "Run a command or select a history row first.")
            return
        entries = self.current_record["payload"].get("entries", [])
        path = filedialog.asksaveasfilename(
            title="Export Parsed Table to CSV",
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv")],
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=["index", "host", "ip", "metric"])
                writer.writeheader()
                for row in entries:
                    writer.writerow({k: row.get(k, "") for k in ("index", "host", "ip", "metric")})
            self._append_llm_console(f"[EXPORT] Saved {len(entries)} CSV rows to {path}\n", FG_GREEN)
            self.status_var.set(f"Exported CSV -> {path}")
        except OSError as exc:
            messagebox.showerror("Export Error", f"Failed to write CSV:\n{exc}")

    def _on_clear(self) -> None:
        if self._busy:
            return
        self.cmd_prompt_var.set("student@pclp-host:~$ [waiting for command selection...]")
        self.summary_var.set("Run any command above to generate a plain-English network summary.")
        self.raw_output_box.delete("1.0", tk.END)
        for item in self.entries_tree.get_children():
            self.entries_tree.delete(item)
        self.json_output.config(state=tk.NORMAL)
        self.json_output.delete("1.0", tk.END)
        self.json_output.config(state=tk.DISABLED)
        self.current_record = None
        self._stop_animation("● IDLE", FG_GREEN)
        self.status_var.set("Workspace cleared.")
