"""Regression tests for execution refactoring.

These tests verify that the refactoring of cli.py, pipelinerunner.py,
pipeline.py maintains the same behavior as before.

Test coverage:
1. Default run (default groups, success_group, failure_group)
2. Specified groups run
3. context_parser switch (parse_args logic)
4. Failure handling (failure group execution)
5. KeyboardInterrupt exit code
6. Normal exception exit code
7. resolve_execution_plan default value logic
8. get_exception_exit_code mapping
9. should_print_traceback logic
"""
import logging
from pathlib import Path
from unittest.mock import patch, call

import pytest

from pypyr.context import Context
from pypyr import pipelinerunner
from pypyr.cli import main
from pypyr.execution import (
    PipelineConfig,
    ExecutionPlan,
    CliConfig,
    ExitResult,
    resolve_execution_plan,
    get_exception_exit_code,
    should_print_traceback,
    EXIT_CODE_SUCCESS,
    EXIT_CODE_ERROR,
    EXIT_CODE_KEYBOARD_INTERRUPT,
)
from tests.common.utils import patch_logger

working_dir_tests = Path.cwd().joinpath('tests')


class TestResolveExecutionPlan:
    """Tests for resolve_execution_plan default value logic."""

    def test_all_defaults_when_nothing_specified(self):
        """When groups, success_group, failure_group all None.
        
        Expected: groups=['steps'], success_group='on_success', 
                  failure_group='on_failure', use_defaults=True
        """
        plan = resolve_execution_plan(
            groups=None,
            success_group=None,
            failure_group=None,
            default_group='steps',
            default_success_group='on_success',
            default_failure_group='on_failure'
        )

        assert plan.groups == ['steps']
        assert plan.success_group == 'on_success'
        assert plan.failure_group == 'on_failure'
        assert plan.use_defaults is True

    def test_explicit_groups_no_default_handlers(self):
        """When groups explicitly specified, handlers not defaulted.
        
        Expected: groups=specified, success_group=None, failure_group=None,
                  use_defaults=False
        """
        plan = resolve_execution_plan(
            groups=['g1', 'g2'],
            success_group=None,
            failure_group=None,
            default_group='steps',
            default_success_group='on_success',
            default_failure_group='on_failure'
        )

        assert plan.groups == ['g1', 'g2']
        assert plan.success_group is None
        assert plan.failure_group is None
        assert plan.use_defaults is False

    def test_only_success_group_specified_no_groups(self):
        """When success_group specified but groups not.
        
        Original behavior: Only when BOTH success_group AND failure_group 
        are not specified, use defaults. If one is specified, don't use
        defaults for either.
        
        Expected: groups=['steps'], success_group='my_sg', failure_group=None
        """
        plan = resolve_execution_plan(
            groups=None,
            success_group='my_sg',
            failure_group=None,
            default_group='steps',
            default_success_group='on_success',
            default_failure_group='on_failure'
        )

        assert plan.groups == ['steps']
        assert plan.success_group == 'my_sg'
        assert plan.failure_group is None
        assert plan.use_defaults is True

    def test_only_failure_group_specified_no_groups(self):
        """When failure_group specified but groups not.
        
        Expected: groups=['steps'], success_group=None, failure_group='my_fg'
        """
        plan = resolve_execution_plan(
            groups=None,
            success_group=None,
            failure_group='my_fg',
            default_group='steps',
            default_success_group='on_success',
            default_failure_group='on_failure'
        )

        assert plan.groups == ['steps']
        assert plan.success_group is None
        assert plan.failure_group == 'my_fg'
        assert plan.use_defaults is True

    def test_both_handlers_specified_no_groups(self):
        """When both handlers specified but groups not.
        
        Expected: groups=['steps'], success_group='my_sg', failure_group='my_fg'
        """
        plan = resolve_execution_plan(
            groups=None,
            success_group='my_sg',
            failure_group='my_fg',
            default_group='steps',
            default_success_group='on_success',
            default_failure_group='on_failure'
        )

        assert plan.groups == ['steps']
        assert plan.success_group == 'my_sg'
        assert plan.failure_group == 'my_fg'
        assert plan.use_defaults is True

    def test_empty_list_groups_treated_as_none(self):
        """When groups is empty list, treated as falsy (not specified).
        
        Original uses 'if not groups' which treats empty list as falsy.
        """
        plan = resolve_execution_plan(
            groups=[],
            success_group=None,
            failure_group=None,
            default_group='steps',
            default_success_group='on_success',
            default_failure_group='on_failure'
        )

        assert plan.groups == ['steps']
        assert plan.success_group == 'on_success'
        assert plan.failure_group == 'on_failure'
        assert plan.use_defaults is True


class TestGetExceptionExitCode:
    """Tests for get_exception_exit_code mapping."""

    def test_keyboard_interrupt_returns_130(self):
        """KeyboardInterrupt should return 128 + SIGINT = 130."""
        exit_code = get_exception_exit_code(KeyboardInterrupt())
        assert exit_code == EXIT_CODE_KEYBOARD_INTERRUPT
        assert exit_code == 130

    def test_regular_exception_returns_255(self):
        """Any other exception should return 255."""
        exit_code = get_exception_exit_code(ValueError('test'))
        assert exit_code == EXIT_CODE_ERROR
        assert exit_code == 255

        exit_code = get_exception_exit_code(TypeError('test'))
        assert exit_code == 255

        exit_code = get_exception_exit_code(Exception('test'))
        assert exit_code == 255


