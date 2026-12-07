"""Запуск Tkinter-интерфейса: python3 -m lab12."""

from __future__ import annotations


def run() -> None:
    try:
        from .ui import main
    except ImportError as exc:
        print("Tkinter недоступен в этом окружении.")
        print("Установите пакет python3-tk (или libtk) и запустите снова.")
        print(f"Подробности: {exc}")
        return
    main()


if __name__ == "__main__":
    run()
