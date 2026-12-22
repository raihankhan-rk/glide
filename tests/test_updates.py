from base64 import b64decode, b64encode
from pathlib import Path
import tomllib
from types import SimpleNamespace
from xml.etree import ElementTree as ET

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import pytest

from glide import updates
from sign_update import appcast


def test_signed_update_matches_release_and_rejects_modified_bytes(tmp_path):
    project = tomllib.loads(Path("pyproject.toml").read_text())
    mac = project["tool"]["glide"]["mac"]
    key = Ed25519PrivateKey.generate()
    public = key.public_key()
    image = tmp_path / "Glide-macOS-arm64.dmg"
    image.write_bytes(b"test image")
    with pytest.raises(ValueError, match="public key"):
        appcast(project, key, image, "Test")
    mac["update-public-key"] = b64encode(public.public_bytes_raw()).decode()
    feed = appcast(project, key, image, "Fix A & B < C")
    content, trailer = feed.split(b"<!-- sparkle-signatures:\n")
    signature, length, end = trailer.splitlines()
    assert length == f"length: {len(content)}".encode() and end == b"-->"
    signed = b64decode(signature.removeprefix(b"edSignature: "), validate=True)
    public.verify(signed, content)
    with pytest.raises(InvalidSignature):
        public.verify(signed, content.replace(b"Fix", b"Add"))

    ns = "{http://www.andymatuschak.org/xml-namespaces/sparkle}"
    channel = ET.fromstring(feed).find("channel")
    assert channel.findtext(ns + "bundleIdentifier") == mac["bundle-id"]
    item = channel.find("item")
    assert item.findtext("description").startswith("Fix A & B < C")
    assert item.findtext(ns + "version") == str(mac["build"])
    version = project["project"]["version"]
    assert item.findtext(ns + "shortVersionString") == version
    enclosure = item.find("enclosure")
    assert enclosure.get("url") == f"{mac['releases']}/download/v{version}/{image.name}"
    assert int(enclosure.get("length")) == image.stat().st_size
    archive_signature = b64decode(enclosure.get(ns + "edSignature"))
    public.verify(archive_signature, image.read_bytes())
    with pytest.raises(InvalidSignature):
        public.verify(archive_signature, b"other data")


def test_relaunch_waits_for_work_and_newly_connected_phones():
    controller = SimpleNamespace(
        task=None,
        pending=None,
        listening=False,
        on_call=False,
        call=None,
        recording=None,
        installing=None,
        mic_test=None,
    )
    fields = tuple(vars(controller))
    controller.bar = SimpleNamespace(edit=SimpleNamespace(text=lambda: "Open my"))
    assert not updates.idle(controller)
    assert "draft" in updates.wait_reason(controller)
    controller.bar.edit.text = lambda: ""
    assert updates.idle(controller)
    for field in fields:
        before = getattr(controller, field)
        value = object()
        if field == "recording":
            value = []  # An Echo recording can still be empty.
        if field == "call":
            value = SimpleNamespace(live=lambda: True)
        setattr(controller, field, value)
        assert not updates.idle(controller), field
        setattr(controller, field, before)
    assert updates.idle(controller)
