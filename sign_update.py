"""Sign the Apple Silicon release and generate its Sparkle feed on a trusted host."""

import argparse
from base64 import b64decode, b64encode
import os
from pathlib import Path
import tomllib
from xml.etree import ElementTree as ET

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def signature(key, data):
    return b64encode(key.sign(data)).decode("ascii")


def appcast(project, key, image, notes):
    mac = project["tool"]["glide"]["mac"]
    if key.public_key().public_bytes_raw() != b64decode(mac["update-public-key"], validate=True):
        raise ValueError("Signing key does not match the public key in the Mac app")
    version = project["project"]["version"]
    url = f"{mac['releases']}/download/v{version}/{image.name}"
    archive = image.read_bytes()
    rss = ET.Element(
        "rss",
        {"version": "2.0", "xmlns:sparkle": "http://www.andymatuschak.org/xml-namespaces/sparkle"},
    )
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "Glide for Apple Silicon"
    ET.SubElement(channel, "sparkle:bundleIdentifier").text = mac["bundle-id"]
    item = ET.SubElement(channel, "item")
    ET.SubElement(item, "title").text = f"Glide {version}"
    ET.SubElement(item, "sparkle:version").text = str(mac["build"])
    ET.SubElement(item, "sparkle:shortVersionString").text = version
    ET.SubElement(item, "sparkle:minimumSystemVersion").text = mac["minimum-system"]
    ET.SubElement(
        item, "description", {"sparkle:format": "plain-text"}
    ).text = (
        f"{notes.strip()}\n\nInstall Update will download the update and relaunch Glide when idle."
    )
    ET.SubElement(
        item,
        "enclosure",
        {
            "url": url,
            "length": str(len(archive)),
            "type": "application/octet-stream",
            "sparkle:edSignature": signature(key, archive),
        },
    )
    ET.indent(rss)
    content = ET.tostring(rss, encoding="utf-8", xml_declaration=True) + b"\n"
    # Sparkle signs the exact bytes before its trailing signature comment.
    trailer = f"<!-- sparkle-signatures:\nedSignature: {signature(key, content)}\nlength: {len(content)}\n-->\n"
    return content + trailer.encode("ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path("dist"))
    parser.add_argument("--notes", required=True, help="Short plain-text summary shown in Glide")
    args = parser.parse_args()
    config = tomllib.loads(Path(__file__).with_name("pyproject.toml").read_text())
    private_key = Ed25519PrivateKey.from_private_bytes(
        b64decode(os.environ["GLIDE_UPDATE_SIGNING_KEY"], validate=True)
    )
    dmg = args.directory / "Glide-macOS-arm64.dmg"
    feed = appcast(config, private_key, dmg, args.notes)
    (args.directory / "appcast.xml").write_bytes(feed)
