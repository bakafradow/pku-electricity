#!/usr/bin/env python3

import base64
import os
import random
import sys
from http.cookiejar import MozillaCookieJar
from pathlib import Path

import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding

BASE_URL = "https://xyyelc.pku.edu.cn"
IAAA_URL = "https://iaaa.pku.edu.cn/iaaa"

APP_ID = "XYYelc_2024"
CALLBACK_URL = f"{BASE_URL}/auth/token_validate"

TIMEOUT = 10


def encrypt_password(session, password):
  response = session.get(
      f"{IAAA_URL}/getPublicKey.do",
      headers={
          "Referer": f"{IAAA_URL}/oauth.jsp",
          "X-Requested-With": "XMLHttpRequest",
      },
      timeout=TIMEOUT,
  )
  response.raise_for_status()

  result = response.json()

  if not result.get("success") or not result.get("key"):
    raise RuntimeError("Failed to retrieve IAAA RSA public key")

  key_version = result.get("version")
  if not isinstance(key_version, str) or not key_version:
    raise RuntimeError("IAAA RSA public key is missing its version")

  public_key = serialization.load_pem_public_key(
      result["key"].encode("utf-8")
  )

  ciphertext = public_key.encrypt(
      password.encode("utf-8"),
      padding.PKCS1v15(),
  )

  return base64.b64encode(ciphertext).decode("ascii"), key_version


def login(username, password, cookie_file):
  session = requests.Session()
  session.headers.update({
      "User-Agent": (
          "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:155.0) "
          "Gecko/20100101 Firefox/155.0"
      )
  })

  session.cookies = MozillaCookieJar(str(cookie_file))

  # 1. Initialize application session.
  response = session.get(
      f"{BASE_URL}/electricity/remain",
      timeout=TIMEOUT,
  )
  response.raise_for_status()

  # 2. Initialize IAAA authentication.
  response = session.post(
      f"{IAAA_URL}/oauth.jsp",
      data={
          "appID": APP_ID,
          "redirectUrl": CALLBACK_URL,
      },
      headers={"Referer": f"{BASE_URL}/"},
      timeout=TIMEOUT,
  )
  response.raise_for_status()

  # 3. Obtain authentication token.
  enc_password, key_version = encrypt_password(session, password)

  response = session.post(
      f"{IAAA_URL}/oauthlogin.do",
      data={
          "appid": APP_ID,
          "redirUrl": CALLBACK_URL,
          "userName": username,
          "password": enc_password,
          "keyVersion": key_version,
          "randCode": "",
          "smsCode": "",
          "otpCode": "",
      },
      headers={
          "Referer": f"{IAAA_URL}/oauth.jsp",
          "Origin": "https://iaaa.pku.edu.cn",
          "X-Requested-With": "XMLHttpRequest",
      },
      timeout=TIMEOUT,
      allow_redirects=False,
  )
  response.raise_for_status()

  result = response.json()

  if not result.get("success") or not result.get("token"):
    raise RuntimeError(
        f"IAAA rejected login: "
        f"{result.get('errors', 'Unknown error')}"
    )

  # 4. Exchange token for application session.
  response = session.get(
      CALLBACK_URL,
      params={
          "_rand": f"{random.random():.10f}",
          "token": result["token"],
      },
      headers={"Referer": f"{IAAA_URL}/oauth.jsp"},
      timeout=TIMEOUT,
  )
  response.raise_for_status()

  # 5. Verify access to the actual target page.
  response = session.get(
      f"{BASE_URL}/electricity/remain",
      headers={"Referer": f"{BASE_URL}/index"},
      timeout=TIMEOUT,
  )
  response.raise_for_status()

  fields = ("楼栋", "楼层", "房间", "余量(度)")

  if not all(field in response.text for field in fields):
    raise RuntimeError(
        "IAAA token obtained, but electricity session is invalid"
    )

  # 6. Persist cookies in curl-compatible Netscape format.
  session.cookies.save(
      ignore_discard=True,
      ignore_expires=False,
  )

  # Fix the empty expiration field
  lines = cookie_file.read_text().splitlines()

  for i, line in enumerate(lines):
    fields = line.split("\t")

    if len(fields) == 7 and fields[4] == "":
      fields[4] = "0"
      lines[i] = "\t".join(fields)

  cookie_file.write_text("\n".join(lines) + "\n")
  cookie_file.chmod(0o600)


def main():
  if len(sys.argv) != 2:
    sys.exit(f"Usage: {sys.argv[0]} <cookie-file>")

  os.umask(0o077)

  try:
    login(
        os.environ["PKU_USERNAME"],
        os.environ["PKU_PASSWORD"],
        Path(sys.argv[1]),
    )
  except requests.RequestException:
    sys.exit("Login failed: HTTP or network error")
  except (RuntimeError, ValueError, KeyError, OSError) as exc:
    sys.exit(f"Login failed: {exc}")


if __name__ == "__main__":
  main()
