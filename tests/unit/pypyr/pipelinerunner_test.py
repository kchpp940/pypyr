"""pipelinerunner.py unit tests."""
from pathlib import Path
from unittest.mock import Mock

import pytest

from pypyr.context import Context
from pypyr.errors import (ConfigError, ContextError)
from pypyr.pipeline import Pipeline
from pypyr.pipelinerunner import run

# region fixtures


def new_pipe_and_args_wrapper(mock_pipe):
    """Return ref to Pipeline new_pipe_and_args, overriding the cls arg.

    Reason is normal patch does not patch out the cls arg on a class method.

    Intercept the factory method, passing in a mock as type to instantiate.

    Args:
        mock_pipe: Replace the 1st arg (i.e cls) to the classmethod with me.
    """
    # get the reference to the underlying method before it's patched
    og_ref = Pipeline.new_pipe_and_args.__func__

    def new_pipe_and_args(*args, **kwargs):
        # the first arg is cls - for which we're substituting the mock
        return og_ref(mock_pipe, *args, **kwargs)

    return new_pipe_and_args


@pytest.fixture
def mock_pipe(monkeypatch):
    """Intercept Pipeline.new_pipe_and_args factory method."""
    mock_pipe = Mock(spec=Pipeline)
    mock_pipe._get_parse_input = Pipeline._get_parse_input

    monkeypatch.setattr('pypyr.pipelinerunner.Pipeline.new_pipe_and_args',
                        new_pipe_and_args_wrapper(mock_pipe))

    return mock_pipe


# endregion fixtures

# region run

def test_run_all(mock_pipe):
    """Run with maximal args in."""
    out = run(pipeline_name='arb pipe',
              args_in='arb context input',
              parse_args=True,
              dict_in={'a': 'b'},
              groups=['g'],
              success_group='sg',
              failure_group='fg',
              loader='arb loader',
              py_dir='arb/dir')

    assert type(out) is Context
    assert out == Context({'a': 'b'})
    assert not out.is_in_pipeline_scope

    mock_pipe.assert_called_once_with(
        name='arb pipe',
        context_args='arb context input',
        parse_input=True,
        groups=['g'],
        success_group='sg',
        failure_group='fg',
        loader='arb loader',
        py_dir='arb/dir'
    )

    mock_pipe.return_value.run.assert_called_once_with(out)


def test_run_minimal(mock_pipe):
    """Run with minimal args in."""
    out = run('arb pipe')

    assert type(out) is Context
    assert out == {}
    assert not out.is_in_pipeline_scope

    mock_pipe.assert_called_once_with(
        name='arb pipe',
        context_args=None,
        parse_input=True,
        groups=None,
        success_group=None,
        failure_group=None,
        loader=None,
        py_dir=None
    )

    mock_pipe.return_value.run.assert_called_once_with(out)


def test_run_no_parse_when_dict_and_no_args_in(mock_pipe):
    """Default parse to false when dict_in exists and no args_in."""
    out = run('arb pipe', dict_in={'a': 'b'})

    assert type(out) is Context
    assert out == {'a': 'b'}
    assert not out.is_in_pipeline_scope

    mock_pipe.assert_called_once_with(
        name='arb pipe',
        context_args=None,
        parse_input=False,
        groups=None,
        success_group=None,
        failure_group=None,
        loader=None,
        py_dir=None
    )

    mock_pipe.return_value.run.assert_called_once_with({'a': 'b'})


def test_run_parse_when_dict_and_args_in(mock_pipe):
    """Default parse to true when dict_in exists and args_in too."""
    out = run('arb pipe', args_in=['one', 'two'], dict_in={'a': 'b'})

    assert type(out) is Context
    assert out == {'a': 'b'}
    assert not out.is_in_pipeline_scope

    mock_pipe.assert_called_once_with(
        name='arb pipe',
        context_args=['one', 'two'],
        parse_input=True,
        groups=None,
        success_group=None,
        failure_group=None,
        loader=None,
        py_dir=None
    )

    mock_pipe.return_value.run.assert_called_once_with({'a': 'b'})


