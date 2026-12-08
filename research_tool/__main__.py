import sys

if len(sys.argv) > 1 and sys.argv[1] == "jobs":
    from research_tool.jobs_cli import main

    sys.argv.pop(1)
else:
    from research_tool.cli import main

raise SystemExit(main())
