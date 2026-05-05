"""Integration tests for pipeline execution flow.

These tests verify the end-to-end execution flow from CLI entry point
through pipelinerunner.run() to actual pipeline execution, focusing on:
- Parameter passing from CLI to pipelinerunner.run()
- Pipeline._get_parse_input() behavior with args_in/dict_in/parse_args
- Default steps/on_success/on_failure execution order
- Explicit groups/success_group/failure_group override behavior
- context_parser execution
- KeyboardInterrupt and regular exception exit codes
"""
import logging
import signal
from pathlib import Path
from unittest.mock import call, patch

import pytest

from pypyr.cache.loadercache import loader_cache
from pypyr import pipelinerunner
import pypyr.cli

from tests.common.utils import patch_logger

working_dir_tests = Path.cwd().joinpath('tests')


@pytest.fixture(autouse=True)
def _pipeline_cache_reset():
    """Reset loader cache before and after each test."""
    loader_cache.clear()
    yield
    loader_cache.clear()


class TestParseInputBehavior:
    """Test Pipeline._get_parse_input() behavior in real execution.

    _get_parse_input() logic:
    - If parse_args explicitly set, always honor its value.
    - If dict_in specified, but no args_in: False
    - If dict_in specified, AND args_in too: True
    - If no dict_in specified, but args_in is: True
    - If no dict_in AND no args_in: True

    Note: main-all.yaml behavior:
    - If 'argList' not in context: echo 'argList not exist', then stopstepgroup
    - If 'argList' in context and not argList (empty list): echo 'argList==None'
    - If 'argList' in context and truthy (non-empty list): skip both echoes
    """

    def test_parse_input_with_args_in_only(self):
        """With only args_in, context_parser should execute.

        Expected: parse_input = True, context_parser runs.
        argList = ['A', 'B', 'C'] (non-empty), so no 'argList==None' echo.
        on_success runs because using default groups.
        """
        expected_notify_output = ['steps', 'on_success']
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                'tests/pipelines/api/main-all',
                args_in=['A', 'B', 'C']
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]
        assert context['argList'] == ['A', 'B', 'C']
        assert context['set_in_pipe'] == 456

    def test_parse_input_with_dict_in_only(self):
        """With only dict_in, context_parser should NOT execute.

        Expected: parse_input = False, context_parser does not run.
        argList comes from dict_in = ['X', 'Y', 'Z'] (non-empty).
        on_success runs because using default groups.
        """
        expected_notify_output = ['steps', 'on_success']
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                'tests/pipelines/api/main-all',
                dict_in={'argList': ['X', 'Y', 'Z']}
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]
        assert context['argList'] == ['X', 'Y', 'Z']
        assert context['set_in_pipe'] == 456

    def test_parse_input_with_both_args_in_and_dict_in(self):
        """With both args_in and dict_in, context_parser should execute.

        Expected: parse_input = True, context_parser runs.
        Parser result (argList from args_in) should be in context.
        """
        expected_notify_output = ['steps', 'on_success']
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                'tests/pipelines/api/main-all',
                args_in=['A', 'B', 'C'],
                dict_in={'other_key': 'value'}
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]
        assert context['argList'] == ['A', 'B', 'C']
        assert context['other_key'] == 'value'

    def test_parse_input_with_neither_args_in_nor_dict_in(self):
        """With neither args_in nor dict_in, context_parser should execute.

        Expected: parse_input = True, context_parser runs.
        argList should be empty list (from pypyr.parser.list with empty input).
        Empty list is falsy, so 'argList==None' is echoed.
        """
        expected_notify_output = ['steps', 'argList==None', 'on_success']
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                'tests/pipelines/api/main-all'
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]
        assert context['argList'] == []

    def test_parse_input_explicit_parse_args_true_with_dict_in(self):
        """Explicit parse_args=True should override default behavior.

        Even with only dict_in (no args_in), if parse_args=True explicitly,
        context_parser should execute.
        Parser result (empty list) will be used (not dict_in's argList).
        Empty list is falsy, so 'argList==None' is echoed.
        """
        expected_notify_output = ['steps', 'argList==None', 'on_success']
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                'tests/pipelines/api/main-all',
                parse_args=True,
                dict_in={'argList': ['X', 'Y', 'Z']}
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]
        assert context['argList'] == []
        assert context['set_in_pipe'] == 456

    def test_parse_input_explicit_parse_args_false_with_args_in(self):
        """Explicit parse_args=False should override default behavior.

        Even with args_in present, if parse_args=False explicitly,
        context_parser should NOT execute.
        'argList' not in context, so 'argList not exist' is echoed.
        """
        expected_notify_output = ['steps', 'argList not exist', 'on_success']
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                'tests/pipelines/api/main-all',
                args_in=['A', 'B', 'C'],
                parse_args=False
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]
        assert 'argList' not in context


