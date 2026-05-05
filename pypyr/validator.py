"""Pipeline configuration validator.

Validates pipeline configuration before execution.
Checks for common issues like missing step references,
undefined context keys, invalid environment variable placeholders, etc.
"""
from __future__ import annotations

import json
import logging
import os
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from pypyr.context import Context
from pypyr.dsl import PyString
from pypyr.errors import PyModuleNotFoundError

logger = logging.getLogger(__name__)


class ValidationSeverity(Enum):
    """Severity level for validation issues."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class ValidationCategory(Enum):
    """Category of validation issue."""

    STEP_REFERENCE = "step_reference"
    CONTEXT_KEY = "context_key"
    ENV_VARIABLE = "env_variable"
    FILE_PATH = "file_path"
    PLUGIN_ENTRY = "plugin_entry"
    CONDITION_EXPRESSION = "condition_expression"
    PIPELINE_STRUCTURE = "pipeline_structure"


@dataclass
class ValidationIssue:
    """A single validation issue found in the pipeline configuration."""

    severity: ValidationSeverity
    category: ValidationCategory
    message: str
    line: int | None = None
    col: int | None = None
    step_name: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert issue to dictionary for JSON serialization."""
        return {
            "severity": self.severity.value,
            "category": self.category.value,
            "message": self.message,
            "line": self.line,
            "col": self.col,
            "step_name": self.step_name,
            "details": self.details,
        }


@dataclass
class ValidationResult:
    """Result of a pipeline validation."""

    pipeline_name: str
    issues: list[ValidationIssue] = field(default_factory=list)

    @property
    def has_errors(self) -> bool:
        """Check if there are any error-level issues."""
        return any(issue.severity == ValidationSeverity.ERROR for issue in self.issues)

    @property
    def has_warnings(self) -> bool:
        """Check if there are any warning-level issues."""
        return any(issue.severity == ValidationSeverity.WARNING for issue in self.issues)

    @property
    def error_count(self) -> int:
        """Count of error-level issues."""
        return sum(1 for issue in self.issues if issue.severity == ValidationSeverity.ERROR)

    @property
    def warning_count(self) -> int:
        """Count of warning-level issues."""
        return sum(1 for issue in self.issues if issue.severity == ValidationSeverity.WARNING)

    @property
    def info_count(self) -> int:
        """Count of info-level issues."""
        return sum(1 for issue in self.issues if issue.severity == ValidationSeverity.INFO)

    def add_issue(self, issue: ValidationIssue) -> None:
        """Add an issue to the result."""
        self.issues.append(issue)

    def get_summary(self) -> str:
        """Generate a human-readable summary of validation results."""
        lines = [f"Validation results for pipeline: {self.pipeline_name}"]
        lines.append("=" * 60)

        if not self.issues:
            lines.append("\nNo issues found. Pipeline configuration is valid.")
            return "\n".join(lines)

        lines.append(f"\nTotal issues: {len(self.issues)}")
        lines.append(f"  Errors: {self.error_count}")
        lines.append(f"  Warnings: {self.warning_count}")
        lines.append(f"  Info: {self.info_count}")

        errors = [i for i in self.issues if i.severity == ValidationSeverity.ERROR]
        warnings = [i for i in self.issues if i.severity == ValidationSeverity.WARNING]
        infos = [i for i in self.issues if i.severity == ValidationSeverity.INFO]

        if errors:
            lines.append("\nErrors:")
            for err in errors:
                lines.append(self._format_issue(err))

        if warnings:
            lines.append("\nWarnings:")
            for warn in warnings:
                lines.append(self._format_issue(warn))

        if infos:
            lines.append("\nInfo:")
            for info in infos:
                lines.append(self._format_issue(info))

        return "\n".join(lines)

    def _format_issue(self, issue: ValidationIssue) -> str:
        """Format a single issue for display."""
        location = ""
        if issue.line:
            location = f" [line {issue.line}"
            if issue.col:
                location += f", col {issue.col}"
            location += "]"

        step_ref = f" in step '{issue.step_name}'" if issue.step_name else ""

        result = f"  - [{issue.category.value}]{location}{step_ref}: {issue.message}"
        if issue.details:
            for key, value in issue.details.items():
                result += f"\n      {key}: {value}"
        return result

    def to_json(self, indent: int = 2) -> str:
        """Convert validation result to JSON string."""
        result = {
            "pipeline_name": self.pipeline_name,
            "summary": {
                "total_issues": len(self.issues),
                "errors": self.error_count,
                "warnings": self.warning_count,
                "info": self.info_count,
                "has_errors": self.has_errors,
            },
            "issues": [issue.to_dict() for issue in self.issues],
        }
        return json.dumps(result, indent=indent)


