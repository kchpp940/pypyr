"""cli entry point for pipeline runner.

Parse command line arguments in, invoke pipelinerunner.

This module separates concerns between:
- CLI argument parsing (get_args, get_parser)
- Configuration preparation (parsed_args_to_cli_config)
- Execution setup (initialize_runtime)
- Error handling and exit code mapping (handle_execution_error, main)
"""
import argparse
import signal
import sys
import textwrap
import traceback

from pypyr.config import config
import pypyr.log.logger
import pypyr.pipelinerunner
import pypyr.version
from pypyr.execution import (
    CliConfig,
    ExitResult,
    get_exception_exit_code,
    should_print_traceback,
    EXIT_CODE_SUCCESS,
    EXIT_CODE_KEYBOARD_INTERRUPT,
    EXIT_CODE_ERROR,
)


def main(args=None):
    """Entry point for pypyr cli.

    The setup_py entry_point wraps this in sys.exit already so this effectively
    becomes sys.exit(main()).
    The __main__ entry point similarly wraps sys.exit().

    This is the coordination function that:
    1. Parses CLI arguments
    2. Initializes runtime (config, logging)
    3. Executes the pipeline
    4. Handles errors and maps to exit codes

    Returns:
        int: Exit code (0 for success, non-zero for failure).
    """
    if args is None:
        args = sys.argv[1:]

    parsed_args = get_args(args)
    cli_config = parsed_args_to_cli_config(parsed_args)

    try:
        initialize_runtime(cli_config)
        run_pipeline(cli_config)
        return EXIT_CODE_SUCCESS
    except KeyboardInterrupt as e:
        return handle_keyboard_interrupt()
    except Exception as e:
        return handle_execution_error(e, cli_config.log_level)


def parsed_args_to_cli_config(parsed_args) -> CliConfig:
    """Convert parsed argparse Namespace to CliConfig.

    This coordination function transforms the parsed CLI arguments into
    a typed CliConfig data structure, separating the parsing concern from
    the configuration usage concern.

    Args:
        parsed_args: The argparse.Namespace from get_args().

    Returns:
        CliConfig: Typed configuration object for CLI execution.
    """
    return CliConfig(
        pipeline_name=parsed_args.pipeline_name,
        context_args=parsed_args.context_args,
        log_level=parsed_args.log_level,
        log_path=parsed_args.log_path,
        groups=parsed_args.groups,
        success_group=parsed_args.success_group,
        failure_group=parsed_args.failure_group,
        py_dir=parsed_args.py_dir,
    )


def initialize_runtime(cli_config: CliConfig) -> None:
    """Initialize the pypyr runtime environment.

    This coordination function handles:
    1. Config initialization
    2. Logger setup

    This separates the runtime initialization concern from the actual
    pipeline execution concern.

    Args:
        cli_config (CliConfig): The CLI configuration containing log settings.
    """
    config.init()
    pypyr.log.logger.set_root_logger(
        log_level=cli_config.log_level,
        log_path=cli_config.log_path
    )


def run_pipeline(cli_config: CliConfig) -> None:
    """Execute the pipeline using the CLI configuration.

    This coordination function translates the CliConfig into the parameters
    expected by pipelinerunner.run(), separating the CLI configuration concern
    from the API execution concern.

    Args:
        cli_config (CliConfig): The CLI configuration.

    Raises:
        Exception: Any exception from pipeline execution is propagated.
    """
    pypyr.pipelinerunner.run(
        pipeline_name=cli_config.pipeline_name,
        args_in=cli_config.context_args,
        parse_args=True,
        groups=cli_config.groups,
        success_group=cli_config.success_group,
        failure_group=cli_config.failure_group,
        py_dir=cli_config.py_dir
    )


