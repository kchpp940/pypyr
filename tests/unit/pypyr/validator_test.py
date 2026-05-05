"""Unit tests for pypyr.validator module."""
from unittest.mock import MagicMock, patch

import pytest

from pypyr.context import Context
from pypyr.validator import (
    BaseChecker,
    ConditionExpressionChecker,
    ContextKeyChecker,
    EnvVariableChecker,
    FilePathChecker,
    PluginEntryChecker,
    PipelineValidator,
    StepReferenceChecker,
    ValidationCategory,
    ValidationIssue,
    ValidationResult,
    ValidationSeverity,
)


class TestValidationSeverity:
    """Test ValidationSeverity enum."""

    def test_values(self):
        """Test enum values."""
        assert ValidationSeverity.ERROR.value == "error"
        assert ValidationSeverity.WARNING.value == "warning"
        assert ValidationSeverity.INFO.value == "info"


class TestValidationCategory:
    """Test ValidationCategory enum."""

    def test_values(self):
        """Test enum values."""
        assert ValidationCategory.STEP_REFERENCE.value == "step_reference"
        assert ValidationCategory.CONTEXT_KEY.value == "context_key"
        assert ValidationCategory.ENV_VARIABLE.value == "env_variable"
        assert ValidationCategory.FILE_PATH.value == "file_path"
        assert ValidationCategory.PLUGIN_ENTRY.value == "plugin_entry"
        assert ValidationCategory.CONDITION_EXPRESSION.value == "condition_expression"
        assert ValidationCategory.PIPELINE_STRUCTURE.value == "pipeline_structure"


class TestValidationIssue:
    """Test ValidationIssue dataclass."""

    def test_to_dict(self):
        """Test to_dict method."""
        issue = ValidationIssue(
            severity=ValidationSeverity.ERROR,
            category=ValidationCategory.STEP_REFERENCE,
            message="Test error",
            line=10,
            col=5,
            step_name="test.step",
            details={"extra": "info"},
        )

        result = issue.to_dict()

        assert result["severity"] == "error"
        assert result["category"] == "step_reference"
        assert result["message"] == "Test error"
        assert result["line"] == 10
        assert result["col"] == 5
        assert result["step_name"] == "test.step"
        assert result["details"] == {"extra": "info"}

    def test_to_dict_with_none_values(self):
        """Test to_dict with None values."""
        issue = ValidationIssue(
            severity=ValidationSeverity.WARNING,
            category=ValidationCategory.CONTEXT_KEY,
            message="Test warning",
        )

        result = issue.to_dict()

        assert result["severity"] == "warning"
        assert result["line"] is None
        assert result["col"] is None
        assert result["step_name"] is None
        assert result["details"] == {}


