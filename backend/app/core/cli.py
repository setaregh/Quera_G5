"""How a command stops when it cannot do its work for a reason that is not a bug."""

from collections.abc import Callable


class CommandError(Exception):
    """The process cannot go on. The text tells the person who started it why, or what to do."""


def run_command(main: Callable[[], None]) -> None:
    """Run the command. An expected failure prints only its text, and the exit code is 1."""
    try:
        main()
    except (CommandError, OSError) as error:
        raise SystemExit(str(error)) from None