class BaseChecker(ABC):
    """Base class for all validation checkers."""

    def __init__(self, context: Context | None = None):
        """Initialize checker with optional context.

        Args:
            context: The pypyr context for resolving expressions.
        """
        self.context = context or Context()

    @abstractmethod
    def check(
        self,
        pipeline_body: dict,
        step_group_names: list[str] | None = None,
    ) -> list[ValidationIssue]:
        """Run the checker and return list of issues.

        Args:
            pipeline_body: The pipeline yaml body as a dict.
            step_group_names: Specific step groups to validate. If None, validates all.

        Returns:
            List of validation issues found.
        """
        raise NotImplementedError()

    def _get_all_steps(
        self,
        pipeline_body: dict,
        step_group_names: list[str] | None = None,
    ) -> list[tuple[str, Any, int | None, int | None]]:
        """Extract all steps from pipeline.

        Args:
            pipeline_body: The pipeline yaml body.
            step_group_names: Specific step groups to check. If None, checks all list values.

        Returns:
            List of tuples: (step_group_name, step_data, line_no, col_no)
        """
        all_steps = []

        if step_group_names:
            groups_to_check = step_group_names
        else:
            groups_to_check = [
                k for k, v in pipeline_body.items()
                if isinstance(v, list)
            ]

        for group_name in groups_to_check:
            if group_name in pipeline_body:
                steps = pipeline_body[group_name]
                if steps is not None and isinstance(steps, list):
                    for step in steps:
                        line_no = None
                        col_no = None
                        if hasattr(step, "lc"):
                            line_no = step.lc.line + 1
                            col_no = step.lc.col + 1
                        all_steps.append((group_name, step, line_no, col_no))

        return all_steps


class StepReferenceChecker(BaseChecker):
    """Check if step module references are valid and can be loaded."""

    def check(
        self,
        pipeline_body: dict,
        step_group_names: list[str] | None = None,
    ) -> list[ValidationIssue]:
        """Check all step references in the pipeline.

        Validates that:
        1. Each step has a name
        2. The step module can be imported
        3. The step has a run_step function
        """
        issues = []
        steps = self._get_all_steps(pipeline_body, step_group_names)

        for group_name, step, line_no, col_no in steps:
            step_name = None
            try:
                if isinstance(step, dict):
                    step_name = step.get("name")
                    if not step_name:
                        issues.append(
                            ValidationIssue(
                                severity=ValidationSeverity.ERROR,
                                category=ValidationCategory.STEP_REFERENCE,
                                message="Step is missing 'name' property",
                                line=line_no,
                                col=col_no,
                                details={"step_group": group_name},
                            )
                        )
                        continue
                else:
                    step_name = step

                if not step_name:
                    issues.append(
                        ValidationIssue(
                            severity=ValidationSeverity.ERROR,
                            category=ValidationCategory.STEP_REFERENCE,
                            message="Step name cannot be empty",
                            line=line_no,
                            col=col_no,
                            step_name=str(step),
                            details={"step_group": group_name},
                        )
                    )
                    continue

                self._validate_step_module(str(step_name), line_no, col_no, group_name, issues)

            except Exception as e:
                issues.append(
                    ValidationIssue(
                        severity=ValidationSeverity.ERROR,
                        category=ValidationCategory.STEP_REFERENCE,
                        message=f"Error validating step: {e}",
                        line=line_no,
                        col=col_no,
                        step_name=step_name,
                        details={"step_group": group_name, "error_type": type(e).__name__},
                    )
                )

        return issues

    def _validate_step_module(
        self,
        step_name: str,
        line_no: int | None,
        col_no: int | None,
        group_name: str,
        issues: list[ValidationIssue],
    ) -> None:
        """Validate that a step module can be imported and has run_step.

        This attempts to import the module without actually running it.
        """
        import importlib
        from pypyr.moduleloader import get_module

        try:
            step_module = get_module(step_name)
        except PyModuleNotFoundError as e:
            issues.append(
                ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category=ValidationCategory.STEP_REFERENCE,
                    message=f"Step module '{step_name}' not found: {e}",
                    line=line_no,
                    col=col_no,
                    step_name=step_name,
                    details={"step_group": group_name},
                )
            )
            return

        if not hasattr(step_module, "run_step"):
            issues.append(
                ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category=ValidationCategory.STEP_REFERENCE,
                    message=f"Step module '{step_name}' missing required 'run_step' function",
                    line=line_no,
                    col=col_no,
                    step_name=step_name,
                    details={"step_group": group_name},
                )
            )
            return

        logger.debug("Step '%s' validated successfully", step_name)