class TestValidationResult:
    """Test ValidationResult dataclass."""

    def test_empty_result(self):
        """Test empty result properties."""
        result = ValidationResult(pipeline_name="test")

        assert result.pipeline_name == "test"
        assert result.issues == []
        assert result.has_errors is False
        assert result.has_warnings is False
        assert result.error_count == 0
        assert result.warning_count == 0
        assert result.info_count == 0

    def test_add_issue(self):
        """Test adding issues."""
        result = ValidationResult(pipeline_name="test")
        issue = ValidationIssue(
            severity=ValidationSeverity.ERROR,
            category=ValidationCategory.STEP_REFERENCE,
            message="Test error",
        )

        result.add_issue(issue)

        assert len(result.issues) == 1
        assert result.has_errors is True
        assert result.error_count == 1

    def test_mixed_issues(self):
        """Test with mixed severity issues."""
        result = ValidationResult(pipeline_name="test")

        result.add_issue(
            ValidationIssue(
                severity=ValidationSeverity.ERROR,
                category=ValidationCategory.STEP_REFERENCE,
                message="Error 1",
            )
        )
        result.add_issue(
            ValidationIssue(
                severity=ValidationSeverity.ERROR,
                category=ValidationCategory.CONDITION_EXPRESSION,
                message="Error 2",
            )
        )
        result.add_issue(
            ValidationIssue(
                severity=ValidationSeverity.WARNING,
                category=ValidationCategory.CONTEXT_KEY,
                message="Warning 1",
            )
        )
        result.add_issue(
            ValidationIssue(
                severity=ValidationSeverity.INFO,
                category=ValidationCategory.PIPELINE_STRUCTURE,
                message="Info 1",
            )
        )

        assert result.error_count == 2
        assert result.warning_count == 1
        assert result.info_count == 1
        assert result.has_errors is True
        assert result.has_warnings is True

    def test_get_summary_empty(self):
        """Test get_summary for empty result."""
        result = ValidationResult(pipeline_name="test")
        summary = result.get_summary()

        assert "test" in summary
        assert "No issues found" in summary

    def test_get_summary_with_issues(self):
        """Test get_summary with issues."""
        result = ValidationResult(pipeline_name="test")
        result.add_issue(
            ValidationIssue(
                severity=ValidationSeverity.ERROR,
                category=ValidationCategory.STEP_REFERENCE,
                message="Test error",
                line=10,
                col=5,
                step_name="test.step",
            )
        )
        result.add_issue(
            ValidationIssue(
                severity=ValidationSeverity.WARNING,
                category=ValidationCategory.CONTEXT_KEY,
                message="Test warning",
            )
        )

        summary = result.get_summary()

        assert "test" in summary
        assert "Errors:" in summary
        assert "Warnings:" in summary
        assert "Test error" in summary
        assert "Test warning" in summary
        assert "test.step" in summary
        assert "line 10" in summary
        assert "col 5" in summary

    def test_to_json(self):
        """Test to_json method."""
        result = ValidationResult(pipeline_name="test")
        result.add_issue(
            ValidationIssue(
                severity=ValidationSeverity.ERROR,
                category=ValidationCategory.STEP_REFERENCE,
                message="Test error",
                details={"key": "value"},
            )
        )

        json_str = result.to_json()
        import json

        data = json.loads(json_str)

        assert data["pipeline_name"] == "test"
        assert data["summary"]["total_issues"] == 1
        assert data["summary"]["errors"] == 1
        assert data["summary"]["has_errors"] is True
        assert len(data["issues"]) == 1
        assert data["issues"][0]["message"] == "Test error"


class TestBaseChecker:
    """Test BaseChecker class."""

    def test_abstract_class(self):
        """Test that BaseChecker is abstract."""
        with pytest.raises(TypeError):
            BaseChecker()

    def test_get_all_steps_with_lists_only(self):
        """Test _get_all_steps only processes list values."""

        class TestChecker(BaseChecker):
            def check(self, pipeline_body, step_group_names=None):
                return self._get_all_steps(pipeline_body, step_group_names)

        pipeline = {
            "steps": [{"name": "step1"}, "step2"],
            "on_success": [{"name": "step3"}],
            "context_parser": "pypyr.parser.string",
            "vars": {"key": "value"},
        }

        checker = TestChecker()
        steps = checker.check(pipeline)

        assert len(steps) == 3
        group_names = {s[0] for s in steps}
        assert group_names == {"steps", "on_success"}

    def test_get_all_steps_with_specific_groups(self):
        """Test _get_all_steps with specific groups."""

        class TestChecker(BaseChecker):
            def check(self, pipeline_body, step_group_names=None):
                return self._get_all_steps(pipeline_body, step_group_names)

        pipeline = {
            "steps": [{"name": "step1"}, "step2"],
            "on_success": [{"name": "step3"}],
            "on_failure": [{"name": "step4"}],
        }

        checker = TestChecker()
        steps = checker.check(pipeline, step_group_names=["steps", "on_failure"])

        assert len(steps) == 3
        group_names = {s[0] for s in steps}
        assert group_names == {"steps", "on_failure"}
        assert "on_success" not in group_names