def test_run_parse_when_no_dict_and_args_in(mock_pipe):
    """Default parse to true when dict_in doesn't exists and args_in does."""
    out = run('arb pipe', args_in=['one', 'two'])

    assert type(out) is Context
    assert out == {}
    assert not out.is_in_pipeline_scope

    mock_pipe.assert_called_once_with(
        name='arb pipe',
        context_args=['one', 'two'],
        parse_input=True,
        groups=None,
        success_group=None,
        failure_group=None,
        loader=None,
        py_dir=None
    )

    mock_pipe.return_value.run.assert_called_once_with({})


def test_run_parse_when_no_dict_and_no_args_in(mock_pipe):
    """Default parse to true when dict_in doesn't exists and no args_in."""
    out = run('arb pipe')

    assert type(out) is Context
    assert out == {}
    assert not out.is_in_pipeline_scope

    mock_pipe.assert_called_once_with(
        name='arb pipe',
        context_args=None,
        parse_input=True,
        groups=None,
        success_group=None,
        failure_group=None,
        loader=None,
        py_dir=None
    )

    mock_pipe.return_value.run.assert_called_once_with({})


def test_run_parse_when_parse_args_true(mock_pipe):
    """Always run parse when parse args explicitly true."""
    out = run('arb pipe', parse_args=True, dict_in={'a': 'b'})

    assert type(out) is Context
    assert out == {'a': 'b'}
    assert not out.is_in_pipeline_scope

    mock_pipe.assert_called_once_with(
        name='arb pipe',
        context_args=None,
        parse_input=True,
        groups=None,
        success_group=None,
        failure_group=None,
        loader=None,
        py_dir=None
    )

    mock_pipe.return_value.run.assert_called_once_with({'a': 'b'})


def test_no_parse_when_parse_args_false(mock_pipe):
    """Never run parse when parse args explicitly true."""
    out = run('arb pipe', args_in=['one', 'two'], parse_args=False)

    assert type(out) is Context
    assert out == {}
    assert not out.is_in_pipeline_scope

    mock_pipe.assert_called_once_with(
        name='arb pipe',
        context_args=['one', 'two'],
        parse_input=False,
        groups=None,
        success_group=None,
        failure_group=None,
        loader=None,
        py_dir=None
    )

    mock_pipe.return_value.run.assert_called_once_with({})


def test_run_raises(mock_pipe):
    """Run raises unhandled error on pipeline failure."""
    mock_pipe.return_value.run.side_effect = ContextError('arb')

    with pytest.raises(ContextError) as err_info:
        run(pipeline_name='arb pipe',
            args_in='arb context input',
            py_dir='arb/dir')

    assert str(err_info.value) == 'arb'

    mock_pipe.assert_called_once_with(
        name='arb pipe',
        context_args='arb context input',
        parse_input=True,
        groups=None,
        success_group=None,
        failure_group=None,
        loader=None,
        py_dir='arb/dir'
    )

    mock_pipe.return_value.run.assert_called_once_with({})

# endregion run

# region shortcuts


def test_run_shortcut_not_found(mock_pipe, monkeypatch):
    """Shortcuts configured but requested shortcut not found."""
    shortcuts = {'xxx': {
        'pipeline_name': 'sc pipe'
    }}
    monkeypatch.setattr('pypyr.config.config.shortcuts', shortcuts)
    out = run(pipeline_name='arb pipe',
              args_in='arb context input',
              parse_args=True,
              dict_in={'a': 'b'},
              groups=['g'],
              success_group='sg',
              failure_group='fg',
              loader='arb loader',
              py_dir='arb/dir')

    assert type(out) is Context
    assert out == Context({'a': 'b'})
    assert not out.is_in_pipeline_scope

    mock_pipe.assert_called_once_with(
        name='arb pipe',
        context_args='arb context input',
        parse_input=True,
        groups=['g'],
        success_group='sg',
        failure_group='fg',
        loader='arb loader',
        py_dir='arb/dir'
    )

    mock_pipe.return_value.run.assert_called_once_with(out)

    assert shortcuts == {'xxx': {
        'pipeline_name': 'sc pipe'
    }}


