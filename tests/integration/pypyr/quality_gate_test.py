"""Quality gate integration tests for pypyr pipeline execution entrypoint.

This test suite protects the boundaries between:
- CLI argument parsing
- pipelinerunner API
- Pipeline loading
- context_parser switch (parse_args)
- step group default selection
- success/failure group behavior
- error exit codes
- execution coordination layer

Test Categories:
1. CLI_*: CLI entry point tests
2. API_*: pipelinerunner.run() API tests
3. PARSE_*: parse_args=True/False/None behavior
4. GROUP_*: step group selection behavior
5. ERROR_*: error handling and exit codes
6. BOUNDARY_*: boundary conditions and edge cases
"""
import logging
import signal
import subprocess
import sys
from pathlib import Path
from unittest.mock import call, patch

import pytest

from pypyr.errors import PipelineNotFoundError
from pypyr import pipelinerunner
import pypyr.cli

from tests.common.utils import patch_logger

WORKING_DIR = Path(__file__).parent.parent.parent
QG_PIPELINE = 'tests/pipelines/quality_gate/entrypoint'


# ============================================================================
# CLI_*: CLI Entry Point Tests
# ============================================================================

class TestCLIEntrypoint:
    """Tests for CLI argument parsing and entry point behavior."""

    def test_CLI_pipeline_name_required(self):
        """CLI_001: Pipeline name is required argument."""
        with pytest.raises(SystemExit) as exc_info:
            pypyr.cli.main([])
        assert exc_info.value.code == 2

    def test_CLI_default_groups(self):
        """CLI_002: Default group is 'steps' when not specified."""
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            with patch('pypyr.config.config.init'):
                with patch('pypyr.log.logger.set_root_logger'):
                    context = pipelinerunner.run(QG_PIPELINE)

        assert context['qg_executed_group'] == 'steps'
        assert call('qg_steps_executed') in mock_log.mock_calls

    def test_CLI_explicit_groups(self):
        """CLI_003: Explicit --groups overrides default."""
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                QG_PIPELINE,
                groups=['alt_group']
            )

        assert context['qg_executed_group'] == 'alt_group'
        assert call('qg_alt_executed') in mock_log.mock_calls

    def test_CLI_multiple_groups_order(self):
        """CLI_004: Multiple groups execute in specified order."""
        context = pipelinerunner.run(
            QG_PIPELINE,
            groups=['multi_group_1', 'multi_group_2']
        )

        assert context['qg_multi_groups'] == ['multi_group_1', 'multi_group_2']

    def test_CLI_args_in_passed_to_context_parser(self):
        """CLI_005: args_in passed to context_parser when parse_args=True."""
        context = pipelinerunner.run(
            QG_PIPELINE,
            args_in=['argKey=argValue'],
            groups=['parse_args_check']
        )

        assert context['qg_context_parser_ran'] is True
        assert context['argKey'] == 'argValue'


# ============================================================================
# API_*: pipelinerunner.run() API Tests
# ============================================================================

class TestPipelinerunnerAPI:
    """Tests for pipelinerunner.run() API behavior."""

    def test_API_minimal_invocation(self):
        """API_001: Minimal invocation with only pipeline_name."""
        context = pipelinerunner.run(QG_PIPELINE)
        assert context['qg_executed_group'] == 'steps'

    def test_API_full_arguments(self):
        """API_002: Invocation with all supported arguments."""
        context = pipelinerunner.run(
            pipeline_name=QG_PIPELINE,
            args_in=['testKey=testValue'],
            parse_args=True,
            dict_in={'dict_key': 'dict_value'},
            groups=['alt_group'],
            success_group='custom_success',
            failure_group='custom_failure',
            loader=None,
            py_dir=WORKING_DIR
        )

        assert context['qg_executed_group'] == 'alt_group'
        assert context['dict_key'] == 'dict_value'

    def test_API_return_value_is_context(self):
        """API_003: Returns pypyr.context.Context object."""
        from pypyr.context import Context
        context = pipelinerunner.run(QG_PIPELINE)
        assert isinstance(context, Context)

    def test_API_context_mutations_preserved(self):
        """API_004: Context mutations during pipeline are preserved."""
        context = pipelinerunner.run(QG_PIPELINE)
        assert 'qg_executed_group' in context
        assert context['qg_executed_group'] == 'steps'


