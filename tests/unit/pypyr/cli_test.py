"""cli.py unit tests."""
from pathlib import Path
from unittest.mock import patch

import pytest

import pypyr.cli


@patch('pypyr.config.config.init')
def test_main_pass_with_sysargv_context_positional(mock_config_init):
    """Invoke from cli sets sys.argv, check assigns correctly to args."""
    arg_list = ['pypyr',
                'blah',
                'ctx string',
                '--loglevel',
                '50',
                '--dir',
                'dir here',
                '--groups',
                'group1',
                'group 2',
                'group3',
                '--success',
                'sg',
                '--failure',
                'f g']

    with patch('sys.argv', arg_list):
        with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
            with patch('pypyr.log.logger.set_root_logger') as mock_logger:
                pypyr.cli.main()

    mock_config_init.assert_called_once()
    mock_logger.assert_called_once_with(log_level=50,
                                        log_path=None)

    mock_pipeline_run.assert_called_once_with(
        pipeline_name='blah',
        args_in=['ctx string'],
        parse_args=True,
        py_dir='dir here',
        groups=['group1', 'group 2', 'group3'],
        success_group='sg',
        failure_group='f g'
    )


@patch('pypyr.config.config.init')
def test_main_pass_with_sysargv_single_group(mock_config_init):
    """Invoke from cli sets sys.argv, check assigns correctly to group."""
    arg_list = ['pypyr',
                'blah',
                'ctx string',
                '--loglevel',
                '50',
                '--dir',
                'dir here',
                '--groups',
                'group1',
                '--success',
                'sg',
                '--failure',
                'f g']

    with patch('sys.argv', arg_list):
        with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
            with patch('pypyr.log.logger.set_root_logger') as mock_logger:
                pypyr.cli.main()

    mock_logger.assert_called_once_with(log_level=50,
                                        log_path=None)

    mock_config_init.assert_called_once()

    mock_pipeline_run.assert_called_once_with(
        pipeline_name='blah',
        args_in=['ctx string'],
        parse_args=True,
        py_dir='dir here',
        groups=['group1'],
        success_group='sg',
        failure_group='f g'
    )


@patch('pypyr.config.config.init')
def test_main_pass_with_sysargv_context_multiple_positional(mock_config_init):
    """Multiple positional arguments."""
    arg_list = ['pypyr',
                'blah',
                'ctx string',
                'arg 2',
                'arg 3',
                'arg4=hello',
                '--loglevel',
                '50',
                '--dir',
                'dir here',
                '--groups',
                'group1',
                'group 2',
                'group3',
                '--success',
                'sg',
                '--failure',
                'f g']

    with patch('sys.argv', arg_list):
        with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
            with patch('pypyr.log.logger.set_root_logger') as mock_logger:
                pypyr.cli.main()

    mock_logger.assert_called_once_with(log_level=50,
                                        log_path=None)

    mock_config_init.assert_called_once()

    mock_pipeline_run.assert_called_once_with(
        pipeline_name='blah',
        args_in=['ctx string', 'arg 2', 'arg 3', 'arg4=hello'],
        parse_args=True,
        py_dir='dir here',
        groups=['group1', 'group 2', 'group3'],
        success_group='sg',
        failure_group='f g'
    )


@patch('pypyr.config.config.init')
def test_main_pass_with_sysargv_context_positional_log_alias(mock_config_init):
    """Invoke from cli sets sys.argv with log alias."""
    arg_list = ['pypyr',
                'blah',
                'ctx string',
                '--log',
                '50',
                '--dir',
                'dir here']

    with patch('sys.argv', arg_list):
        with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
            with patch('pypyr.log.logger.set_root_logger') as mock_logger:
                pypyr.cli.main()

    mock_logger.assert_called_once_with(log_level=50,
                                        log_path=None)

    mock_config_init.assert_called_once()

    mock_pipeline_run.assert_called_once_with(
        pipeline_name='blah',
        args_in=['ctx string'],
        parse_args=True,
        py_dir='dir here',
        groups=None,
        success_group=None,
        failure_group=None
    )