def test_run_shortcut_all(mock_pipe, monkeypatch):
    """Run shortcut with maximal shortcut options."""
    shortcuts = {'arb pipe': {
        'pipeline_name': 'sc pipe',
        'parser_args': ['sc', 'context', 'input'],
        'skip_parse': False,
        'args': {'a': 'updated', 'c': 'd'},
        'groups': ['sc g'],
        'success': 'sc sg',
        'failure': 'sc fg',
        'loader': 'sc loader',
        'py_dir': 'sc/dir'
    }}

    monkeypatch.setattr('pypyr.config.config.shortcuts', shortcuts)
    out = run(pipeline_name='arb pipe')

    assert type(out) is Context
    assert out == Context({'a': 'updated', 'c': 'd'})
    assert not out.is_in_pipeline_scope

    mock_pipe.assert_called_once_with(
        name='sc pipe',
        context_args=['sc', 'context', 'input'],
        parse_input=True,
        groups=['sc g'],
        success_group='sc sg',
        failure_group='sc fg',
        loader='sc loader',
        py_dir=Path('sc/dir')
    )

    mock_pipe.return_value.run.assert_called_once_with(out)

    # run shouldn't mutate the shared original config
    assert shortcuts == {'arb pipe': {
        'pipeline_name': 'sc pipe',
        'parser_args': ['sc', 'context', 'input'],
        'skip_parse': False,
        'args': {'a': 'updated', 'c': 'd'},
        'groups': ['sc g'],
        'success': 'sc sg',
        'failure': 'sc fg',
        'loader': 'sc loader',
        'py_dir': 'sc/dir'
    }}


def test_run_shortcut_all_ignore_func_args(mock_pipe, monkeypatch):
    """Run shortcut with maximal args superseding func args."""
    shortcuts = {'arb pipe': {
        'pipeline_name': 'sc pipe',
        'parser_args': ['sc', 'context', 'input'],
        'skip_parse': False,
        'args': {'a': 'b', 'c': 'd'},
        'groups': ['sc g'],
        'success': 'sc sg',
        'failure': 'sc fg',
        'loader': 'sc loader',
        'py_dir': 'sc/dir'
    }}

    monkeypatch.setattr('pypyr.config.config.shortcuts', shortcuts)
    out = run(pipeline_name='arb pipe',
              args_in=['arb', 'context', 'input'],
              parse_args=True,
              dict_in={'a': 'updated', 'e': 'f'},
              groups=['g'],
              success_group='sg',
              failure_group='fg',
              loader='arb loader',
              py_dir='arb/dir')

    assert type(out) is Context
    assert out == Context({'a': 'updated', 'c': 'd', 'e': 'f'})
    assert not out.is_in_pipeline_scope

    mock_pipe.assert_called_once_with(
        name='sc pipe',
        context_args=['sc', 'context', 'input', 'arb', 'context', 'input'],
        parse_input=True,
        groups=['sc g'],
        success_group='sc sg',
        failure_group='sc fg',
        loader='sc loader',
        py_dir=Path('sc/dir')
    )

    mock_pipe.return_value.run.assert_called_once_with(out)

    # run shouldn't mutate the shared original config
    assert shortcuts == {'arb pipe': {
        'pipeline_name': 'sc pipe',
        'parser_args': ['sc', 'context', 'input'],
        'skip_parse': False,
        'args': {'a': 'b', 'c': 'd'},
        'groups': ['sc g'],
        'success': 'sc sg',
        'failure': 'sc fg',
        'loader': 'sc loader',
        'py_dir': 'sc/dir'
    }}


