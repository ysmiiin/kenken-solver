"""Entry point of the KenKen solver: opens the GUI.

Run from the project folder:  python src/main.py
or from the src folder:       python main.py
"""
import tkinter as tk

from gui.app import KenKenApp


def main():
    """Create the window, build the KenKen app inside it and start the Tk event loop."""
    root = tk.Tk()
    KenKenApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