class TestStepReferenceChecker:
    """Test StepReferenceChecker class."""

    def test_check_valid_step(self):
        """Test with valid step reference."""
        checker = StepReferenceChecker()
        pipeline = {
            "steps": [
                {"name": "pypyr.steps.echo"},
                "pypyr.steps.set",
            ]
        }

        issues = checker.check(pipeline)

        assert len(issues) == 0

    def test_check_invalid_step_module(self):
        """Test with invalid step module."""
        checker = StepReferenceChecker()
        pipeline = {
            "steps": [
                {"name": "nonexistent.module.that.does.not.exist"},
            ]
        }

        issues = checker.check(pipeline)

        assert len(issues) == 1
        assert issues[0].severity == ValidationSeverity.ERROR
        assert issues[0].category == ValidationCategory.STEP_REFERENCE
        assert "nonexistent" in issues[0].message

    def test_check_step_without_name(self):
        """Test with step missing name."""
        checker = StepReferenceChecker()
        pipeline = {
            "steps": [
                {"in": {"key": "value"}},
            ]
        }

        issues = checker.check(pipeline)

        assert len(issues) == 1
        assert issues[0].severity == ValidationSeverity.ERROR
        assert issues[0].category == ValidationCategory.STEP_REFERENCE
        assert "name" in issues[0].message.lower()


class TestContextKeyChecker:
    """Test ContextKeyChecker class."""

    def test_check_formatting_references(self):
        """Test detection of formatting references."""
        checker = ContextKeyChecker()
        pipeline = {
            "steps": [
                {
                    "name": "pypyr.steps.echo",
                    "in": {"echoMe": "Hello {name}"},
                },
            ]
        }

        issues = checker.check(pipeline)

        assert len(issues) >= 1
        undefined_keys = {i.message.split("'")[1] for i in issues if "may be undefined" in i.message}
        assert "name" in undefined_keys

    def test_extract_first_identifier_simple(self):
        """Test extracting first identifier from simple key."""
        checker = ContextKeyChecker()
        assert checker._extract_first_identifier("key") == "key"
        assert checker._extract_first_identifier("my_key") == "my_key"
        assert checker._extract_first_identifier("_private") == "_private"

    def test_extract_first_identifier_with_attr(self):
        """Test extracting first identifier from attribute access."""
        checker = ContextKeyChecker()
        assert checker._extract_first_identifier("user.name") == "user"
        assert checker._extract_first_identifier("config.settings.value") == "config"

    def test_extract_first_identifier_with_index(self):
        """Test extracting first identifier from index access."""
        checker = ContextKeyChecker()
        assert checker._extract_first_identifier("env['HOME']") == "env"
        assert checker._extract_first_identifier("items[0]") == "items"
        assert checker._extract_first_identifier("list['key']") == "list"

    def test_extract_first_identifier_complex(self):
        """Test extracting first identifier from complex expressions."""
        checker = ContextKeyChecker()
        assert checker._extract_first_identifier("user.addresses[0].city") == "user"
        assert checker._extract_first_identifier("env['PATH'].split(':')") == "env"

    def test_complex_formatting_references(self):
        """Test complex formatting references like {env['HOME']}."""
        checker = ContextKeyChecker()
        pipeline = {
            "steps": [
                {
                    "name": "pypyr.steps.echo",
                    "in": {
                        "echoMe": "Home: {env['HOME']}, User: {user.name}",
                    },
                },
            ]
        }

        issues = checker.check(pipeline)

        undefined_keys = {i.message.split("'")[1] for i in issues if "may be undefined" in i.message}
        assert "env" in undefined_keys
        assert "user" in undefined_keys
        assert "env['HOME']" not in undefined_keys
        assert "user.name" not in undefined_keys

    def test_format_spec_and_conversion(self):
        """Test formatting with format spec and conversion."""
        checker = ContextKeyChecker()
        pipeline = {
            "steps": [
                {
                    "name": "pypyr.steps.echo",
                    "in": {
                        "echoMe": "Value: {number:02d}, {text!s}",
                    },
                },
            ]
        }

        issues = checker.check(pipeline)

        undefined_keys = {i.message.split("'")[1] for i in issues if "may be undefined" in i.message}
        assert "number" in undefined_keys
        assert "text" in undefined_keys

    def test_key_tracking_limitation(self):
        """Test that ContextKeyChecker has limitations tracking step-specific writes.

        ContextKeyChecker does generic analysis - it doesn't understand the
        specific semantics of each step like pypyr.steps.set. This is an
        expected limitation, not a bug.
        """
        checker = ContextKeyChecker()
        pipeline = {
            "steps": [
                {
                    "name": "pypyr.steps.set",
                    "in": {"set": {"greeting": "Hello"}},
                },
                {
                    "name": "pypyr.steps.echo",
                    "in": {"echoMe": "{greeting} World"},
                },
            ]
        }

        issues = checker.check(pipeline)

        undefined_keys = {i.message.split("'")[1] for i in issues if "may be undefined" in i.message}
        assert "greeting" in undefined_keys


