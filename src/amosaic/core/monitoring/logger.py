"""
Consolidated Structured Logger

This module consolidates the logging functionality from the original logging.py
file with additional structured logging capabilities for the orchestration system.

Key Features:
- Structured logging with context
- Component execution logging decorators
- Performance and data flow logging
- Configurable formatting and output
"""

import functools
from typing import Callable, Any, Dict, Optional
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
    """Compact, readable formatter for terminal output with colors"""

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
    """CSV formatter for structured logging output"""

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


class StructuredLogger:
    """
    Structured logger with context management and performance tracking.

    Provides enhanced logging capabilities for the AMosaic framework
    with structured data, context tracking, and performance monitoring.
    """

    def __init__(self, name: str, level: int = logging.INFO):
        """
        Initialize structured logger.

        Args:
            name: Logger name
            level: Logging level
        """
        self.logger = logging.getLogger(name)
        self.logger.setLevel(level)
        self._context = {}

    def set_context(self, **kwargs):
        """Set context information for all subsequent log messages"""
        self._context.update(kwargs)

    def clear_context(self):
        """Clear all context information"""
        self._context.clear()

    def log_with_context(self, level: int, message: str, **kwargs):
        """Log message with current context"""
        context_str = ""
        if self._context or kwargs:
            all_context = {**self._context, **kwargs}
            context_items = [f"{k}={v}" for k, v in all_context.items()]
            context_str = f" [{', '.join(context_items)}]"

        self.logger.log(level, f"{message}{context_str}")

    def info(self, message: str, **kwargs):
        """Log info message with context"""
        self.log_with_context(logging.INFO, message, **kwargs)

    def debug(self, message: str, **kwargs):
        """Log debug message with context"""
        self.log_with_context(logging.DEBUG, message, **kwargs)

    def warning(self, message: str, **kwargs):
        """Log warning message with context"""
        self.log_with_context(logging.WARNING, message, **kwargs)

    def error(self, message: str, **kwargs):
        """Log error message with context"""
        self.log_with_context(logging.ERROR, message, **kwargs)


def setup_logging(
    level=logging.INFO,
    format_type="readable",  # "readable", "csv", or "detailed"
    log_file=None,
    use_colors=True,
):
    """
    Set up logging configuration for AMosaic.

    Args:
        level: Logging level
        format_type: Format type for log output
        log_file: Optional log file path
        use_colors: Whether to use colors in terminal output
    """

    # Clear any existing handlers
    root_logger = logging.getLogger()
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # Create handlers
    handlers = []

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    if format_type == "readable":
        console_handler.setFormatter(ReadableFormatter(use_colors=use_colors))
    elif format_type == "csv":
        console_handler.setFormatter(CSVFormatter())
    else:  # detailed
        console_handler.setFormatter(
            logging.Formatter(
                "%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s"
            )
        )
    handlers.append(console_handler)

    # File handler if specified
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = logging.FileHandler(log_file)
        if format_type == "csv":
            file_handler.setFormatter(CSVFormatter())
            # Write CSV header if file is new
            if not log_path.exists() or log_path.stat().st_size == 0:
                with open(log_file, "w") as f:
                    f.write(
                        '"Timestamp","Level","Logger","Filename","Line","Function","Message"\n'
                    )
        else:
            file_handler.setFormatter(
                logging.Formatter(
                    "%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s"
                )
            )
        handlers.append(file_handler)

    # Configure root logger
    logging.basicConfig(
        level=level,
        handlers=handlers,
        force=True,  # Override any existing configuration
    )


# Utility functions for safe formatting
def _safe_format_value(value: Any, max_length: int = 100) -> str:
    """Safely format a value for logging, truncating if too long"""
    try:
        formatted = str(value)
        if len(formatted) > max_length:
            return formatted[: max_length - 3] + "..."
        return formatted
    except Exception:
        return "<unformattable>"


# Structured logging functions for orchestration
def log_execution_context(context_name: str, **kwargs):
    """Log execution context information"""
    logger = logging.getLogger("amosaic.orchestration")
    context_items = [f"{k}={_safe_format_value(v)}" for k, v in kwargs.items()]
    logger.info(f"🔧 {context_name}: {', '.join(context_items)}")


def log_performance(operation: str, **metrics):
    """Log performance metrics"""
    logger = logging.getLogger("amosaic.performance")
    metric_items = [f"{k}={_safe_format_value(v)}" for k, v in metrics.items()]
    logger.info(f"⚡ {operation}: {', '.join(metric_items)}")


def log_data_flow(flow_name: str, details: str):
    """Log data flow information"""
    logger = logging.getLogger("amosaic.dataflow")
    logger.info(f"📊 {flow_name}: {_safe_format_value(details)}")


def log_edge(from_node: str, to_node: str):
    """Log graph edge creation"""
    logger = logging.getLogger("amosaic.graph")
    logger.debug(f"🔗 Edge: {from_node} → {to_node}")


def log_node(component_id: str):
    """
    Decorator to log component node execution.

    Args:
        component_id: ID of the component being executed

    Returns:
        Decorator function
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            logger = logging.getLogger("amosaic.components")
            start_time = time.time()

            logger.info(f"🚀 Starting component: {component_id}")

            try:
                result = func(*args, **kwargs)
                execution_time = time.time() - start_time

                logger.info(
                    f"✅ Completed component: {component_id} ({execution_time:.3f}s)"
                )

                return result

            except Exception as e:
                execution_time = time.time() - start_time
                logger.error(
                    f"❌ Failed component: {component_id} ({execution_time:.3f}s) - {str(e)}"
                )
                raise

        return wrapper

    return decorator


# Global structured logger instance
_global_logger = None


def get_logger(name: str = "amosaic") -> StructuredLogger:
    """Get a structured logger instance"""
    global _global_logger
    if _global_logger is None:
        _global_logger = StructuredLogger(name)
    return _global_logger


# Initialize logging on module import
if not logging.getLogger().handlers:
    setup_logging()