def test_run_shortcut_minimal_fallback_func_args(mock_pipe, monkeypatch):
    """Run shortcut with not set args overwritten by func args."""
    shortcuts = {'arb pipe': {
        'pipeline_name': 'sc pipe'
    }}

    monkeypatch.setattr('pypyr.config.config.shortcuts', shortcuts)
    out = run(pipeline_name='arb pipe',
              args_in=['arb', 'context', 'input'],
              parse_args=True,
              dict_in={'a': 'b', 'e': 'f'},
              groups=['g'],
              success_group='sg',
              failure_group='fg',
              loader='arb loader',
              py_dir='arb/dir')

    assert type(out) is Context
    assert out == Context({'a': 'b', 'e': 'f'})
    assert not out.is_in_pipeline_scope

    mock_pipe.assert_called_once_with(
        name='sc pipe',
        context_args=['arb', 'context', 'input'],
        parse_input=True,
        groups=['g'],
        success_group='sg',
        failure_group='fg',
        loader='arb loader',
        py_dir='arb/dir'
    )

    mock_pipe.return_value.run.assert_called_once_with(out)

    # run shouldn't mutate the shared original config
    assert shortcuts == {'arb pipe': {
        'pipeline_name': 'sc pipe'}}


def test_run_shortcut_minimal(mock_pipe, monkeypatch):
    """Run shortcut with minimal inputs."""
    shortcuts = {'arb pipe': {
        'pipeline_name': 'sc pipe'
    }}

    monkeypatch.setattr('pypyr.config.config.shortcuts', shortcuts)
    out = run(pipeline_name='arb pipe')

    assert type(out) is Context
    assert out == {}
    assert not out.is_in_pipeline_scope

    mock_pipe.assert_called_once_with(
        name='sc pipe',
        context_args=None,
        parse_input=True,
        groups=None,
        success_group=None,
        failure_group=None,
        loader=None,
        py_dir=None
    )

    mock_pipe.return_value.run.assert_called_once_with(out)

    # run shouldn't mutate the shared original config
    assert shortcuts == {'arb pipe': {
        'pipeline_name': 'sc pipe'
    }}


def test_run_shortcut_parse_args(mock_pipe, monkeypatch):
    """Run shortcut bypasses parse_args from func input."""
    shortcuts = {'arb pipe': {
        'pipeline_name': 'sc pipe'
    }}

    monkeypatch.setattr('pypyr.config.config.shortcuts', shortcuts)
    out = run(pipeline_name='arb pipe', parse_args=False)

    assert type(out) is Context
    assert out == {}
    assert not out.is_in_pipeline_scope

    # when neither parser_args and args set, default True on parse_input.
    mock_pipe.assert_called_once_with(
        name='sc pipe',
        context_args=None,
        parse_input=True,
        groups=None,
        success_group=None,
        failure_group=None,
        loader=None,
        py_dir=None
    )

    mock_pipe.return_value.run.assert_called_once_with(out)

    # run shouldn't mutate the shared original config
    assert shortcuts == {'arb pipe': {
        'pipeline_name': 'sc pipe'
    }}


def test_run_shortcut_skip_parse(mock_pipe, monkeypatch):
    """Run shortcut with skip_parse true."""
    shortcuts = {'arb pipe': {
        'pipeline_name': 'sc pipe',
        'skip_parse': True
    }}

    monkeypatch.setattr('pypyr.config.config.shortcuts', shortcuts)
    out = run(pipeline_name='arb pipe')

    assert type(out) is Context
    assert out == {}
    assert not out.is_in_pipeline_scope

    mock_pipe.assert_called_once_with(
        name='sc pipe',
        context_args=None,
        parse_input=False,
        groups=None,
        success_group=None,
        failure_group=None,
        loader=None,
        py_dir=None
    )

    mock_pipe.return_value.run.assert_called_once_with(out)

    # run shouldn't mutate the shared original config
    assert shortcuts == {'arb pipe': {
        'pipeline_name': 'sc pipe',
        'skip_parse': True
    }}