class TestConditionExpressionChecker:
    """Test ConditionExpressionChecker class."""

    def test_check_valid_py_expression(self):
        """Test with valid Python expression."""
        checker = ConditionExpressionChecker()
        from pypyr.dsl import PyString

        pipeline = {
            "steps": [
                {
                    "name": "pypyr.steps.echo",
                    "run": PyString("True"),
                    "in": {"echoMe": "test"},
                }
            ]
        }

        issues = checker.check(pipeline)

        assert len(issues) == 0

    def test_check_invalid_py_expression(self):
        """Test with invalid Python expression."""
        checker = ConditionExpressionChecker()
        from pypyr.dsl import PyString

        pipeline = {
            "steps": [
                {
                    "name": "pypyr.steps.echo",
                    "run": PyString("syntax error here!"),
                    "in": {"echoMe": "test"},
                }
            ]
        }

        issues = checker.check(pipeline)

        assert len(issues) > 0
        for issue in issues:
            assert issue.severity == ValidationSeverity.ERROR
            assert issue.category == ValidationCategory.CONDITION_EXPRESSION


class TestFilePathChecker:
    """Test FilePathChecker class."""

    def test_check_nonexistent_path(self):
        """Test with nonexistent file path."""
        checker = FilePathChecker()
        pipeline = {
            "steps": [
                {
                    "name": "pypyr.steps.fileread",
                    "in": {"path": "/nonexistent/path/that/should/not/exist.txt"},
                }
            ]
        }

        issues = checker.check(pipeline)

        assert len(issues) == 1
        assert issues[0].severity == ValidationSeverity.WARNING
        assert issues[0].category == ValidationCategory.FILE_PATH
        assert "nonexistent" in issues[0].message

    def test_check_path_with_formatting(self):
        """Test with path containing formatting (should be skipped)."""
        checker = FilePathChecker()
        pipeline = {
            "steps": [
                {
                    "name": "pypyr.steps.fileread",
                    "in": {"path": "{config_dir}/file.txt"},
                }
            ]
        }

        issues = checker.check(pipeline)

        assert len(issues) == 0


class TestPluginEntryChecker:
    """Test PluginEntryChecker class."""

    def test_check_valid_context_parser(self):
        """Test with valid context_parser."""
        checker = PluginEntryChecker()
        pipeline = {
            "context_parser": "pypyr.parser.string",
            "steps": [],
        }

        issues = checker.check(pipeline)

        assert len(issues) == 0

    def test_check_invalid_context_parser(self):
        """Test with invalid context_parser."""
        checker = PluginEntryChecker()
        pipeline = {
            "context_parser": "nonexistent.parser.module",
            "steps": [],
        }

        issues = checker.check(pipeline)

        assert len(issues) == 1
        assert issues[0].severity == ValidationSeverity.ERROR
        assert issues[0].category == ValidationCategory.PLUGIN_ENTRY


