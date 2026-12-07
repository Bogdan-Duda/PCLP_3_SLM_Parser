import tkinter as tk
from tkinter import messagebox

from src.controller import TelemetryController
from src.gui import TelemetryAppGUI


def main() -> None:
    root = tk.Tk()
    try:
        controller = TelemetryController()
    except Exception as exc:
        messagebox.showerror("Startup Error", f"Failed to initialize local SLM engine:\n{exc}")
        root.destroy()
        return

    TelemetryAppGUI(root, controller)

    def on_close() -> None:
        controller.shutdown()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()


if __name__ == "__main__":
    main()
