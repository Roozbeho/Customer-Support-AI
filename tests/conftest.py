import pytest


def pytest_addoption(parser):
    parser.addoption("--require-no-skips", action="store_true", help="Fail on any skipped test.")


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session, exitstatus):
    reporter = session.config.pluginmanager.getplugin("terminalreporter")
    if (
        exitstatus == pytest.ExitCode.OK
        and session.config.getoption("--require-no-skips")
        and reporter is not None
        and reporter.stats.get("skipped")
    ):
        session.exitstatus = pytest.ExitCode.TESTS_FAILED