def test_run_shortcut_groups_str(mock_pipe, monkeypatch):
    """Run shortcut with str groups converting to list."""
    shortcuts = {'arb pipe': {
        'pipeline_name': 'sc pipe',
        'groups': 'sc g'
    }}

    monkeypatch.setattr('pypyr.config.config.shortcuts', shortcuts)
    out = run(pipeline_name='arb pipe')

    assert type(out) is Context
    assert out == {}
    assert not out.is_in_pipeline_scope

    mock_pipe.assert_called_once_with(
        name='sc pipe',
        context_args=None,
        parse_input=True,
        groups=['sc g'],
        success_group=None,
        failure_group=None,
        loader=None,
        py_dir=None
    )

    mock_pipe.return_value.run.assert_called_once_with(out)

    # run shouldn't mutate the shared original config
    assert shortcuts == {'arb pipe': {
        'pipeline_name': 'sc pipe',
        'groups': 'sc g'
    }}


def test_run_shortcut_no_pipe_name(mock_pipe, monkeypatch):
    """Run shortcut raises friendly error if no pipe name."""
    shortcuts = {'arb pipe': {
        'pipeline_nameX': 'sc pipe'
    }}

    monkeypatch.setattr('pypyr.config.config.shortcuts', shortcuts)

    with pytest.raises(ConfigError) as err:
        run(pipeline_name='arb pipe')

    assert str(err.value) == (
        "shortcut 'arb pipe' has no pipeline_name set. You must set "
        "pipeline_name for this shortcut in config so that pypyr knows which "
        "pipeline to run.")

    mock_pipe.assert_not_called()

    # run shouldn't mutate the shared original config
    assert shortcuts == {'arb pipe': {
        'pipeline_nameX': 'sc pipe'
    }}


def test_run_shortcut_parser_args_str_raises(mock_pipe, monkeypatch):
    """Run shortcut raises friendly error if pipeArg is string."""
    shortcuts = {'arb pipe': {
        'pipeline_name': 'sc pipe',
        'parser_args': 'arb'
    }}

    monkeypatch.setattr('pypyr.config.config.shortcuts', shortcuts)

    with pytest.raises(ConfigError) as err:
        run(pipeline_name='arb pipe')

    assert str(err.value) == (
        "shortcut 'arb pipe' parser_args should be a list, not a string.")

    mock_pipe.assert_not_called()

    # run shouldn't mutate the shared original config
    assert shortcuts == {'arb pipe': {
        'pipeline_name': 'sc pipe',
        'parser_args': 'arb'
    }}
# endregion shortcuts


# ============================================================================
# Entrypoint Regression Tests - Systematically cover all API behaviors
# ============================================================================

def test_api_parse_args_default_logic_dict_in_only(mock_pipe):
    """API_ENTRY_001: dict_in only -> parse_args=False by default.

    When only dict_in is provided (no args_in), parse_args defaults to False.
    context_parser will NOT run.
    """
    out = run('arb pipe', dict_in={'key': 'value'})

    mock_pipe.assert_called_once()
    call_args = mock_pipe.call_args
    assert call_args[1]['parse_input'] is False
    assert call_args[1]['context_args'] is None


def test_api_parse_args_default_logic_args_in_only(mock_pipe):
    """API_ENTRY_002: args_in only -> parse_args=True by default.

    When only args_in is provided (no dict_in), parse_args defaults to True.
    context_parser WILL run.
    """
    out = run('arb pipe', args_in=['arg1', 'arg2'])

    mock_pipe.assert_called_once()
    call_args = mock_pipe.call_args
    assert call_args[1]['parse_input'] is True
    assert call_args[1]['context_args'] == ['arg1', 'arg2']


