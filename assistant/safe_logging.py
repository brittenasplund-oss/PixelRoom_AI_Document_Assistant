"""Write technical facts about errors to the log, and never what an error says.

The message of an exception can quote the document or the answer from the AI. The class and the stack trace cannot.
"""

import logging
import traceback
import warnings
from datetime import datetime

import anthropic  # noqa: F401  Sets the level of its own logger when imported, so it must come first.


def _reasons(error: BaseException) -> list[BaseException]:
    """The error, followed by the errors that caused it."""
    chain = []
    while error is not None and error not in chain:
        chain.append(error)
        error = error.__cause__ or (None if error.__suppress_context__ else error.__context__)
    return chain


def describe_error(error: BaseException) -> str:
    """The exception classes and the lines of code they passed. Messages and values are left out."""
    chain = _reasons(error)
    stacks = [
        f"Stack trace of {type(reason).__name__}:\n{''.join(traceback.format_tb(reason.__traceback__))}".rstrip()
        for reason in chain
    ]
    return "\n".join([f"Reason: {', caused by '.join(type(reason).__name__ for reason in chain)}", *stacks])


def log_error(log: logging.Logger, message: str, error: BaseException, level: int = logging.ERROR) -> None:
    """Log a fixed message and the technical facts. Never put anything from a document in the message."""
    time = datetime.now().astimezone().isoformat(timespec="seconds")
    log.log(level, "%s %s: %s\n%s", time, logging.getLevelName(level), message, describe_error(error))


class _SafeErrors(logging.Filter):
    """Replace the exception in a log record with its technical facts."""

    def filter(self, record: logging.LogRecord) -> bool:
        if record.exc_info and record.exc_info[1]:
            record.msg = f"{record.getMessage()}\n{describe_error(record.exc_info[1])}"
            record.args = record.exc_info = record.exc_text = None
        return True


# Streamlit logs the errors that the app does not catch.
for _name in ("streamlit.error_util", "streamlit.runtime.app_session", "streamlit.runtime.scriptrunner.script_runner"):
    logging.getLogger(_name).addFilter(_SafeErrors())

# These libraries can quote the content: pypdf in warnings about damaged files, anthropic in its debug log,
# and pydantic in warnings about an unexpected answer.
logging.getLogger("pypdf").setLevel(logging.CRITICAL)
logging.getLogger("anthropic").setLevel(logging.WARNING)
warnings.filterwarnings("ignore", message="Pydantic serializer warnings")