class TestEnvVariableChecker:
    """Test EnvVariableChecker class."""

    @patch.dict("os.environ", {"EXISTING_VAR": "value"}, clear=True)
    def test_check_nonexistent_env_var(self):
        """Test with nonexistent environment variable."""
        checker = EnvVariableChecker()
        pipeline = {
            "steps": [
                {
                    "name": "pypyr.steps.echo",
                    "in": {
                        "echoMe": "Value: {env['NONEXISTENT_VAR']}",
                    },
                }
            ]
        }

        issues = checker.check(pipeline)

        assert len(issues) == 1
        assert issues[0].severity == ValidationSeverity.WARNING
        assert issues[0].category == ValidationCategory.ENV_VARIABLE
        assert "NONEXISTENT_VAR" in issues[0].message

    @patch.dict("os.environ", {"MY_VAR": "value"}, clear=True)
    def test_check_existing_env_var(self):
        """Test with existing environment variable."""
        checker = EnvVariableChecker()
        pipeline = {
            "steps": [
                {
                    "name": "pypyr.steps.echo",
                    "in": {
                        "echoMe": "Value: {env['MY_VAR']}",
                    },
                }
            ]
        }

        issues = checker.check(pipeline)

        assert len(issues) == 0


class TestPipelineValidator:
    """Test PipelineValidator class."""

    def test_validate_empty_pipeline(self):
        """Test validating empty pipeline."""
        validator = PipelineValidator()
        pipeline = {"steps": []}

        result = validator.validate(pipeline, "test")

        assert result.pipeline_name == "test"
        assert len(result.issues) == 0

    def test_validate_with_issues(self):
        """Test validating pipeline with issues."""
        validator = PipelineValidator()
        from pypyr.dsl import PyString

        pipeline = {
            "steps": [
                {"name": "nonexistent.module"},
                {
                    "name": "pypyr.steps.echo",
                    "run": PyString("invalid syntax!"),
                    "in": {"echoMe": "test"},
                },
            ]
        }

        result = validator.validate(pipeline, "test")

        assert result.has_errors is True
        assert result.error_count >= 2


class TestValidationResultJsonOutput:
    """Test JSON output structure of ValidationResult."""

    def test_json_output_structure(self):
        """Test that JSON output has correct structure."""
        import json

        result = ValidationResult(pipeline_name="test-pipeline")
        result.add_issue(
            ValidationIssue(
                severity=ValidationSeverity.ERROR,
                category=ValidationCategory.STEP_REFERENCE,
                message="Step module not found",
                line=10,
                col=5,
                step_name="nonexistent.step",
                details={"step_group": "steps", "extra": "info"},
            )
        )
        result.add_issue(
            ValidationIssue(
                severity=ValidationSeverity.WARNING,
                category=ValidationCategory.CONTEXT_KEY,
                message="Context key may be undefined",
            )
        )

        json_str = result.to_json()
        data = json.loads(json_str)

        assert data["pipeline_name"] == "test-pipeline"

        assert "summary" in data
        assert data["summary"]["total_issues"] == 2
        assert data["summary"]["errors"] == 1
        assert data["summary"]["warnings"] == 1
        assert data["summary"]["info"] == 0
        assert data["summary"]["has_errors"] is True

        assert "issues" in data
        assert len(data["issues"]) == 2

        error_issue = data["issues"][0]
        assert error_issue["severity"] == "error"
        assert error_issue["category"] == "step_reference"
        assert error_issue["message"] == "Step module not found"
        assert error_issue["line"] == 10
        assert error_issue["col"] == 5
        assert error_issue["step_name"] == "nonexistent.step"
        assert error_issue["details"]["step_group"] == "steps"
        assert error_issue["details"]["extra"] == "info"

        warn_issue = data["issues"][1]
        assert warn_issue["severity"] == "warning"
        assert warn_issue["line"] is None
        assert warn_issue["col"] is None
        assert warn_issue["step_name"] is None

    def test_json_output_empty_result(self):
        """Test JSON output for empty result."""
        import json

        result = ValidationResult(pipeline_name="empty-pipeline")
        json_str = result.to_json()
        data = json.loads(json_str)

        assert data["pipeline_name"] == "empty-pipeline"
        assert data["summary"]["total_issues"] == 0
        assert data["summary"]["has_errors"] is False
        assert data["issues"] == []