class TestExecutionOrder:
    """Test default and explicit step group execution order.

    Key behavior from pipeline.py:
    - If groups is None/empty: use default ['steps'] AND use default
      success_group='on_success' and failure_group='on_failure'
    - If groups is explicitly specified: use specified groups, but
      success_group and failure_group default to None (not 'on_success'/'on_failure')
    """

    def test_default_execution_order_success(self):
        """Default execution order: steps -> on_success.

        When no explicit groups specified, defaults are:
        - groups = ['steps']
        - success_group = 'on_success'
        - failure_group = 'on_failure'
        """
        expected_notify_output = ['steps', 'on_success']
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                'tests/pipelines/api/execution-order'
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]
        assert context.get('steps_executed') is True
        assert context.get('on_success_executed') is True
        assert context.get('on_failure_executed') is None

    def test_default_execution_order_with_failure(self):
        """When failure occurs with default groups, on_failure runs.

        When steps fail and using default groups, on_failure should run.
        Note: main-all.yaml's on_failure has 'pypyr.steps.stop', which
        stops the pipeline without re-raising the exception.
        """
        expected_notify_output = ['steps', 'on_success', 'on_failure']
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                'tests/pipelines/api/main-all',
                args_in=['raise on success']
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]

    def test_explicit_groups_without_success_failure(self):
        """Explicit groups without success/failure groups.

        When explicit groups specified but no success_group/failure_group,
        the default success/failure handlers are NOT used.

        From pipeline.py:368-373:
        if not groups:
            groups = [config.default_group]
            if not self.success_group and not self.failure_group:
                success_group = config.default_success_group
                failure_group = config.default_failure_group

        This means default handlers only apply when groups is None/empty.
        """
        expected_notify_output = ['custom_group']
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                'tests/pipelines/api/execution-order',
                groups=['custom_group']
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]
        assert context.get('custom_group_executed') is True
        assert context.get('on_success_executed') is None
        assert context.get('on_failure_executed') is None

    def test_explicit_groups_with_success_group(self):
        """Explicit groups with explicit success_group.

        success_group should run after groups complete successfully.
        """
        expected_notify_output = ['custom_group', 'custom_success']
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                'tests/pipelines/api/execution-order',
                groups=['custom_group'],
                success_group='custom_success'
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]
        assert context.get('custom_group_executed') is True
        assert context.get('custom_success_executed') is True

    def test_explicit_groups_with_failure_group(self):
        """Explicit groups with explicit failure_group.

        failure_group should run when groups fail.
        """
        expected_notify_output = ['fail_in_steps', 'custom_failure']
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                'tests/pipelines/api/execution-order',
                groups=['fail_in_steps'],
                failure_group='custom_failure'
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]
        assert context.get('fail_in_steps_executed') is True
        assert context.get('custom_failure_executed') is True

    def test_explicit_groups_uses_default_failure_if_explicitly_set(self):
        """Explicit groups with explicit failure_group set to default name.

        If you explicitly want to use on_failure with custom groups,
        you must specify failure_group='on_failure' explicitly.
        """
        expected_notify_output = ['fail_in_steps', 'on_failure']
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                'tests/pipelines/api/execution-order',
                groups=['fail_in_steps'],
                failure_group='on_failure'
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]
        assert context.get('fail_in_steps_executed') is True
        assert context.get('on_failure_executed') is True

    def test_explicit_all_three_groups(self):
        """Explicit groups, success_group, and failure_group all specified."""
        expected_notify_output = ['custom_group', 'custom_success']
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                'tests/pipelines/api/execution-order',
                groups=['custom_group'],
                success_group='custom_success',
                failure_group='custom_failure'
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]
        assert context.get('custom_group_executed') is True
        assert context.get('custom_success_executed') is True

    def test_multiple_groups_execution_order(self):
        """Multiple groups should execute in order.

        Note: When groups is explicitly specified (even as ['steps', 'custom_group']),
        the default success_group and failure_group are NOT applied.
        """
        expected_notify_output = ['steps', 'custom_group']
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                'tests/pipelines/api/execution-order',
                groups=['steps', 'custom_group']
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]
        assert context.get('steps_executed') is True
        assert context.get('custom_group_executed') is True
        assert context.get('on_success_executed') is None