class TestShouldPrintTraceback:
    """Tests for should_print_traceback logic."""

    def test_log_level_none_returns_false(self):
        """When log_level is None, don't print traceback."""
        assert should_print_traceback(None) is False

    def test_log_level_less_than_10_returns_true(self):
        """When log_level < 10, print traceback."""
        assert should_print_traceback(0) is True
        assert should_print_traceback(5) is True
        assert should_print_traceback(9) is True

    def test_log_level_10_or_more_returns_false(self):
        """When log_level >= 10, don't print traceback."""
        assert should_print_traceback(10) is False
        assert should_print_traceback(20) is False
        assert should_print_traceback(25) is False
        assert should_print_traceback(50) is False


class TestCliExitCodes:
    """Tests for CLI exit code behavior."""

    @patch('pypyr.config.config.init')
    def test_keyboard_interrupt_exit_code(self, mock_config_init):
        """KeyboardInterrupt should return exit code 130."""
        arg_list = ['blah', 'ctx string']

        with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
            with patch('pypyr.log.logger.set_root_logger'):
                mock_pipeline_run.side_effect = KeyboardInterrupt()
                exit_code = main(arg_list)
                assert exit_code == 130

    @patch('pypyr.config.config.init')
    def test_regular_exception_exit_code(self, mock_config_init):
        """Regular exception should return exit code 255."""
        arg_list = ['blah', 'ctx string']

        with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
            with patch('pypyr.log.logger.set_root_logger'):
                mock_pipeline_run.side_effect = AssertionError('Test Error')
                exit_code = main(arg_list)
                assert exit_code == 255

    @patch('pypyr.config.config.init')
    def test_traceback_on_log_level_less_than_10(self, mock_config_init):
        """Log level < 10 should print traceback."""
        arg_list = ['blah', 'ctx string', '--loglevel', '5']

        with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
            with patch('pypyr.log.logger.set_root_logger'):
                with patch('traceback.print_exc') as mock_traceback:
                    mock_pipeline_run.side_effect = AssertionError('Test Error')
                    main(arg_list)
                    mock_traceback.assert_called_once()

    @patch('pypyr.config.config.init')
    def test_no_traceback_on_log_level_10_or_more(self, mock_config_init):
        """Log level >= 10 should not print traceback."""
        arg_list = ['blah', 'ctx string', '--loglevel', '10']

        with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
            with patch('pypyr.log.logger.set_root_logger'):
                with patch('traceback.print_exc') as mock_traceback:
                    mock_pipeline_run.side_effect = AssertionError('Test Error')
                    main(arg_list)
                    mock_traceback.assert_not_called()


class TestPipelineRunnerIntegration:
    """Integration tests for pipelinerunner behavior."""

    def test_default_run_all_groups(self, pipeline_cache_reset):
        """Default run should use steps, on_success, on_failure.
        
        This verifies the default group behavior is preserved.
        """
        expected_notify_output = ['steps', 'argList==None', 'on_success']

        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            out = pipelinerunner.run('tests/pipelines/api/main-all')

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]
        assert out == {'argList': [], 'set_in_pipe': 456}

    def test_specified_groups(self, pipeline_cache_reset):
        """When groups specified, don't default success/failure handlers.
        
        Original behavior: When explicit groups given, success_group and
        failure_group are not defaulted unless explicitly set.
        """
        expected_notify_output = ['sg1', 'sg1.2']

        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            pipelinerunner.run(
                pipeline_name='pipelines/api/main-all',
                args_in=['A', 'B', 'C'],
                groups=['sg1'],
                loader='arbpack.naivefileloader',
                py_dir=working_dir_tests
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]

    def test_specified_groups_with_success_handler(self, pipeline_cache_reset):
        """Explicit groups with explicit success handler."""
        expected_notify_output = ['sg1', 'sg1.2', 'success_handler']

        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            pipelinerunner.run(
                pipeline_name='pipelines/api/main-all',
                args_in=['A', 'B', 'C'],
                groups=['sg1'],
                success_group='sh',
                loader='arbpack.naivefileloader',
                py_dir=working_dir_tests
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]

    def test_failure_group_execution(self, pipeline_cache_reset):
        """Failure handler should run on error and exception should propagate.

        Using 'fh' (failure handler without stop step) to test exception propagation.
        The 'on_failure' group has a pypyr.steps.stop that stops exception propagation.
        """
        expected_notify_output = ['sg3', 'fh']

        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            with pytest.raises(ValueError) as err:
                pipelinerunner.run(
                    pipeline_name='tests/pipelines/api/main-all',
                    groups=['sg3'],
                    failure_group='fh'
                )

        assert str(err.value) == "err from sg3"
        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]


