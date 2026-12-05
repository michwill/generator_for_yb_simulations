"""Keep the full-record array check opt-in; its fit check always runs."""
import pytest


def pytest_addoption(parser):
    parser.addoption('--run-slow', action='store_true', help='include full-record path hashing')


def pytest_configure(config):
    config.addinivalue_line('markers', 'slow: full-record array checks')


def pytest_collection_modifyitems(config, items):
    if not config.getoption('--run-slow'):
        for item in items:
            if 'slow' in item.keywords:
                item.add_marker(pytest.mark.skip(reason='use --run-slow for full-record arrays'))
