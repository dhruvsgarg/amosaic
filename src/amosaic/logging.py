import functools
from typing import Callable, Any, Dict
import time
import logging
import sys
import os
from pathlib import Path
from datetime import datetime


# ANSI color codes for terminal output
class LogColors:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"

    # Log level colors
    DEBUG = "\033[36m"  # Cyan
    INFO = "\033[32m"  # Green
    WARNING = "\033[33m"  # Yellow
    ERROR = "\033[31m"  # Red
    CRITICAL = "\033[35m"  # Magenta

    # Component colors
    MODULE = "\033[96m"  # Light Cyan
    FILE = "\033[90m"  # Dark Gray


class ReadableFormatter(logging.Formatter):
    """
    Compact, readable formatter for terminal output with colors but no emojis
    """

    def __init__(self, use_colors=True):
        self.use_colors = use_colors and sys.stderr.isatty()
        super().__init__()

    def format(self, record):
        # Create compact timestamp
        timestamp = datetime.fromtimestamp(record.created).strftime("%H:%M:%S.%f")[:-3]

        # Color coding based on log level
        if self.use_colors:
            level_colors = {
                "DEBUG": LogColors.DEBUG,
                "INFO": LogColors.INFO,
                "WARNING": LogColors.WARNING,
                "ERROR": LogColors.ERROR,
                "CRITICAL": LogColors.CRITICAL,
            }
            level_color = level_colors.get(record.levelname, LogColors.RESET)
            reset = LogColors.RESET
            dim = LogColors.DIM
            module_color = LogColors.MODULE
            file_color = LogColors.FILE
        else:
            level_color = reset = dim = module_color = file_color = ""

        # Compact format with less whitespace
        formatted_message = (
            f"{dim}[{timestamp}]{reset} "
            f"{level_color}{record.levelname:<5}{reset} "
            f"{module_color}{record.name:<20}{reset} "
            f"{file_color}{record.filename}:{record.lineno:3}{reset} "
            f"| {record.getMessage()}"
        )

        return formatted_message


class CSVFormatter(logging.Formatter):
    """
    CSV formatter for structured logging output that can be imported into spreadsheet tools
    """

    def __init__(self):
        super().__init__()

    def format(self, record):
        # Create CSV row with properly escaped fields
        timestamp = datetime.fromtimestamp(record.created).strftime(
            "%Y-%m-%d %H:%M:%S.%f"
        )[:-3]

        # Escape any commas, quotes, or newlines in the message
        message = (
            str(record.getMessage())
            .replace('"', '""')
            .replace("\n", " ")
            .replace("\r", " ")
        )

        csv_row = f'"{timestamp}","{record.levelname}","{record.name}","{record.filename}",{record.lineno},"{record.funcName}","{message}"'

        return csv_row


def setup_logging(
    level=logging.INFO,
    format_type="readable",  # "readable", "csv", or "detailed"
    log_file=None,
    csv_file=None,
    use_colors=True,
    console_output=True,
):
    """
    Set up comprehensive logging with multiple output formats

    Args:
        level: Logging level (default: INFO)
        format_type: "readable" (default), "csv", or "detailed"
        log_file: Optional file to write standard logs
        csv_file: Optional CSV file for structured output
        use_colors: Whether to use colors in terminal output
        console_output: Whether to show logs in console (default: True)
    """

    # Clear existing handlers to avoid duplicates
    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.setLevel(level)

    # Console handler (optional)
    if console_output:
        console_handler = logging.StreamHandler(sys.stderr)

        if format_type == "readable":
            console_formatter = ReadableFormatter(use_colors=use_colors)
        elif format_type == "csv":
            console_formatter = CSVFormatter()
            # Print CSV header to console
            print(
                '"Timestamp","Level","Logger","Filename","LineNo","Function","Message"'
            )
        else:  # detailed format
            console_formatter = logging.Formatter(
                "%(asctime)s - %(levelname)s - %(name)s - %(filename)s:%(lineno)d - %(funcName)s - %(message)s"
            )

        console_handler.setFormatter(console_formatter)
        root_logger.addHandler(console_handler)

    # Optional file handler for regular logs
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = logging.FileHandler(log_file)
        file_formatter = logging.Formatter(
            "%(asctime)s - %(levelname)s - %(name)s - %(filename)s:%(lineno)d - %(funcName)s - %(message)s"
        )
        file_handler.setFormatter(file_formatter)
        root_logger.addHandler(file_handler)

    # Optional CSV file handler
    if csv_file:
        csv_path = Path(csv_file)
        csv_path.parent.mkdir(parents=True, exist_ok=True)

        # Write CSV header if file doesn't exist
        if not csv_path.exists():
            with open(csv_file, "w") as f:
                f.write("Timestamp,Level,Logger,Filename,LineNo,Function,Message\n")

        csv_handler = logging.FileHandler(csv_file)
        csv_formatter = CSVFormatter()
        csv_handler.setFormatter(csv_formatter)
        root_logger.addHandler(csv_handler)