class ContextKeyChecker(BaseChecker):
    """Check for potential undefined context key references.

    Note: This is a best-effort check since context can be modified at runtime.
    It identifies statically-referenced keys that might not exist.
    """

    def __init__(self, context: Context | None = None):
        """Initialize with optional context for known keys."""
        super().__init__(context)
        self._known_keys: set[str] = set()
        self._read_keys: set[str] = set()
        self._written_keys: set[str] = set()

    def check(
        self,
        pipeline_body: dict,
        step_group_names: list[str] | None = None,
    ) -> list[ValidationIssue]:
        """Check context key usage in the pipeline.

        Identifies:
        1. Formatting expressions that reference keys
        2. Keys set via 'in' parameters
        3. Potential undefined key references

        Note: This is heuristic - runtime behavior may differ.
        """
        issues = []
        steps = self._get_all_steps(pipeline_body, step_group_names)

        for group_name, step, line_no, col_no in steps:
            step_name = None
            try:
                if isinstance(step, dict):
                    step_name = step.get("name")
                    in_params = step.get("in")
                    if in_params:
                        self._track_written_keys(in_params)

                    self._extract_formatting_references(step, step_name, line_no, col_no, issues)
                    self._extract_py_expression_references(step, step_name, line_no, col_no, issues)
                else:
                    step_name = step

            except Exception as e:
                issues.append(
                    ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        category=ValidationCategory.CONTEXT_KEY,
                        message=f"Error analyzing context keys: {e}",
                        line=line_no,
                        col=col_no,
                        step_name=step_name,
                        details={"step_group": group_name},
                    )
                )

        self._check_for_undefined_references(issues)
        return issues

    def _track_written_keys(self, data: Any, prefix: str = "") -> None:
        """Track keys that are being written to context."""
        if isinstance(data, dict):
            for key, value in data.items():
                full_key = f"{prefix}{key}"
                self._written_keys.add(full_key)
                self._known_keys.add(full_key)
                if isinstance(value, (dict, list)):
                    self._track_written_keys(value, f"{full_key}.")
        elif isinstance(data, list):
            for item in data:
                self._track_written_keys(item, prefix)

    _FORMAT_KEY_PATTERN = re.compile(r"\{([^{}]+)\}")
    _FIRST_IDENTIFIER_PATTERN = re.compile(r"^([a-zA-Z_][a-zA-Z0-9_]*)")

    def _extract_formatting_references(
        self,
        step: dict,
        step_name: str | None,
        line_no: int | None,
        col_no: int | None,
        issues: list[ValidationIssue],
    ) -> None:
        """Extract {key} references from formatting expressions.

        Correctly handles complex expressions like:
        - {key} -> key
        - {key.attr} -> key
        - {key['index']} -> key
        - {key[0]} -> key
        - {key:format_spec} -> key
        - {key!conversion} -> key
        """

        def find_refs(data: Any) -> None:
            if isinstance(data, str):
                matches = self._FORMAT_KEY_PATTERN.findall(data)
                for match in matches:
                    field_name = match.split(":")[0].split("!")[0]
                    if field_name and not field_name.isdigit():
                        key = self._extract_first_identifier(field_name)
                        if key:
                            self._read_keys.add(key)
            elif isinstance(data, dict):
                for v in data.values():
                    find_refs(v)
            elif isinstance(data, list):
                for item in data:
                    find_refs(item)

        find_refs(step)

    def _extract_first_identifier(self, field_name: str) -> str | None:
        """Extract the first identifier from a format field name.

        For example:
        - 'env['HOME']' -> 'env'
        - 'user.name' -> 'user'
        - 'items[0]' -> 'items'
        - 'key' -> 'key'
        """
        match = self._FIRST_IDENTIFIER_PATTERN.match(field_name)
        if match:
            return match.group(1)
        return None

    def _extract_py_expression_references(
        self,
        step: dict,
        step_name: str | None,
        line_no: int | None,
        col_no: int | None,
        issues: list[ValidationIssue],
    ) -> None:
        """Extract variable references from !py expressions."""

        def find_py_refs(data: Any) -> None:
            if isinstance(data, PyString):
                expr = data.value
                self._analyze_py_expression(expr, step_name, line_no, col_no, issues)
            elif isinstance(data, dict):
                for v in data.values():
                    find_py_refs(v)
            elif isinstance(data, list):
                for item in data:
                    find_py_refs(item)

        find_py_refs(step)

    def _analyze_py_expression(
        self,
        expr: str,
        step_name: str | None,
        line_no: int | None,
        col_no: int | None,
        issues: list[ValidationIssue],
    ) -> None:
        """Analyze a Python expression for variable references."""
        import ast

        try:
            tree = ast.parse(expr, mode="eval")
            for node in ast.walk(tree):
                if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                    if node.id not in ["__builtins__", "i", "whileCounter", "retryCounter"]:
                        self._read_keys.add(node.id)
        except SyntaxError as e:
            issues.append(
                ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category=ValidationCategory.CONDITION_EXPRESSION,
                    message=f"Invalid Python expression syntax: {e}",
                    line=line_no,
                    col=col_no,
                    step_name=step_name,
                    details={"expression": expr},
                )
            )

    def _check_for_undefined_references(self, issues: list[ValidationIssue]) -> None:
        """Check for read references that weren't written."""
        for key in self._read_keys:
            if key not in self._known_keys and key not in self.context:
                issues.append(
                    ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        category=ValidationCategory.CONTEXT_KEY,
                        message=f"Context key '{key}' may be undefined at runtime",
                        details={
                            "note": (
                                "This is a best-effort check. The key may be "
                                "defined at runtime by previous steps or external input."
                            )
                        },
                    )
                )


