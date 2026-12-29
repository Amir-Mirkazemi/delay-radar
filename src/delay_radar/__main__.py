"""One front door for the command-line tools.

    python -m delay_radar              # list the commands
    python -m delay_radar digest       # run one (anything after the name goes to that tool)
    python -m delay_radar site-check

Every command is a module that can still be run on its own (`python -m delay_radar.digest`); this only
saves remembering which module does what. Nothing here reads data or touches the network."""
import difflib
import importlib
import inspect
import sys

# command name -> module. One line per tool a person might type; the description is that module's own first line.
COMMANDS = {
    "alert": "alert",
    "diff": "board_diff",
    "completion": "completion",
    "daily": "daily",
    "demo": "demo",
    "digest": "digest",
    "doctor": "doctor",
    "export-log": "log_export",
    "freshness": "freshness",
    "hub": "hub_text",
    "log-check": "log_check",
    "log-compact": "log_compact",
    "log-drift": "log_drift",
    "model-card": "model_card",
    "movers": "movers",
    "site": "site_build",
    "site-check": "site_verify",
    "slo": "slo",
    "sources": "sources",
    "status": "status",
    "week-report": "week_report",
    "streaks": "streaks",
    "what-if": "scenarios",
}


def describe(module_name: str) -> str:
    """The first line of a module's docstring, without the trailing full stop."""
    doc = importlib.import_module(f"delay_radar.{module_name}").__doc__ or ""
    return doc.strip().splitlines()[0].rstrip(".") if doc.strip() else module_name


def listing() -> str:
    width = max(len(name) for name in COMMANDS)
    lines = ["Usage: python -m delay_radar <command> [arguments]", "More on one tool: python -m delay_radar help <command>", "", "Commands:"]
    lines += [f"  {name.ljust(width)}  {describe(module)}" for name, module in sorted(COMMANDS.items())]
    return "\n".join(lines)


def help_for(name: str) -> str:
    """A tool's whole module docstring: what it does, how to run it and what it reads."""
    doc = importlib.import_module(f"delay_radar.{COMMANDS[name]}").__doc__ or ""
    return inspect.cleandoc(doc) or name


def run(name: str, args: list[str]) -> int:
    """Call a command's `main`, passing the arguments only if it takes any. Only a whole number is an exit code:
    a tool that returns text or a path (the site build, the what-if table) has already printed it, so that is success."""
    main = importlib.import_module(f"delay_radar.{COMMANDS[name]}").main
    takes_args = bool(inspect.signature(main).parameters)
    result = main(args) if takes_args else main()
    return result if isinstance(result, int) else 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ("help", "-h", "--help") and len(argv) > 1:
        name = argv[1]
        if name not in COMMANDS:
            print(f"Unknown command '{name}'. Run `python -m delay_radar` to list them.", file=sys.stderr)
            return 2
        print(help_for(name))
        return 0
    if argv and argv[0] in ("--version", "-V"):
        from delay_radar import __version__
        print(f"delay-radar {__version__}")
        return 0
    if not argv or argv[0] in ("-h", "--help", "help", "list"):
        print(listing())
        return 0
    name, rest = argv[0], argv[1:]
    if name not in COMMANDS:
        close = difflib.get_close_matches(name, COMMANDS, n=1)
        hint = f" Did you mean '{close[0]}'?" if close else ""
        print(f"Unknown command '{name}'.{hint} Run `python -m delay_radar` to list them.", file=sys.stderr)
        return 2
    return run(name, rest)


if __name__ == "__main__":
    sys.exit(main())