class TestConditionExpressionCheckerExtended:
    """Extended tests for ConditionExpressionChecker."""

    def test_check_skip_expression(self):
        """Test checking 'skip' condition expressions."""
        checker = ConditionExpressionChecker()
        from pypyr.dsl import PyString

        pipeline = {
            "steps": [
                {
                    "name": "pypyr.steps.echo",
                    "skip": PyString("syntax error ]] here"),
                    "in": {"echoMe": "test"},
                }
            ]
        }

        issues = checker.check(pipeline)

        assert len(issues) >= 1
        for issue in issues:
            assert issue.severity == ValidationSeverity.ERROR
            assert issue.category == ValidationCategory.CONDITION_EXPRESSION

    def test_check_swallow_expression(self):
        """Test checking 'swallow' condition expressions."""
        checker = ConditionExpressionChecker()
        from pypyr.dsl import PyString

        pipeline = {
            "steps": [
                {
                    "name": "pypyr.steps.pype",
                    "swallow": PyString("invalid ]] syntax"),
                    "in": {"pype": {"name": "child"}},
                }
            ]
        }

        issues = checker.check(pipeline)

        assert len(issues) >= 1

    def test_valid_complex_expression(self):
        """Test valid complex Python expressions."""
        checker = ConditionExpressionChecker()
        from pypyr.dsl import PyString

        pipeline = {
            "steps": [
                {
                    "name": "pypyr.steps.echo",
                    "run": PyString("x > 5 and y in ['a', 'b']"),
                    "in": {"echoMe": "test"},
                }
            ]
        }

        issues = checker.check(pipeline)

        assert len(issues) == 0


class TestBaseCheckerExtended:
    """Extended tests for BaseChecker step group detection."""

    def test_ignore_non_list_keys(self):
        """Test that non-list keys are not treated as step groups."""

        class TestChecker(BaseChecker):
            def check(self, pipeline_body, step_group_names=None):
                return self._get_all_steps(pipeline_body, step_group_names)

        pipeline = {
            "context_parser": "pypyr.parser.string",
            "vars": {"key": "value", "nested": {"a": 1}},
            "common": {"anchor": "value"},
            "steps": [{"name": "pypyr.steps.echo"}],
            "on_success": [{"name": "pypyr.steps.echo"}],
        }

        checker = TestChecker()
        steps = checker.check(pipeline)

        assert len(steps) == 2
        group_names = {s[0] for s in steps}
        assert group_names == {"steps", "on_success"}
        assert "context_parser" not in group_names
        assert "vars" not in group_names
        assert "common" not in group_names

    def test_custom_step_groups(self):
        """Test that custom step groups (lists) are included."""

        class TestChecker(BaseChecker):
            def check(self, pipeline_body, step_group_names=None):
                return self._get_all_steps(pipeline_body, step_group_names)

        pipeline = {
            "steps": [{"name": "pypyr.steps.echo"}],
            "my_custom_group": [{"name": "pypyr.steps.set"}],
            "another_group": [{"name": "pypyr.steps.debug"}],
        }

        checker = TestChecker()
        steps = checker.check(pipeline)

        assert len(steps) == 3
        group_names = {s[0] for s in steps}
        assert group_names == {"steps", "my_custom_group", "another_group"}