@patch('pypyr.config.config.init')
def test_main_pass_with_sysargv_context_positional_abbreviations(
        mock_config_init):
    """Invoke from cli sets sys.argv with log abbreviations."""
    arg_list = ['pypyr',
                'blah',
                'ctx string',
                '--logl',
                '50',
                '--dir',
                'dir here',
                '--logp',
                '/blah']

    with patch('sys.argv', arg_list):
        with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
            with patch('pypyr.log.logger.set_root_logger') as mock_logger:
                pypyr.cli.main()

    mock_logger.assert_called_once_with(log_level=50,
                                        log_path='/blah')

    mock_config_init.assert_called_once()

    mock_pipeline_run.assert_called_once_with(
        pipeline_name='blah',
        args_in=['ctx string'],
        parse_args=True,
        py_dir='dir here',
        groups=None,
        success_group=None,
        failure_group=None
    )


@patch('pypyr.config.config.init')
def test_main_pass_with_sysargv_context_positional_flags_last(
        mock_config_init):
    """Check assigns correctly to args when positional last not first."""
    arg_list = ['pypyr',
                '--loglevel',
                '50',
                '--dir',
                'dir here',
                'blah',
                'ctx string', ]

    with patch('sys.argv', arg_list):
        with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
            with patch('pypyr.log.logger.set_root_logger') as mock_logger:
                pypyr.cli.main()

    mock_logger.assert_called_once_with(log_level=50,
                                        log_path=None)

    mock_config_init.assert_called_once()

    mock_pipeline_run.assert_called_once_with(
        pipeline_name='blah',
        args_in=['ctx string'],
        parse_args=True,
        py_dir='dir here',
        groups=None,
        success_group=None,
        failure_group=None
    )


@patch('pypyr.config.config.init')
def test_main_pass_with_sysargv_context_multiple_positional_flags_last(
        mock_config_init):
    """Check assigns correctly to multiple args when positional last."""
    arg_list = ['pypyr',
                '--loglevel',
                '50',
                '--dir',
                'dir here',
                'blah',
                'ctx string',
                'arb 2',
                'arb3=arbvalue']

    with patch('sys.argv', arg_list):
        with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
            with patch('pypyr.log.logger.set_root_logger') as mock_logger:
                pypyr.cli.main()

    mock_logger.assert_called_once_with(log_level=50,
                                        log_path=None)

    mock_config_init.assert_called_once()

    mock_pipeline_run.assert_called_once_with(
        pipeline_name='blah',
        args_in=['ctx string', 'arb 2', 'arb3=arbvalue'],
        parse_args=True,
        py_dir='dir here',
        groups=None,
        success_group=None,
        failure_group=None
    )


@patch('pypyr.config.config.init')
def test_main_pass_with_defaults_context_positional(mock_config_init):
    """Default values assigned - log 25 and cwd."""
    arg_list = ['blah',
                'ctx string']

    with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
        with patch('pypyr.log.logger.set_root_logger') as mock_logger:
            pypyr.cli.main(arg_list)

    mock_logger.assert_called_once_with(log_level=None,
                                        log_path=None)

    mock_config_init.assert_called_once()

    mock_pipeline_run.assert_called_once_with(
        pipeline_name='blah',
        args_in=['ctx string'],
        parse_args=True,
        py_dir=Path.cwd(),
        groups=None,
        success_group=None,
        failure_group=None
    )


@patch('pypyr.config.config.init')
def test_main_pass_with_no_context(mock_config_init):
    """No context is None."""
    arg_list = ['blah']

    with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
        with patch('pypyr.log.logger.set_root_logger') as mock_logger:
            pypyr.cli.main(arg_list)

    mock_logger.assert_called_once_with(log_level=None,
                                        log_path=None)

    mock_pipeline_run.assert_called_once_with(
        pipeline_name='blah',
        args_in=[],
        parse_args=True,
        py_dir=Path.cwd(),
        groups=None,
        success_group=None,
        failure_group=None
    )


