"""Backward-compatible launcher for the research tool package."""

from research_tool.cli import main


if __name__ == "__main__":
    raise SystemExit(main())