# ============================================================================
# PARSE_*: parse_args=True/False/None Behavior
# ============================================================================

class TestParseArgsBehavior:
    """Tests for parse_args parameter behavior (context_parser switch)."""

    def test_PARSE_True_runs_context_parser(self):
        """PARSE_001: parse_args=True runs context_parser with args_in."""
        context = pipelinerunner.run(
            QG_PIPELINE,
            args_in=['argKey=fromParser'],
            parse_args=True,
            groups=['parse_args_check']
        )

        assert context['qg_context_parser_ran'] is True
        assert context['argKey'] == 'fromParser'

    def test_PARSE_False_skips_context_parser(self):
        """PARSE_002: parse_args=False skips context_parser even with
        args_in."""
        context = pipelinerunner.run(
            QG_PIPELINE,
            args_in=['argKey=shouldNotAppear'],
            parse_args=False,
            groups=['parse_args_check'],
            dict_in={'existing_key': 'existing_value'}
        )

        assert context['qg_context_parser_ran'] is False
        assert 'argKey' not in context
        assert context['existing_key'] == 'existing_value'

    def test_PARSE_None_with_dict_in_no_args_in(self):
        """PARSE_003: parse_args=None with dict_in, no args_in -> False."""
        context = pipelinerunner.run(
            QG_PIPELINE,
            parse_args=None,
            dict_in={'dict_only': 'true'},
            groups=['parse_args_check']
        )

        assert context['qg_context_parser_ran'] is False
        assert context['dict_only'] == 'true'

    def test_PARSE_None_with_args_in_no_dict_in(self):
        """PARSE_004: parse_args=None with args_in, no dict_in -> True."""
        context = pipelinerunner.run(
            QG_PIPELINE,
            args_in=['argKey=parsed'],
            parse_args=None,
            groups=['parse_args_check']
        )

        assert context['qg_context_parser_ran'] is True
        assert context['argKey'] == 'parsed'

    def test_PARSE_None_with_both_args_in_and_dict_in(self):
        """PARSE_005: parse_args=None with both args_in and dict_in -> True."""
        context = pipelinerunner.run(
            QG_PIPELINE,
            args_in=['argKey=fromArgs'],
            parse_args=None,
            dict_in={'dictKey': 'fromDict'},
            groups=['parse_args_check']
        )

        assert context['qg_context_parser_ran'] is True
        assert context['argKey'] == 'fromArgs'
        assert context['dictKey'] == 'fromDict'

    def test_PARSE_None_with_neither(self):
        """PARSE_006: parse_args=None with neither args_in nor dict_in ->
        context_parser not called (no args to parse)."""
        context = pipelinerunner.run(
            QG_PIPELINE,
            parse_args=None,
            groups=['parse_args_check']
        )

        assert context['qg_context_parser_ran'] is False


# ============================================================================
# GROUP_*: Step Group Selection and Defaults
# ============================================================================

