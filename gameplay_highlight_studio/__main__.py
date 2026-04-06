from gameplay_highlight_studio.cli import main as cli_main
import sys


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "gui":
        from gameplay_highlight_studio.gui import launch

        raise SystemExit(launch())

    raise SystemExit(cli_main())
