import os
import unittest
from unittest.mock import patch

from mor_schedule import web_settings


class TestServerPort(unittest.TestCase):
    def test_default_port(self):
        with patch.dict(os.environ, clear=True):
            self.assertEqual(web_settings.server_port(), 8080)

    def test_environment_port(self):
        with patch.dict(os.environ, PORT="9000"):
            self.assertEqual(web_settings.server_port(), 9000)
