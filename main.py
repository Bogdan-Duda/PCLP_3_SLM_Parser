import tkinter as tk
from src.controller import TelemetryController
from src.gui import TelemetryAppGUI


def main() -> None:
    root = tk.Tk()
    controller = TelemetryController()
    TelemetryAppGUI(root, controller)
    root.mainloop()


if __name__ == "__main__":
    main()