def handle_keyboard_interrupt() -> int:
    """Handle KeyboardInterrupt and return appropriate exit code.

    This coordination function separates the signal handling concern from
    the main execution flow.

    Shell standard is 128 + signum = 130 (SIGINT = 2).

    Returns:
        int: Exit code for keyboard interrupt (130).
    """
    sys.stdout.write("\n")
    return EXIT_CODE_KEYBOARD_INTERRUPT


def handle_execution_error(exception: Exception, log_level: int | None) -> int:
    """Handle execution errors and return appropriate exit code.

    This coordination function:
    1. Maps exception to exit code
    2. Prints error message to stderr
    3. Prints traceback if log_level < 10

    This separates the error handling concern from the main execution flow.

    Args:
        exception (Exception): The exception that occurred.
        log_level (int | None): The configured log level.

    Returns:
        int: Exit code for the error (typically 255).
    """
    exit_code = get_exception_exit_code(exception)

    sys.stderr.write("\n")
    sys.stderr.write(f"\033[91m{type(exception).__name__}: {str(exception)}\033[0;0m")
    sys.stderr.write("\n")

    if should_print_traceback(log_level):
        traceback.print_exc()

    return exit_code

# region cli args


def get_args(args):
    """Parse arguments passed in from shell."""
    return get_parser().parse_args(args)


def get_parser():
    """Return ArgumentParser for pypyr cli."""
    parser = argparse.ArgumentParser(
        allow_abbrev=True,
        description='pypyr pipeline runner',
        formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument('pipeline_name',
                        help=wrap('Name of pipeline to run. Don`t add the '
                                  '.yaml at the end.'))
    parser.add_argument(dest='context_args',
                        nargs='*',
                        default=None,
                        help=wrap('Initialize context with this. Parsed by '
                                  'the pipeline\'s context_parser function.\n'
                                  'Separate multiple args with spaces.'))
    parser.add_argument('--groups', dest='groups',
                        nargs='*',
                        default=None,
                        help=wrap(
                            'Step-Groups to run. defaults to "steps".\n'
                            'You probably want to order --groups AFTER the '
                            'pipeline name and context positional args. e.g\n'
                            'pypyr pipename context --groups group1 group2\n'
                            'If you prefer putting them before, use a -- to '
                            'separate groups from the pipeline name, e.g\n'
                            'pypyr --groups group1 group2 -- pipename context')
                        )
    parser.add_argument('--success', dest='success_group', default=None,
                        help=wrap(
                            'Step-Group to run on successful completion of '
                            'pipeline.\n'
                            'Defaults to "on_success"'))
    parser.add_argument('--failure', dest='failure_group', default=None,
                        help=wrap(
                            'Step-Group to run on error completion of '
                            'pipeline.\n'
                            'Defaults to "on_failure"'))
    parser.add_argument('--dir', dest='py_dir',
                        default=config.cwd,
                        help=wrap('Load custom python modules from this '
                                  'directory.\n'
                                  'Defaults to cwd (the current dir).'))
    parser.add_argument('--log', '--loglevel', dest='log_level', type=int,
                        default=None,
                        help=wrap(
                            'Integer log level. Defaults to 25 (NOTIFY).\n'
                            '10=DEBUG \n'
                            '20=INFO\n'
                            '25=NOTIFY\n'
                            '30=WARNING\n'
                            '40=ERROR\n'
                            '50=CRITICAL\n'
                            'Log Level < 10 gives full traceback on errors.'))
    parser.add_argument('--logpath', dest='log_path',
                        help=wrap(
                            'Log-file path. Append log output to this path.'))
    parser.add_argument('--version', action='version',
                        help='Echo version number.',
                        version=f'{pypyr.version.get_version()}')
    return parser


def wrap(text, **kwargs):
    """Wrap lines in argparse so they align nicely in 2 columns.

    Default width is 70.

    With gratitude to paul.j3 https://bugs.python.org/issue12806
    """
    text = text.splitlines()
    text = [textwrap.fill(line, **kwargs) for line in text]
    return '\n'.join(text)

# endregion cli args
