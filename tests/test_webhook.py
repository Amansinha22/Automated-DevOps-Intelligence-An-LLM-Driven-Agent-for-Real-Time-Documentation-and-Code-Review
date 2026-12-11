import hashlib
import hmac
import json
from app.security import validate_signature
from app.patches import format_patches


def test_valid_signature():
    body = b'{"hello":"world"}'
    digest = hmac.new(b"secret", body, hashlib.sha256).hexdigest()
    assert validate_signature(body, f"sha256={digest}", "secret")


def test_invalid_signature():
    assert not validate_signature(b"body", "sha256=abc", "secret")
    assert not validate_signature(b"body", None, "secret")
    assert not validate_signature(b"body", "sha256=abc", "")


def test_patch_formatting():
    patch = format_patches([{"filename": "src/api.py", "status": "modified", "patch": "@@ -1 +1 @@\n-old\n+new"}])
    assert "src/api.py" in patch
    assert "+new" in patch


def test_binary_patch():
    assert "Patch unavailable" in format_patches([{"filename": "asset.png"}])