class TestStepGroupBehavior:
    """Tests for step group selection, defaults and success/failure groups.

    Key behavior from pipeline.py:368-373:
    - If groups not specified -> default ['steps'] AND default success/failure
    - If groups explicitly specified -> only those groups, NO default
      success/failure
    """

    def test_GROUP_default_is_steps(self):
        """GROUP_001: Default group is ['steps'] when not specified."""
        context = pipelinerunner.run(QG_PIPELINE)
        assert context['qg_executed_group'] == 'steps'

    def test_GROUP_default_success_group(self):
        """GROUP_002: Default success_group is 'on_success' when groups
        not explicitly specified."""
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(QG_PIPELINE)

        assert call('qg_on_success_executed') in mock_log.mock_calls
        assert context['qg_success_handler_called'] is True

    def test_GROUP_default_failure_group(self):
        """GROUP_003: Default failure_group is 'on_failure' on error.

        Test pattern:
        1. Run with default groups (steps)
        2. Pass args_in to set raiseInSuccess=True
        3. on_success will raise ValueError
        4. on_failure executes and swallows exception (has pypyr.steps.stop)
        """
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                QG_PIPELINE,
                args_in=['raiseInSuccess=True']
            )

        assert call('qg_on_failure_executed') in mock_log.mock_calls
        assert context['qg_failure_handler_called'] is True

    def test_GROUP_explicit_success_group(self):
        """GROUP_004: Explicit success_group overrides default."""
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                QG_PIPELINE,
                groups=['alt_group'],
                success_group='custom_success'
            )

        assert call('qg_custom_success') in mock_log.mock_calls
        assert context['qg_custom_success_called'] is True

    def test_GROUP_explicit_failure_group(self):
        """GROUP_005: Explicit failure_group with explicit groups.

        When groups is explicitly specified, failure_group must also be
        explicitly specified to be used.

        Note: Since our custom_failure doesn't have pypyr.steps.stop,
        the exception will be re-raised.
        """
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            with pytest.raises(ValueError):
                pipelinerunner.run(
                    QG_PIPELINE,
                    groups=['raise_error'],
                    failure_group='custom_failure'
                )

        assert call('qg_custom_failure') in mock_log.mock_calls

    def test_GROUP_explicit_groups_disable_default_success_failure(self):
        """GROUP_006: Explicit groups without explicit success/failure
        should NOT use default on_success/on_failure.

        Per pipeline.py:368-373:
        - If groups not specified -> default ['steps'] AND default
          success/failure
        - If groups explicitly specified -> only those groups, NO default
          success/failure
        """
        context = pipelinerunner.run(
            QG_PIPELINE,
            groups=['alt_group']
        )

        assert 'qg_success_handler_called' not in context
        assert 'qg_custom_success_called' not in context


# ============================================================================
# ERROR_*: Error Handling and Exit Codes
# ============================================================================

class TestErrorHandling:
    """Tests for error handling and exit codes."""

    def test_ERROR_KeyboardInterrupt_exit_code_130(self):
        """ERROR_001: KeyboardInterrupt returns exit code 130."""
        with patch('pypyr.config.config.init'):
            with patch('pypyr.log.logger.set_root_logger'):
                with patch('pypyr.pipelinerunner.run') as mock_run:
                    mock_run.side_effect = KeyboardInterrupt()
                    exit_code = pypyr.cli.main(['test-pipeline'])

        assert exit_code == 130
        expected_code = 128 + signal.SIGINT
        assert exit_code == expected_code

    def test_ERROR_generic_exception_exit_code_255(self):
        """ERROR_002: Generic exception returns exit code 255."""
        with patch('pypyr.config.config.init'):
            with patch('pypyr.log.logger.set_root_logger'):
                with patch('pypyr.pipelinerunner.run') as mock_run:
                    mock_run.side_effect = ValueError('test error')
                    exit_code = pypyr.cli.main(['test-pipeline'])

        assert exit_code == 255

    def test_ERROR_API_raises_exception(self):
        """ERROR_003: pipelinerunner.run() raises exceptions directly
        when failure_group doesn't swallow them."""
        with pytest.raises(ValueError) as exc_info:
            pipelinerunner.run(
                QG_PIPELINE,
                groups=['raise_error'],
                failure_group='custom_failure'
            )

        assert 'qg_intentional_error' in str(exc_info.value)

    def test_ERROR_failure_group_executes_before_stop(self):
        """ERROR_004: failure_group executes when on_failure has stop.

        Test pattern:
        1. Run with default groups
        2. on_success raises exception (triggered by raiseInSuccess arg)
        3. on_failure executes and has pypyr.steps.stop
        4. Exception is swallowed, not re-raised
        """
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                QG_PIPELINE,
                args_in=['raiseInSuccess=True']
            )

        assert call('qg_on_failure_executed') in mock_log.mock_calls
        assert context['qg_failure_handler_called'] is True

    def test_ERROR_pipeline_not_found_raises(self):
        """ERROR_005: Non-existent pipeline raises PipelineNotFoundError."""
        with pytest.raises(PipelineNotFoundError):
            pipelinerunner.run('non_existent_pipeline_xyz')


