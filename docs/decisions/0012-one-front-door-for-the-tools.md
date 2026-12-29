# 12. One front door for the tools

Status: accepted

## Context

The project grew about twenty small command-line tools, each run as `python -m delay_radar.<module>`. A new
reader had to read the Makefile or the README to learn the module names, and the Makefile had one target per
tool. Adding a tool meant remembering to add a target, a README line and a doc entry.

## Decision

`src/delay_radar/__main__.py` holds one table from a short name to a module (`status`, `digest`, `hub`, `diff`,
`week-report` and so on). `python -m delay_radar` lists them with each tool's first docstring line, and
`python -m delay_radar <name> [args]` runs one. `pyproject.toml` installs the same entry point as `delay-radar`.
The tools themselves are unchanged and can still be run by module name. A mistyped name exits with 2 and
suggests the closest real one.

## Consequences

- The list of tools is one dictionary, and a test checks that every entry names a module with a `main`.
- The description shown for a tool is its docstring, so it cannot drift from the code.
- Only an integer result is treated as an exit code. Some tools return a path or text; those count as success.
- `make run CMD=<name>` gives the same door to people who live in `make`; the existing targets stay.
