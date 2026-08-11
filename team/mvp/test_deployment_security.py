from __future__ import annotations

import unittest

from deployment_security import access_password, password_matches, server_api_key


class DeploymentSecurityTests(unittest.TestCase):
    def test_server_key_prefers_deepseek_and_never_requires_a_widget(self) -> None:
        environ = {
            "DEEPSEEK_API_KEY": "  server-deepseek-key  ",
            "OPENAI_API_KEY": "server-openai-key",
        }
        self.assertEqual("server-deepseek-key", server_api_key(environ))

    def test_server_key_falls_back_to_openai(self) -> None:
        self.assertEqual(
            "server-openai-key",
            server_api_key({"OPENAI_API_KEY": "server-openai-key"}),
        )

    def test_optional_access_password_and_constant_time_match(self) -> None:
        self.assertEqual("friend-pass", access_password({"APP_ACCESS_PASSWORD": " friend-pass "}))
        self.assertTrue(password_matches("friend-pass", "friend-pass"))
        self.assertFalse(password_matches("wrong", "friend-pass"))
        self.assertFalse(password_matches("", ""))


if __name__ == "__main__":
    unittest.main()