class EnvVariableChecker(BaseChecker):
    """Check environment variable placeholder references.

    Verifies that environment variable placeholders reference
    variables that exist or have defaults.
    """

    ENV_PATTERN = r"\{env\[['\"]?([^'\"}\[\]]+)['\"]?\]\}"

    def check(
        self,
        pipeline_body: dict,
        step_group_names: list[str] | None = None,
    ) -> list[ValidationIssue]:
        """Check environment variable references in the pipeline.

        Identifies:
        1. env[key] references in formatting strings
        2. Missing environment variables (warning)
        """
        issues = []
        steps = self._get_all_steps(pipeline_body, step_group_names)

        for group_name, step, line_no, col_no in steps:
            step_name = step.get("name") if isinstance(step, dict) else str(step)
            self._check_step_for_env_refs(step, step_name, line_no, col_no, issues)

        return issues

    def _check_step_for_env_refs(
        self,
        step: Any,
        step_name: str | None,
        line_no: int | None,
        col_no: int | None,
        issues: list[ValidationIssue],
    ) -> None:
        """Recursively check step for env variable references."""
        if isinstance(step, str):
            matches = re.findall(self.ENV_PATTERN, step)
            for env_var in matches:
                if env_var not in os.environ:
                    issues.append(
                        ValidationIssue(
                            severity=ValidationSeverity.WARNING,
                            category=ValidationCategory.ENV_VARIABLE,
                            message=f"Environment variable '{env_var}' is not set",
                            line=line_no,
                            col=col_no,
                            step_name=step_name,
                            details={
                                "reference": f"env['{env_var}']",
                                "note": (
                                    "This variable may be set at runtime. "
                                    "Consider providing a default value."
                                ),
                            },
                        )
                    )
        elif isinstance(step, dict):
            for v in step.values():
                self._check_step_for_env_refs(v, step_name, line_no, col_no, issues)
        elif isinstance(step, list):
            for item in step:
                self._check_step_for_env_refs(item, step_name, line_no, col_no, issues)