@patch('pypyr.config.config.init')
def test_main_pass_with_no_context_other_flags_set(mock_config_init):
    """No context is None and other flag still work."""
    arg_list = ['blah',
                '--loglevel',
                '11']

    with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
        with patch('pypyr.log.logger.set_root_logger') as mock_logger:
            pypyr.cli.main(arg_list)

    mock_logger.assert_called_once_with(log_level=11,
                                        log_path=None)

    mock_config_init.assert_called_once()

    mock_pipeline_run.assert_called_once_with(
        pipeline_name='blah',
        args_in=[],
        parse_args=True,
        py_dir=Path.cwd(),
        groups=None,
        success_group=None,
        failure_group=None
    )


def test_pipeline_name_required():
    """Error expected if no pipeline name."""
    arg_list = ['--dir',
                'blah']

    with patch('pypyr.pipelinerunner.run'):
        with pytest.raises(SystemExit) as exit_err:
            pypyr.cli.main(arg_list)

        assert exit_err.value.code == 2


@patch('pypyr.config.config.init')
def test_interrupt_signal(mock_config_init):
    """Interrupt signal handled."""
    arg_list = ['blah',
                'ctx string']

    with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
        mock_pipeline_run.side_effect = KeyboardInterrupt()
        val = pypyr.cli.main(arg_list)
        assert val == 130

    mock_config_init.assert_called_once()


@patch('pypyr.config.config.init')
def test_arb_error(mock_config_init):
    """Arbitrary error should return 255."""
    arg_list = ['blah',
                'ctx string']

    with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
        mock_pipeline_run.side_effect = AssertionError('Test Error Mock')
        val = pypyr.cli.main(arg_list)
        assert val == 255

    mock_config_init.assert_called_once()


@patch('pypyr.config.config.init')
def test_trace_log_level_less_10(mock_config_init):
    """Log Level < 10 produces traceback on error."""
    arg_list = ['blah',
                'ctx string',
                '--loglevel',
                '5']

    with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
        with patch('traceback.print_exc') as mock_traceback:
            mock_pipeline_run.side_effect = AssertionError('Test Error Mock')
            val = pypyr.cli.main(arg_list)
            assert val == 255

    mock_traceback.assert_called_once()

    mock_config_init.assert_called_once()


@patch('pypyr.config.config.init')
def test_trace_log_level_over_10(mock_config_init):
    """Log Level > 10 doesn't produce traceback on error."""
    arg_list = ['blah',
                'ctx string',
                '--loglevel',
                '11']

    with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
        with patch('traceback.print_exc') as mock_traceback:
            mock_pipeline_run.side_effect = AssertionError('Test Error Mock')
            val = pypyr.cli.main(arg_list)
            assert val == 255

    mock_traceback.assert_not_called()
    mock_config_init.assert_called_once()


@patch('pypyr.config.config.init')
def test_trace_log_level_none(mock_config_init):
    """Log Level None doesn't produce traceback on error."""
    arg_list = ['blah',
                'ctx string']

    with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
        with patch('traceback.print_exc') as mock_traceback:
            mock_pipeline_run.side_effect = AssertionError('Test Error Mock')
            val = pypyr.cli.main(arg_list)
            assert val == 255

    mock_traceback.assert_not_called()
    mock_config_init.assert_called_once()


@patch('pypyr.config.config.init')
def test_main_pass_with_logpath(mock_config_init):
    """The logpath set to tempfile."""
    arg_list = ['blah',
                '--logpath',
                'tmp.log']

    with patch('pypyr.pipelinerunner.run') as mock_pipeline_run:
        with patch('pypyr.log.logger.set_root_logger') as mock_logger:
            pypyr.cli.main(arg_list)

    mock_logger.assert_called_once_with(log_level=None,
                                        log_path='tmp.log',)

    mock_config_init.assert_called_once()

    mock_pipeline_run.assert_called_once_with(
        pipeline_name='blah',
        args_in=[],
        parse_args=True,
        py_dir=Path.cwd(),
        groups=None,
        success_group=None,
        failure_group=None
    )


# ============================================================================
# Entrypoint Regression Tests - Systematically cover all parameter combinations
# ============================================================================