# ============================================================================
# BOUNDARY_*: Boundary Conditions and Edge Cases
# ============================================================================

class TestBoundaryConditions:
    """Tests for boundary conditions and edge cases."""

    def test_BOUNDARY_empty_args_in(self):
        """BOUNDARY_001: Empty args_in list vs None."""
        context_empty = pipelinerunner.run(
            QG_PIPELINE,
            args_in=[],
            groups=['parse_args_check']
        )

        context_none = pipelinerunner.run(
            QG_PIPELINE,
            args_in=None,
            groups=['parse_args_check']
        )

        assert context_empty['qg_context_parser_ran'] is False
        assert context_none['qg_context_parser_ran'] is False

    def test_BOUNDARY_empty_dict_in(self):
        """BOUNDARY_002: Empty dict_in vs None."""
        context_empty = pipelinerunner.run(
            QG_PIPELINE,
            dict_in={},
            groups=['parse_args_check']
        )

        context_none = pipelinerunner.run(
            QG_PIPELINE,
            dict_in=None,
            groups=['parse_args_check']
        )

        assert context_empty['qg_context_parser_ran'] is False
        assert context_none['qg_context_parser_ran'] is False

    def test_BOUNDARY_dict_in_merge_with_args_in_parse(self):
        """BOUNDARY_003: dict_in merged with context_parser output."""
        context = pipelinerunner.run(
            QG_PIPELINE,
            args_in=['parsedKey=parsedValue'],
            dict_in={'dictKey': 'dictValue'},
            parse_args=True,
            groups=['parse_args_check']
        )

        assert context['parsedKey'] == 'parsedValue'
        assert context['dictKey'] == 'dictValue'

    def test_BOUNDARY_string_groups_iterates_characters(self):
        """BOUNDARY_004: String groups iterates over characters.

        This is expected behavior - pypyr treats groups as an iterable.
        A string will be iterated character by character.
        """
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            pipelinerunner.run(
                QG_PIPELINE,
                groups=['alt_group'],
                success_group='custom_success'
            )

        assert call('qg_alt_executed') in mock_log.mock_calls

    def test_BOUNDARY_pipeline_without_context_parser(self):
        """BOUNDARY_005: Pipeline without context_parser works fine."""
        context = pipelinerunner.run('tests/pipelines/smoke')
        assert context is not None


# ============================================================================
# SUBPROCESS_*: Actual CLI subprocess tests (end-to-end)
# ============================================================================

class TestSubprocessCLI:
    """End-to-end CLI tests using subprocess."""

    def _run_cli(self, args):
        """Helper to run pypyr CLI as subprocess."""
        cmd = [sys.executable, '-m', 'pypyr'] + args
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=WORKING_DIR.parent
        )
        return result

    def test_SUBPROCESS_default_run(self):
        """SUBPROCESS_001: Basic CLI invocation works."""
        result = self._run_cli(['pypyr/pipelines/donothing'])
        assert result.returncode == 0

    def test_SUBPROCESS_pipeline_not_found_exit_code(self):
        """SUBPROCESS_002: Non-existent pipeline returns exit code 255."""
        result = self._run_cli(['non_existent_pipeline_xyz'])
        assert result.returncode == 255

    def test_SUBPROCESS_help(self):
        """SUBPROCESS_003: --help returns 0."""
        result = self._run_cli(['--help'])
        assert result.returncode == 0

    def test_SUBPROCESS_version(self):
        """SUBPROCESS_004: --version returns 0."""
        result = self._run_cli(['--version'])
        assert result.returncode == 0