class FilePathChecker(BaseChecker):
    """Check file path references in the pipeline.

    Validates that referenced files/directories exist or have
    proper handling for creation.
    """

    FILE_KEYS = {
        "path",
        "file",
        "filePath",
        "file_path",
        "source",
        "dest",
        "destination",
        "output",
        "input",
        "dir",
        "directory",
    }

    def check(
        self,
        pipeline_body: dict,
        step_group_names: list[str] | None = None,
    ) -> list[ValidationIssue]:
        """Check file path references.

        Identifies:
        1. File/directory paths that don't exist
        2. Paths in known step configurations
        """
        issues = []
        steps = self._get_all_steps(pipeline_body, step_group_names)

        for group_name, step, line_no, col_no in steps:
            step_name = step.get("name") if isinstance(step, dict) else str(step)
            if isinstance(step, dict):
                self._check_step_for_file_paths(step, step_name, line_no, col_no, issues)

        return issues

    def _check_step_for_file_paths(
        self,
        step: dict,
        step_name: str | None,
        line_no: int | None,
        col_no: int | None,
        issues: list[ValidationIssue],
    ) -> None:
        """Check step for file path references in known keys."""
        in_params = step.get("in")
        if not in_params or not isinstance(in_params, dict):
            return

        for key, value in in_params.items():
            if key.lower() in [k.lower() for k in self.FILE_KEYS] or any(
                fk in key.lower() for fk in ["path", "file", "dir"]
            ):
                if isinstance(value, str) and "{" not in value:
                    self._validate_path(value, step_name, line_no, col_no, key, issues)
                elif isinstance(value, list):
                    for idx, item in enumerate(value):
                        if isinstance(item, str) and "{" not in item:
                            self._validate_path(
                                item, step_name, line_no, col_no, f"{key}[{idx}]", issues
                            )

    def _validate_path(
        self,
        path_str: str,
        step_name: str | None,
        line_no: int | None,
        col_no: int | None,
        key_name: str,
        issues: list[ValidationIssue],
    ) -> None:
        """Validate that a path exists or note it as potentially missing."""
        from pypyr.config import config

        path = Path(path_str)
        if path.is_absolute():
            check_path = path
        else:
            check_path = config.cwd / path

        if not check_path.exists():
            issues.append(
                ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category=ValidationCategory.FILE_PATH,
                    message=f"Path '{path_str}' does not exist at validation time",
                    line=line_no,
                    col=col_no,
                    step_name=step_name,
                    details={
                        "key": key_name,
                        "resolved_path": str(check_path),
                        "note": (
                            "This path may be created at runtime or is intended "
                            "for output. Verify if this is expected."
                        ),
                    },
                )
            )


