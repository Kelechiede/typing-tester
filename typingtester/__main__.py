from __future__ import annotations


def main() -> None:
    from .storage import Storage, default_db_path
    from .ui import App

    App(Storage(default_db_path())).mainloop()


if __name__ == "__main__":
    main()
