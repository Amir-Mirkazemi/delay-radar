"""Shell completion for `python -m delay_radar` and the `delay-radar` command.

    python -m delay_radar completion bash     # then:  eval "$(python -m delay_radar completion bash)"
    python -m delay_radar completion zsh

Completes the tool name (the first word) from the same table the front door uses, so it cannot go out of date.
After the tool name the shell falls back to completing file names, which suits tools that take a log or a site
folder."""
import sys

from delay_radar import __main__ as front_door

SHELLS = ("bash", "zsh")


def names() -> list[str]:
    return sorted(front_door.COMMANDS)


def bash() -> str:
    words = " ".join(names())
    return f'''_delay_radar() {{
  local cur="${{COMP_WORDS[COMP_CWORD]}}"
  if [ "$COMP_CWORD" -eq 1 ]; then
    COMPREPLY=( $(compgen -W "{words} help list" -- "$cur") )
  else
    COMPREPLY=( $(compgen -f -- "$cur") )
  fi
}}
complete -F _delay_radar delay-radar
complete -F _delay_radar -o default "python -m delay_radar"
'''


def zsh() -> str:
    words = " ".join(names())
    return f'''#compdef delay-radar
_delay_radar() {{
  if (( CURRENT == 2 )); then
    compadd {words} help list
  else
    _files
  fi
}}
compdef _delay_radar delay-radar
'''


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in SHELLS:
        print(f"Usage: python -m delay_radar completion {'|'.join(SHELLS)}", file=sys.stderr)
        return 2
    print(bash() if argv[0] == "bash" else zsh(), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