class TestParseArgsLogic:
    """Tests for parse_args/parse_input logic."""

    def test_parse_args_false_when_dict_in_no_args_in(self, pipeline_cache_reset):
        """When dict_in provided but no args_in, parse_args defaults to False.

        The context_parser should NOT run in this case.
        The 'argList not exist' echo step proves context_parser didn't run
        (argList was not set by context_parser).
        """
        expected_notify_output = ['steps', 'argList not exist', 'on_success']

        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            out = pipelinerunner.run(
                pipeline_name='tests/pipelines/api/main-all',
                dict_in={'key': 'value'}
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]
        assert 'key' in out
        assert out['key'] == 'value'

    def test_parse_args_true_when_both_dict_in_and_args_in(self, pipeline_cache_reset):
        """When both dict_in and args_in provided, parse_args defaults to True.
        
        The context_parser SHOULD run in this case.
        """
        expected_notify_output = ['steps', 'on_success', 'on_failure']

        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            out = pipelinerunner.run(
                pipeline_name='tests/pipelines/api/main-all',
                args_in=['A', 'B', 'C', 'raise on success'],
                dict_in={'dict_key': 'dict_value'}
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]
        assert out['argList'] == ['A', 'B', 'C', 'raise on success']
        assert out['dict_key'] == 'dict_value'

    def test_explicit_parse_args_true_overrides_default(self, pipeline_cache_reset):
        """Explicit parse_args=True should always run context_parser."""
        expected_notify_output = ['steps', 'on_success', 'on_failure']

        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            out = pipelinerunner.run(
                pipeline_name='tests/pipelines/api/main-all',
                args_in=['A', 'B', 'C', 'raise on success'],
                parse_args=True,
                dict_in={'dict_key': 'dict_value'}
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]

    def test_explicit_parse_args_false_overrides_default(self, pipeline_cache_reset):
        """Explicit parse_args=False should never run context_parser."""
        expected_notify_output = ['steps', 'argList not exist', 'on_success']

        with patch_logger('pypyr.steps.echo', logging.NOTIFY) as mock_log:
            out = pipelinerunner.run(
                pipeline_name='tests/pipelines/api/main-all',
                args_in=['A', 'B', 'C'],
                parse_args=False
            )

        assert mock_log.mock_calls == [call(v) for v in expected_notify_output]
        # If context_parser ran, argList would be ['A', 'B', 'C']
        # Since it didn't run, argList is not in context (unless set by dict_in)
        assert 'argList' not in out


class TestDataStructures:
    """Tests for the new data structures."""

    def test_pipeline_config_defaults(self):
        """PipelineConfig should have sensible defaults.

        parse_input defaults to None so that _get_parse_input can calculate
        the appropriate default based on args_in and dict_in.
        """
        config = PipelineConfig(name='test-pipe')

        assert config.name == 'test-pipe'
        assert config.context_args is None
        assert config.parse_input is None
        assert config.dict_in is None
        assert config.loader is None
        assert config.groups is None
        assert config.success_group is None
        assert config.failure_group is None
        assert config.py_dir is None

    def test_pipeline_config_full(self):
        """PipelineConfig should accept all parameters."""
        config = PipelineConfig(
            name='test-pipe',
            context_args=['a', 'b'],
            parse_input=False,
            dict_in={'key': 'value'},
            loader='my.loader',
            groups=['g1', 'g2'],
            success_group='sg',
            failure_group='fg',
            py_dir='/test/dir'
        )

        assert config.name == 'test-pipe'
        assert config.context_args == ['a', 'b']
        assert config.parse_input is False
        assert config.dict_in == {'key': 'value'}
        assert config.loader == 'my.loader'
        assert config.groups == ['g1', 'g2']
        assert config.success_group == 'sg'
        assert config.failure_group == 'fg'
        assert config.py_dir == '/test/dir'

    def test_execution_plan(self):
        """ExecutionPlan should store resolved values."""
        plan = ExecutionPlan(
            groups=['g1', 'g2'],
            success_group='sg',
            failure_group='fg',
            use_defaults=False
        )

        assert plan.groups == ['g1', 'g2']
        assert plan.success_group == 'sg'
        assert plan.failure_group == 'fg'
        assert plan.use_defaults is False

    def test_cli_config(self):
        """CliConfig should store CLI-specific values."""
        config = CliConfig(
            pipeline_name='test-pipe',
            context_args=['a', 'b'],
            log_level=25,
            log_path='/test/log',
            groups=['g1'],
            success_group='sg',
            failure_group='fg',
            py_dir='/test/dir'
        )

        assert config.pipeline_name == 'test-pipe'
        assert config.context_args == ['a', 'b']
        assert config.log_level == 25
        assert config.log_path == '/test/log'
        assert config.groups == ['g1']
        assert config.success_group == 'sg'
        assert config.failure_group == 'fg'
        assert config.py_dir == '/test/dir'

    def test_exit_result(self):
        """ExitResult should store exit code and exception."""
        result = ExitResult(exit_code=0)
        assert result.exit_code == 0
        assert result.exception is None

        err = ValueError('test error')
        result = ExitResult(exit_code=255, exception=err)
        assert result.exit_code == 255
        assert result.exception is err