def test_api_parse_args_default_logic_both(mock_pipe):
    """API_ENTRY_003: both args_in and dict_in -> parse_args=True by default.

    When both args_in and dict_in are provided, parse_args defaults to True.
    context_parser WILL run, and dict_in is merged with parser output.
    """
    out = run('arb pipe', args_in=['arg1'], dict_in={'dict_key': 'dict_value'})

    mock_pipe.assert_called_once()
    call_args = mock_pipe.call_args
    assert call_args[1]['parse_input'] is True
    assert call_args[1]['context_args'] == ['arg1']


def test_api_parse_args_default_logic_neither(mock_pipe):
    """API_ENTRY_004: neither args_in nor dict_in -> parse_args=True by default.

    When neither is provided, parse_args defaults to True.
    context_parser WILL run (with empty/None args).
    """
    out = run('arb pipe')

    mock_pipe.assert_called_once()
    call_args = mock_pipe.call_args
    assert call_args[1]['parse_input'] is True
    assert call_args[1]['context_args'] is None


def test_api_parse_args_explicit_true_overrides_dict_in_only(mock_pipe):
    """API_ENTRY_005: parse_args=True explicit overrides default.

    Even with only dict_in, if parse_args=True is explicit,
    context_parser WILL run.
    """
    out = run('arb pipe', parse_args=True, dict_in={'key': 'value'})

    mock_pipe.assert_called_once()
    call_args = mock_pipe.call_args
    assert call_args[1]['parse_input'] is True


def test_api_parse_args_explicit_false_overrides_args_in(mock_pipe):
    """API_ENTRY_006: parse_args=False explicit overrides default.

    Even with args_in, if parse_args=False is explicit,
    context_parser will NOT run.
    """
    out = run('arb pipe', args_in=['arg1'], parse_args=False)

    mock_pipe.assert_called_once()
    call_args = mock_pipe.call_args
    assert call_args[1]['parse_input'] is False


def test_api_groups_none_passed_as_none(mock_pipe):
    """API_ENTRY_007: groups=None is passed as None.

    When groups is None, pipeline.py will apply defaults:
    - groups = ['steps']
    - success_group = 'on_success'
    - failure_group = 'on_failure'
    """
    out = run('arb pipe')

    mock_pipe.assert_called_once()
    call_args = mock_pipe.call_args
    assert call_args[1]['groups'] is None
    assert call_args[1]['success_group'] is None
    assert call_args[1]['failure_group'] is None


def test_api_explicit_groups_passed(mock_pipe):
    """API_ENTRY_008: Explicit groups is passed as-is.

    When groups is explicitly specified:
    - The groups list is passed
    - success_group and failure_group remain None
    - pipeline.py will NOT apply default success/failure handlers
    """
    out = run('arb pipe', groups=['g1', 'g2'])

    mock_pipe.assert_called_once()
    call_args = mock_pipe.call_args
    assert call_args[1]['groups'] == ['g1', 'g2']
    assert call_args[1]['success_group'] is None
    assert call_args[1]['failure_group'] is None


def test_api_explicit_groups_with_success_failure(mock_pipe):
    """API_ENTRY_009: Explicit groups with explicit success/failure.

    When all three are explicitly specified, all are passed as-is.
    """
    out = run('arb pipe',
              groups=['custom-steps'],
              success_group='custom-success',
              failure_group='custom-failure')

    mock_pipe.assert_called_once()
    call_args = mock_pipe.call_args
    assert call_args[1]['groups'] == ['custom-steps']
    assert call_args[1]['success_group'] == 'custom-success'
    assert call_args[1]['failure_group'] == 'custom-failure'


def test_api_single_group_as_list(mock_pipe):
    """API_ENTRY_010: Single group should be in a list."""
    out = run('arb pipe', groups=['only-group'])

    mock_pipe.assert_called_once()
    call_args = mock_pipe.call_args
    assert call_args[1]['groups'] == ['only-group']


