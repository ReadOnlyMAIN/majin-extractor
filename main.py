"""Start the Majin resource extractor desktop application."""

import sys


def main():
    try:
        from tools.launcher.window import run
    except ModuleNotFoundError as error:
        if error.name != "PySide6":
            raise
        sys.exit("Install the desktop interface with python -m pip install -r requirements-ui.txt")
    return run()


if __name__ == "__main__":
    sys.exit(main())