class TestCLIToPipelineRunner:
    """Test parameter passing from CLI to pipelinerunner.run()."""

    @patch('pypyr.config.config.init')
    def test_cli_passes_all_parameters_to_pipelinerunner(self, mock_config_init):
        """CLI should pass all parameters correctly to pipelinerunner.run()."""
        arg_list = [
            'test-pipeline',
            'arg1', 'arg2',
            '--groups', 'group1', 'group2',
            '--success', 'my-success',
            '--failure', 'my-failure',
            '--dir', '/custom/dir'
        ]

        with patch('pypyr.pipelinerunner.run') as mock_run:
            with patch('pypyr.log.logger.set_root_logger'):
                pypyr.cli.main(arg_list)

        mock_run.assert_called_once_with(
            pipeline_name='test-pipeline',
            args_in=['arg1', 'arg2'],
            parse_args=True,
            groups=['group1', 'group2'],
            success_group='my-success',
            failure_group='my-failure',
            py_dir='/custom/dir'
        )

    @patch('pypyr.config.config.init')
    def test_cli_parse_args_always_true(self, mock_config_init):
        """CLI always passes parse_args=True to pipelinerunner.run().

        This is important - CLI mode always runs the context_parser.
        """
        arg_list = ['test-pipeline']

        with patch('pypyr.pipelinerunner.run') as mock_run:
            with patch('pypyr.log.logger.set_root_logger'):
                pypyr.cli.main(arg_list)

        call_args = mock_run.call_args
        assert call_args[1]['parse_args'] is True

    @patch('pypyr.config.config.init')
    def test_cli_empty_args_in_is_empty_list(self, mock_config_init):
        """CLI passes empty list when no context args provided."""
        arg_list = ['test-pipeline']

        with patch('pypyr.pipelinerunner.run') as mock_run:
            with patch('pypyr.log.logger.set_root_logger'):
                pypyr.cli.main(arg_list)

        call_args = mock_run.call_args
        assert call_args[1]['args_in'] == []


class TestExitCodes:
    """Test KeyboardInterrupt and regular exception exit codes."""

    @patch('pypyr.config.config.init')
    def test_keyboard_interrupt_exit_code(self, mock_config_init):
        """KeyboardInterrupt should return exit code 130.

        Shell standard: 128 + signum = 130 (SIGINT = 2)
        """
        arg_list = ['test-pipeline']

        with patch('pypyr.pipelinerunner.run') as mock_run:
            with patch('pypyr.log.logger.set_root_logger'):
                mock_run.side_effect = KeyboardInterrupt()
                exit_code = pypyr.cli.main(arg_list)

        assert exit_code == 128 + signal.SIGINT
        assert exit_code == 130

    @patch('pypyr.config.config.init')
    def test_regular_exception_exit_code(self, mock_config_init):
        """Regular exceptions should return exit code 255."""
        arg_list = ['test-pipeline']

        with patch('pypyr.pipelinerunner.run') as mock_run:
            with patch('pypyr.log.logger.set_root_logger'):
                mock_run.side_effect = ValueError('test error')
                exit_code = pypyr.cli.main(arg_list)

        assert exit_code == 255

    @patch('pypyr.config.config.init')
    def test_successful_execution_returns_none(self, mock_config_init):
        """Successful execution returns None (implicit 0 exit code)."""
        arg_list = ['test-pipeline']

        with patch('pypyr.pipelinerunner.run') as mock_run:
            with patch('pypyr.log.logger.set_root_logger'):
                exit_code = pypyr.cli.main(arg_list)

        assert exit_code is None


class TestContextParserExecution:
    """Test context_parser execution based on parse_input."""

    def test_context_parser_executes_when_parse_input_true(self):
        """context_parser should execute when parse_input is True."""
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                'tests/pipelines/api/main-all',
                args_in=['A', 'B', 'C'],
                parse_args=True
            )

        assert 'argList' in context
        assert context['argList'] == ['A', 'B', 'C']

    def test_context_parser_skips_when_parse_input_false(self):
        """context_parser should NOT execute when parse_input is False."""
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                'tests/pipelines/api/main-all',
                args_in=['A', 'B', 'C'],
                parse_args=False
            )

        assert 'argList' not in context

    def test_context_parser_returns_dict_merges_into_context(self):
        """context_parser return value should merge into existing context."""
        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            context = pipelinerunner.run(
                'tests/pipelines/api/main-all',
                args_in=['A', 'B'],
                dict_in={'existing_key': 'existing_value'}
            )

        assert context['existing_key'] == 'existing_value'
        assert context['argList'] == ['A', 'B']
