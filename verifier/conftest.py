# -*- coding: utf-8 -*-
"""Pytest bootstrap for the logic verifier.

Loads the target Django project (workspace/ or solution/) selected via the
PROJECT_DIR env var, creates a throwaway test database (test_tickets) on the
same Postgres instance, and wipes business tables between tests.

Usage (from verifier/):
    PROJECT_DIR=../workspace python -m pytest test_api.py -v
"""
import os
import sys

import pytest

PROJECT_DIR = os.environ.get('PROJECT_DIR')
if not PROJECT_DIR:
    pytest.exit('PROJECT_DIR env var is required, e.g. PROJECT_DIR=../workspace', 2)
PROJECT_DIR = os.path.abspath(PROJECT_DIR)
if not os.path.isfile(os.path.join(PROJECT_DIR, 'manage.py')):
    pytest.exit('PROJECT_DIR is not a Django project: {}'.format(PROJECT_DIR), 2)

sys.path.insert(0, PROJECT_DIR)
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402
from django.test.utils import setup_test_environment, teardown_test_environment  # noqa: E402


@pytest.fixture(scope='session', autouse=True)
def test_database():
    """Create the test database once for the whole session."""
    setup_test_environment()
    old_db_name = connection.settings_dict['NAME']
    connection.creation.create_test_db(verbosity=1, autoclobber=True)
    yield
    connection.creation.destroy_test_db(old_db_name, verbosity=0)
    teardown_test_environment()


@pytest.fixture(autouse=True)
def isolate_business_tables():
    """Each test starts with empty business tables (no wrapping transaction)."""
    from tickets.models import Member
    Member.objects.all().delete()
    yield
    Member.objects.all().delete()  # cascades to tickets and status events