def _safe_format_value(value):
    """Safely format any value for logging, handling lists and complex objects"""
    if isinstance(value, (list, tuple)):
        return f"[{len(value)} items]" if len(value) > 5 else str(value)
    elif isinstance(value, dict):
        return f"{{keys: {list(value.keys())[:3]}{'...' if len(value) > 3 else ''}}}"
    else:
        return str(value)


def log_execution_context(func_name: str, **kwargs):
    """
    Helper function to log execution context with key-value pairs
    """
    logger = logging.getLogger(__name__)
    context_items = [f"{k}={_safe_format_value(v)}" for k, v in kwargs.items()]
    context_str = (
        " | ".join(context_items) if context_items else "no additional context"
    )
    logger.info(f"CONTEXT {func_name} | {context_str}")


def log_performance(func_name: str, duration: float, **metrics):
    """
    Helper function to log performance metrics with safe formatting
    """
    logger = logging.getLogger(__name__)
    metrics_items = [f"{k}={_safe_format_value(v)}" for k, v in metrics.items()]
    metrics_str = " | ".join(metrics_items)
    logger.info(
        f"PERF {func_name} completed | duration={duration:.3f}s | {metrics_str}"
    )


def log_data_flow(step: str, data_info: str):
    """
    Helper function to log data flow and transformations
    """
    logger = logging.getLogger(__name__)
    logger.info(f"DATA {step} | {data_info}")


# Initialize with readable format by default
setup_logging(format_type="readable", use_colors=True)
logger = logging.getLogger(__name__)


def log_node(node_id: str) -> Callable:
    """
    Decorator that logs the execution of a node in the pipeline.
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(state: Dict[str, Any]) -> Dict[str, Any]:
            logger.info(f"EXEC Executing node: {node_id}")
            start_time = time.time()

            try:
                result = func(state)
                end_time = time.time()
                duration = end_time - start_time

                # Add execution info to trace
                if "trace" not in result:
                    result["trace"] = []

                result["trace"].append(
                    {
                        "node_id": node_id,
                        "duration": duration,
                        "status": "success",
                        "timestamp": start_time,
                    }
                )

                log_performance(f"Node {node_id}", duration, status="success")
                return result

            except Exception as e:
                end_time = time.time()
                duration = end_time - start_time

                logger.error(f"ERROR Node {node_id} failed after {duration:.3f}s: {e}")

                # Add error info to trace
                if "trace" not in state:
                    state["trace"] = []

                state["trace"].append(
                    {
                        "node_id": node_id,
                        "duration": duration,
                        "status": "error",
                        "error": str(e),
                        "timestamp": start_time,
                    }
                )

                raise

        return wrapper

    return decorator


def log_edge(from_node: str, to_node: str) -> Callable:
    """
    Creates a transition function that logs edge traversal.
    """

    def transition_fn(state: Dict[str, Any]) -> Dict[str, Any]:
        logger.info(f"TRANSITION {from_node} -> {to_node}")

        if "trace" not in state:
            state["trace"] = []

        state["trace"].append(
            {"type": "edge", "from": from_node, "to": to_node, "timestamp": time.time()}
        )

        return state

    return transition_fn


# Configuration examples and usage instructions
"""
LOGGING CONFIGURATION EXAMPLES:

1. READABLE CONSOLE LOGGING ONLY (Default):
   from amosaic.logging import setup_logging
   setup_logging()

2. CSV LOGGING ONLY (No console output):
   setup_logging(console_output=False, csv_file="logs/execution.csv")

3. BOTH CONSOLE AND CSV:
   setup_logging(csv_file="logs/execution.csv")

4. DETAILED LOGGING TO FILE:
   setup_logging(format_type="detailed", log_file="logs/detailed.log")

5. CSV CONSOLE OUTPUT (for piping to file):
   setup_logging(format_type="csv") > output.csv

ANALYSIS:
- Open CSV files in Excel/Google Sheets
- Use Rainbow CSV VS Code extension
- Filter by Level, Logger, or Function
- Create pivot tables for performance analysis
"""