@patch('pypyr.config.config.init')
def test_cli_parse_args_always_true(mock_config_init):
    """CLI_ENTRY_001: CLI always passes parse_args=True regardless of input.

    This is critical - CLI mode always runs the context_parser.
    """
    arg_list = ['test-pipeline']

    with patch('pypyr.pipelinerunner.run') as mock_run:
        with patch('pypyr.log.logger.set_root_logger'):
            pypyr.cli.main(arg_list)

    call_args = mock_run.call_args
    assert call_args[1]['parse_args'] is True


@patch('pypyr.config.config.init')
def test_cli_groups_none_uses_defaults(mock_config_init):
    """CLI_ENTRY_002: When groups=None, defaults are used.

    When groups is None:
    - groups defaults to ['steps'] (handled by pipeline.py)
    - success_group defaults to 'on_success' (handled by pipeline.py)
    - failure_group defaults to 'on_failure' (handled by pipeline.py)

    CLI passes None to pipelinerunner, which then applies defaults in pipeline.py.
    """
    arg_list = ['test-pipeline']

    with patch('pypyr.pipelinerunner.run') as mock_run:
        with patch('pypyr.log.logger.set_root_logger'):
            pypyr.cli.main(arg_list)

    call_args = mock_run.call_args
    assert call_args[1]['groups'] is None
    assert call_args[1]['success_group'] is None
    assert call_args[1]['failure_group'] is None


@patch('pypyr.config.config.init')
def test_cli_explicit_groups_disables_default_handlers(mock_config_init):
    """CLI_ENTRY_003: Explicit --groups disables default success/failure handlers.

    When --groups is explicitly specified:
    - CLI passes the specified groups
    - success_group and failure_group remain None
    - pipeline.py will NOT apply default handlers when groups is explicitly set
    """
    arg_list = ['test-pipeline', '--groups', 'my-group', 'my-other-group']

    with patch('pypyr.pipelinerunner.run') as mock_run:
        with patch('pypyr.log.logger.set_root_logger'):
            pypyr.cli.main(arg_list)

    call_args = mock_run.call_args
    assert call_args[1]['groups'] == ['my-group', 'my-other-group']
    assert call_args[1]['success_group'] is None
    assert call_args[1]['failure_group'] is None


@patch('pypyr.config.config.init')
def test_cli_explicit_groups_with_success_failure(mock_config_init):
    """CLI_ENTRY_004: Explicit --groups with --success/--failure.

    When all three are explicitly specified:
    - groups uses specified value
    - success_group uses specified value
    - failure_group uses specified value
    """
    arg_list = ['test-pipeline',
                '--groups', 'custom-steps',
                '--success', 'custom-success',
                '--failure', 'custom-failure']

    with patch('pypyr.pipelinerunner.run') as mock_run:
        with patch('pypyr.log.logger.set_root_logger'):
            pypyr.cli.main(arg_list)

    call_args = mock_run.call_args
    assert call_args[1]['groups'] == ['custom-steps']
    assert call_args[1]['success_group'] == 'custom-success'
    assert call_args[1]['failure_group'] == 'custom-failure'


@patch('pypyr.config.config.init')
def test_cli_single_group_with_success(mock_config_init):
    """CLI_ENTRY_005: Single --group with --success.

    Single group should be passed as list with one element.
    """
    arg_list = ['test-pipeline',
                '--groups', 'only-one-group',
                '--success', 'my-success']

    with patch('pypyr.pipelinerunner.run') as mock_run:
        with patch('pypyr.log.logger.set_root_logger'):
            pypyr.cli.main(arg_list)

    call_args = mock_run.call_args
    assert call_args[1]['groups'] == ['only-one-group']
    assert call_args[1]['success_group'] == 'my-success'
    assert call_args[1]['failure_group'] is None


@patch('pypyr.config.config.init')
def test_cli_dir_parameter(mock_config_init):
    """CLI_ENTRY_006: --dir parameter is passed correctly."""
    arg_list = ['test-pipeline', '--dir', '/custom/python/dir']

    with patch('pypyr.pipelinerunner.run') as mock_run:
        with patch('pypyr.log.logger.set_root_logger'):
            pypyr.cli.main(arg_list)

    call_args = mock_run.call_args
    assert call_args[1]['py_dir'] == '/custom/python/dir'