def test_api_py_dir_passed_correctly(mock_pipe):
    """API_ENTRY_011: py_dir is passed correctly."""
    out = run('arb pipe', py_dir='/custom/python/dir')

    mock_pipe.assert_called_once()
    call_args = mock_pipe.call_args
    assert call_args[1]['py_dir'] == '/custom/python/dir'


def test_api_loader_passed_correctly(mock_pipe):
    """API_ENTRY_012: loader is passed correctly."""
    out = run('arb pipe', loader='custom.loader.module')

    mock_pipe.assert_called_once()
    call_args = mock_pipe.call_args
    assert call_args[1]['loader'] == 'custom.loader.module'


def test_api_all_parameters_combined(mock_pipe):
    """API_ENTRY_013: All parameters combined in one invocation."""
    out = run(
        pipeline_name='arb pipe',
        args_in=['arg1', 'arg2'],
        parse_args=True,
        dict_in={'dict_key': 'dict_value'},
        groups=['g1', 'g2'],
        success_group='sg',
        failure_group='fg',
        loader='custom.loader',
        py_dir='/my/dir'
    )

    mock_pipe.assert_called_once()
    call_args = mock_pipe.call_args
    assert call_args[1]['name'] == 'arb pipe'
    assert call_args[1]['context_args'] == ['arg1', 'arg2']
    assert call_args[1]['parse_input'] is True
    assert call_args[1]['groups'] == ['g1', 'g2']
    assert call_args[1]['success_group'] == 'sg'
    assert call_args[1]['failure_group'] == 'fg'
    assert call_args[1]['loader'] == 'custom.loader'
    assert call_args[1]['py_dir'] == '/my/dir'


# ============================================================================
# Boundary Condition Tests
# ============================================================================

def test_api_empty_args_in_list(mock_pipe):
    """API_BOUNDARY_001: Empty args_in list vs None.

    Important distinction:
    - args_in=[] (empty list): considered "no args" for parse_args default
    - args_in=None: also considered "no args"

    Both with dict_in will result in parse_args=False by default.
    """
    out = run('arb pipe', args_in=[], dict_in={'key': 'value'})

    mock_pipe.assert_called_once()
    call_args = mock_pipe.call_args
    assert call_args[1]['parse_input'] is False
    assert call_args[1]['context_args'] == []


def test_api_empty_dict_in(mock_pipe):
    """API_BOUNDARY_002: Empty dict_in vs None.

    Empty dict_in {} is still considered "has dict_in" for parse_args default.
    """
    out = run('arb pipe', dict_in={})

    mock_pipe.assert_called_once()
    call_args = mock_pipe.call_args
    assert call_args[1]['parse_input'] is False


def test_api_empty_args_in_without_dict_in(mock_pipe):
    """API_BOUNDARY_003: Empty args_in without dict_in.

    Empty args_in [] without dict_in -> parse_args=True by default.
    """
    out = run('arb pipe', args_in=[])

    mock_pipe.assert_called_once()
    call_args = mock_pipe.call_args
    assert call_args[1]['parse_input'] is True
    assert call_args[1]['context_args'] == []


def test_api_context_object_returned(mock_pipe):
    """API_BOUNDARY_004: run() always returns Context object."""
    from pypyr.context import Context

    out = run('arb pipe')
    assert isinstance(out, Context)
    assert not out.is_in_pipeline_scope


def test_api_context_with_dict_in(mock_pipe):
    """API_BOUNDARY_005: dict_in values are in returned Context."""
    out = run('arb pipe', dict_in={'test_key': 'test_value'})

    assert out['test_key'] == 'test_value'


def test_api_exception_propagates(mock_pipe):
    """API_BOUNDARY_006: API propagates exceptions (CLI catches them).

    Unlike CLI which catches exceptions and returns exit codes,
    pipelinerunner.run() propagates exceptions directly.
    """
    mock_pipe.return_value.run.side_effect = ValueError('test error')

    with pytest.raises(ValueError) as exc_info:
        run('arb pipe')

    assert 'test error' in str(exc_info.value)
    mock_pipe.assert_called_once()
