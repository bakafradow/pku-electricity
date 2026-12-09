import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

import login


class LoginTests(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    cls.private_key = rsa.generate_private_key(
        public_exponent=65537, key_size=2048
    )
    cls.public_key = cls.private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")

  def setUp(self):
    tmp = tempfile.TemporaryDirectory()
    self.addCleanup(tmp.cleanup)
    self.cookie_file = Path(tmp.name) / "cookies.txt"
    self.session = self.enterContext(patch.object(login.requests, "Session"))()

  def key_response(self, **fields):
    return Mock(json=Mock(return_value={
        "success": True, "key": self.public_key, **fields,
    }))

  def test_password_is_submitted_with_its_key_version(self):
    password = "fixture-only!+密码"
    key_version = "test-version-202612"
    self.session.get.side_effect = [
        Mock(),
        self.key_response(version=key_version),
        Mock(),
        Mock(text="楼栋 楼层 房间 余量(度)"),
    ]

    def post(url, *, data, **kwargs):
      if url == f"{login.IAAA_URL}/oauth.jsp":
        return Mock()
      self.assertEqual(url, f"{login.IAAA_URL}/oauthlogin.do")
      if data.get("keyVersion") != key_version:
        return Mock(json=Mock(return_value={
            "success": False,
            "errors": {"code": "E01", "msg": "User ID or Password is NOT correct."},
        }))
      plaintext = self.private_key.decrypt(
          base64.b64decode(data["password"], validate=True),
          padding.PKCS1v15(),
      )
      self.assertEqual(plaintext, password.encode("utf-8"))
      return Mock(json=Mock(return_value={"success": True, "token": "fixture"}))

    self.session.post.side_effect = post
    login.login("fixture-user", password, self.cookie_file)
    callback = self.session.get.call_args_list[2]
    self.assertEqual(callback.args, (login.CALLBACK_URL,))
    self.assertEqual(callback.kwargs["params"]["token"], "fixture")
    self.assertTrue(self.cookie_file.is_file())

  def test_missing_key_version_stops_before_password_submission(self):
    self.session.get.side_effect = [Mock(), self.key_response()]
    self.session.post.side_effect = [
        Mock(),
        Mock(json=Mock(return_value={"success": False})),
    ]

    with self.assertRaisesRegex(RuntimeError, "missing its version"):
      login.login("fixture-user", "fixture-password", self.cookie_file)

    self.session.post.assert_called_once()
    self.assertFalse(self.cookie_file.exists())