@patch('pypyr.config.config.init')
def test_cli_context_args_empty_list(mock_config_init):
    """CLI_ENTRY_007: No context args passes empty list, not None.

    Important distinction:
    - No context args: args_in = [] (empty list)
    - This affects parse_args default behavior in pipelinerunner
    """
    arg_list = ['test-pipeline']

    with patch('pypyr.pipelinerunner.run') as mock_run:
        with patch('pypyr.log.logger.set_root_logger'):
            pypyr.cli.main(arg_list)

    call_args = mock_run.call_args
    assert call_args[1]['args_in'] == []
    assert call_args[1]['args_in'] is not None


@patch('pypyr.config.config.init')
def test_cli_context_args_with_values(mock_config_init):
    """CLI_ENTRY_008: Context args are passed as list."""
    arg_list = ['test-pipeline', 'arg1', 'arg2=value', 'arg3 with spaces']

    with patch('pypyr.pipelinerunner.run') as mock_run:
        with patch('pypyr.log.logger.set_root_logger'):
            pypyr.cli.main(arg_list)

    call_args = mock_run.call_args
    assert call_args[1]['args_in'] == ['arg1', 'arg2=value', 'arg3 with spaces']


@patch('pypyr.config.config.init')
def test_cli_all_parameters_combined(mock_config_init):
    """CLI_ENTRY_009: All parameters combined in one invocation."""
    arg_list = ['test-pipeline',
                'ctx-arg-1', 'ctx-arg-2',
                '--groups', 'g1', 'g2',
                '--success', 'sg',
                '--failure', 'fg',
                '--dir', '/my/dir',
                '--loglevel', '20',
                '--logpath', '/log/file.log']

    with patch('pypyr.pipelinerunner.run') as mock_run:
        with patch('pypyr.log.logger.set_root_logger') as mock_logger:
            pypyr.cli.main(arg_list)

    mock_logger.assert_called_once_with(log_level=20, log_path='/log/file.log')

    call_args = mock_run.call_args
    assert call_args[1]['pipeline_name'] == 'test-pipeline'
    assert call_args[1]['args_in'] == ['ctx-arg-1', 'ctx-arg-2']
    assert call_args[1]['parse_args'] is True
    assert call_args[1]['groups'] == ['g1', 'g2']
    assert call_args[1]['success_group'] == 'sg'
    assert call_args[1]['failure_group'] == 'fg'
    assert call_args[1]['py_dir'] == '/my/dir'


# ============================================================================
# Exit Code Tests - Verify KeyboardInterrupt and Exception handling
# ============================================================================

@patch('pypyr.config.config.init')
def test_cli_keyboard_interrupt_exit_code_130(mock_config_init):
    """CLI_EXIT_001: KeyboardInterrupt returns 130.

    Shell standard: 128 + signum = 130 (SIGINT = 2)
    """
    import signal
    arg_list = ['test-pipeline']

    with patch('pypyr.pipelinerunner.run') as mock_run:
        with patch('pypyr.log.logger.set_root_logger'):
            mock_run.side_effect = KeyboardInterrupt()
            exit_code = pypyr.cli.main(arg_list)

    assert exit_code == 130
    assert exit_code == 128 + signal.SIGINT


@patch('pypyr.config.config.init')
def test_cli_exception_exit_code_255(mock_config_init):
    """CLI_EXIT_002: Any exception returns 255."""
    arg_list = ['test-pipeline']

    with patch('pypyr.pipelinerunner.run') as mock_run:
        with patch('pypyr.log.logger.set_root_logger'):
            mock_run.side_effect = RuntimeError('test exception')
            exit_code = pypyr.cli.main(arg_list)

    assert exit_code == 255


@patch('pypyr.config.config.init')
def test_cli_success_returns_none(mock_config_init):
    """CLI_EXIT_003: Successful execution returns None.

    Returning None means sys.exit(None) which is exit code 0.
    """
    arg_list = ['test-pipeline']

    with patch('pypyr.pipelinerunner.run') as mock_run:
        with patch('pypyr.log.logger.set_root_logger'):
            exit_code = pypyr.cli.main(arg_list)

    assert exit_code is None
