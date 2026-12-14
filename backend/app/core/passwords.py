import base64
import hashlib
import hmac
import os
import re

_N, _R, _P = 2 ** 14, 8, 1
_POLICY = re.compile(r"^(?=.*[A-Za-z])(?=.*\d).{10,128}$")


def validate_password_strength(pw: str) -> None:
    if not _POLICY.match(pw):
        raise ValueError("Password must be 10-128 characters and include a letter and a number")


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    b = lambda x: base64.b64encode(x).decode()
    return f"scrypt${_N}${_R}${_P}${b(salt)}${b(dk)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, dk = stored.split("$")
        expected = base64.b64decode(dk)
        got = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), dklen=len(expected))
        return hmac.compare_digest(got, expected)
    except Exception:
        return False


DUMMY_HASH = hash_password("dummy-password-for-timing-1")  # equalises timing for unknown emails
