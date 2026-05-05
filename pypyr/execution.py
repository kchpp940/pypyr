"""Execution coordination for pypyr pipeline runner.

This module provides data structures and coordination functions to separate
concerns between CLI parsing, configuration preparation, pipeline loading,
context initialization, step group selection, and error handling.
"""
from __future__ import annotations

import logging
import signal
from dataclasses import dataclass, field
from os import PathLike
from typing import Any


logger = logging.getLogger(__name__)


@dataclass
class PipelineConfig:
    """Configuration for running a pipeline.

    This data class encapsulates all the parameters needed to run a pipeline,
    separating concerns between preparation from the actual execution logic.

    Attributes:
        name (str): Name of pipeline, sans .yaml at end.
        context_args (list[str] | None): Input arguments for context_parser.
        parse_input (bool | None): Whether to run context_parser.
            If None, will be calculated based on args_in and dict_in.
        dict_in (dict | None): Dict to initialize Context with.
        loader (str | None): Pipeline loader module name.
        groups (list[str] | None): Step-groups to run.
        success_group (str | None): Step-group to run on success.
        failure_group (str | None): Step-group to run on failure.
        py_dir (str | bytes | PathLike | None): Custom python modules dir.
    """
    name: str
    context_args: list[str] | None = None
    parse_input: bool | None = None
    dict_in: dict[str, Any] | None = None
    loader: str | None = None
    groups: list[str] | None = None
    success_group: str | None = None
    failure_group: str | None = None
    py_dir: str | bytes | PathLike | None = None


@dataclass
class ExecutionPlan:
    """Resolved execution plan for a pipeline run.

    Contains the resolved step-groups to execute, with all defaults applied.

    This separates the concern of calculating default groups/success_group/failure_group
    from the actual execution logic.

    Attributes:
        groups (list[str]): Step-groups to run. Never None.
        success_group (str | None): Step-group to run on success.
        failure_group (str | None): Step-group to run on failure.
        use_defaults (bool): Whether defaults were applied (no explicit groups).
    """
    groups: list[str]
    success_group: str | None
    failure_group: str | None
    use_defaults: bool = field(default=False, repr=False)


@dataclass
class CliConfig:
    """CLI-specific configuration.

    Separates CLI parsing concerns from pipeline execution concerns.

    Attributes:
        pipeline_name (str): Name of pipeline to run.
        context_args (list[str] | None): Context arguments from CLI.
        log_level (int | None): Log level.
        log_path (str | None): Log file path.
        groups (list[str] | None): Step-groups from CLI.
        success_group (str | None): Success group from CLI.
        failure_group (str | None): Failure group from CLI.
        py_dir (str | bytes | PathLike | None): Python modules dir from CLI.
    """
    pipeline_name: str
    context_args: list[str] | None = None
    log_level: int | None = None
    log_path: str | None = None
    groups: list[str] | None = None
    success_group: str | None = None
    failure_group: str | None = None
    py_dir: str | bytes | PathLike | None = None


@dataclass
class ExitResult:
    """Result of a pipeline execution for CLI purposes.

    Encapsulates the exit code and any exception that occurred.

    Attributes:
        exit_code (int): Exit code (0 for success, non-zero for failure).
        exception (Exception | None): The exception that caused failure, if any.
    """
    exit_code: int
    exception: Exception | None = None


EXIT_CODE_SUCCESS = 0
EXIT_CODE_ERROR = 255
EXIT_CODE_KEYBOARD_INTERRUPT = 128 + signal.SIGINT


def resolve_execution_plan(
    groups: list[str] | None,
    success_group: str | None,
    failure_group: str | None,
    default_group: str,
    default_success_group: str,
    default_failure_group: str
) -> ExecutionPlan:
    """Resolve the execution plan with defaults applied.

    This coordination function calculates the final step-groups to run,
    applying the default logic consistently with the original implementation:

    - If no explicit groups specified: use default_group
    - Only if BOTH success_group AND failure_group are not explicitly specified:
      use default_success_group and default_failure_group

    This separates the concern of default value calculation from the actual
    execution logic in Pipeline._run_pipeline().

    IMPORTANT: This function preserves the original behavior exactly, including
    the use of `not` checks (falsy values like empty strings are treated as
    "not specified") rather than `is None` checks.

    Args:
        groups (list[str] | None): Explicit groups from caller.
        success_group (str | None): Explicit success group from caller.
        failure_group (str | None): Explicit failure group from caller.
        default_group (str): Default main group (usually 'steps').
        default_success_group (str): Default success group (usually 'on_success').
        default_failure_group (str): Default failure group (usually 'on_failure').

    Returns:
        ExecutionPlan: The resolved execution plan with all defaults applied.
    """
    use_defaults = not groups

    if use_defaults:
        final_groups = [default_group]

        if not success_group and not failure_group:
            final_success_group = default_success_group
            final_failure_group = default_failure_group
        else:
            final_success_group = success_group
            final_failure_group = failure_group
    else:
        final_groups = groups
        final_success_group = success_group
        final_failure_group = failure_group

    return ExecutionPlan(
        groups=final_groups,
        success_group=final_success_group,
        failure_group=final_failure_group,
        use_defaults=use_defaults
    )


def get_exception_exit_code(exception: Exception) -> int:
    """Map exception type to exit code.

    This coordination function handles the mapping between exception types
    and CLI exit codes, separating this concern from the actual error
    handling logic in cli.py.

    Standard shell exit codes:
    - 0: Success
    - 128 + signum: Signal exit (e.g., 130 for SIGINT/KeyboardInterrupt)
    - 255: General error

    Args:
        exception (Exception): The exception that was raised.

    Returns:
        int: The corresponding exit code.
    """
    if isinstance(exception, KeyboardInterrupt):
        return EXIT_CODE_KEYBOARD_INTERRUPT
    return EXIT_CODE_ERROR


def should_print_traceback(log_level: int | None) -> bool:
    """Determine whether to print traceback based on log level.

    This coordination function separates the traceback decision logic from
    the error handling flow in cli.py.

    Original behavior: Print traceback only when log_level < 10.

    Args:
        log_level (int | None): The configured log level.

    Returns:
        bool: True if traceback should be printed, False otherwise.
    """
    return log_level is not None and log_level < 10