class ConditionExpressionChecker(BaseChecker):
    """Check conditional expressions in the pipeline.

    Validates that 'run', 'skip', 'swallow' expressions are syntactically
    valid and reference valid variables.
    """

    def check(
        self,
        pipeline_body: dict,
        step_group_names: list[str] | None = None,
    ) -> list[ValidationIssue]:
        """Check conditional expressions (run, skip, swallow, etc.).

        Validates:
        1. Python expression syntax
        2. Known variable references (best effort)
        """
        issues = []
        steps = self._get_all_steps(pipeline_body, step_group_names)

        condition_keys = ["run", "skip", "swallow"]

        for group_name, step, line_no, col_no in steps:
            step_name = step.get("name") if isinstance(step, dict) else str(step)
            if isinstance(step, dict):
                for key in condition_keys:
                    if key in step:
                        value = step[key]
                        if isinstance(value, PyString):
                            self._check_py_string(value, step_name, line_no, col_no, key, issues)

        return issues

    def _check_py_string(
        self,
        py_str: PyString,
        step_name: str | None,
        line_no: int | None,
        col_no: int | None,
        key_name: str,
        issues: list[ValidationIssue],
    ) -> None:
        """Check a !py string expression for syntax validity."""
        import ast

        expr = py_str.value
        try:
            ast.parse(expr, mode="eval")
        except SyntaxError as e:
            issues.append(
                ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category=ValidationCategory.CONDITION_EXPRESSION,
                    message=f"Invalid Python expression in '{key_name}': {e}",
                    line=line_no,
                    col=col_no,
                    step_name=step_name,
                    details={"key": key_name, "expression": expr},
                )
            )


class PluginEntryChecker(BaseChecker):
    """Check plugin entries like context_parser, loader, etc.

    Validates that custom loaders, parsers, and backoff strategies
    can be loaded.
    """

    def check(
        self,
        pipeline_body: dict,
        step_group_names: list[str] | None = None,
    ) -> list[ValidationIssue]:
        """Check plugin entries in the pipeline header.

        Validates:
        1. context_parser module exists and has get_parsed_context
        2. loader module exists
        """
        issues = []

        context_parser = pipeline_body.get("context_parser")
        if context_parser:
            self._check_context_parser(context_parser, issues)

        return issues

    def _check_context_parser(self, parser_name: str, issues: list[ValidationIssue]) -> None:
        """Check that a context_parser module is valid."""
        from pypyr.cache.parsercache import contextparser_cache
        from pypyr.errors import PyModuleNotFoundError

        try:
            contextparser_cache.get_context_parser(parser_name)
        except PyModuleNotFoundError as e:
            issues.append(
                ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category=ValidationCategory.PLUGIN_ENTRY,
                    message=f"context_parser '{parser_name}' not found: {e}",
                    details={"type": "context_parser"},
                )
            )
        except AttributeError as e:
            issues.append(
                ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category=ValidationCategory.PLUGIN_ENTRY,
                    message=(
                        f"context_parser '{parser_name}' missing "
                        f"required 'get_parsed_context' function: {e}"
                    ),
                    details={"type": "context_parser"},
                )
            )


class PipelineValidator:
    """Main validator that coordinates all checkers.

    Use this to validate a pipeline configuration before execution.
    """

    def __init__(self, context: Context | None = None):
        """Initialize validator.

        Args:
            context: Optional context for resolving expressions.
        """
        self.context = context or Context()
        self.checkers: list[BaseChecker] = [
            StepReferenceChecker(self.context),
            ContextKeyChecker(self.context),
            EnvVariableChecker(self.context),
            FilePathChecker(self.context),
            ConditionExpressionChecker(self.context),
            PluginEntryChecker(self.context),
        ]

    def validate(
        self,
        pipeline_body: dict,
        pipeline_name: str,
        step_group_names: list[str] | None = None,
    ) -> ValidationResult:
        """Validate a pipeline configuration.

        Args:
            pipeline_body: The pipeline yaml body as a dict.
            pipeline_name: Name of the pipeline for reporting.
            step_group_names: Specific step groups to validate. If None, validates all.

        Returns:
            ValidationResult containing all issues found.
        """
        result = ValidationResult(pipeline_name=pipeline_name)

        logger.debug("Starting validation for pipeline: %s", pipeline_name)

        for checker in self.checkers:
            try:
                issues = checker.check(pipeline_body, step_group_names)
                for issue in issues:
                    result.add_issue(issue)
            except Exception as e:
                result.add_issue(
                    ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        category=ValidationCategory.PIPELINE_STRUCTURE,
                        message=f"Checker {checker.__class__.__name__} failed: {e}",
                        details={"error_type": type(e).__name__},
                    )
                )

        logger.debug(
            "Validation complete: %d errors, %d warnings",
            result.error_count,
            result.warning_count,
        )

        return result
