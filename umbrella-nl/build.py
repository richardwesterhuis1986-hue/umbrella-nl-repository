#!/usr/bin/env python3
"""Build a Dutch Umbrella Kodi repository from the official upstream source."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import shutil
import sys
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
BUILD_ROOT = ROOT if (ROOT / "translation-overrides.json").is_file() else ROOT / "umbrella-nl"
OVERRIDES_FILE = BUILD_ROOT / "translation-overrides.json"
SUPPLEMENTAL_PO_FILE = BUILD_ROOT / "settings-translations.po"
ADDON_ID = "plugin.video.umbrella"
REPOSITORY_ID = "repository.umbrella.nl"
REPOSITORY_VERSION = "1.0.0"


def read_po_fields(block: str) -> dict[str, str]:
    """Read PO fields, including multiline quoted values."""
    lines = block.splitlines()
    fields: dict[str, str] = {}
    i = 0
    while i < len(lines):
        match = re.match(r"^(msgctxt|msgid_plural|msgid|msgstr(?:\[\d+\])?)\s+(.*)$", lines[i])
        if not match:
            i += 1
            continue
        key, value_text = match.group(1), match.group(2).strip()
        try:
            value = ast.literal_eval(value_text)
        except (SyntaxError, ValueError):
            i += 1
            continue
        i += 1
        while i < len(lines) and lines[i].lstrip().startswith('"'):
            try:
                value += ast.literal_eval(lines[i].strip())
            except (SyntaxError, ValueError) as exc:
                raise ValueError(f"Invalid PO continuation at line {i + 1}") from exc
            i += 1
        fields[key] = value
    return fields


def po_quote(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def replace_msgstr(block: str, translated: str) -> str:
    """Replace one msgstr field without rewriting surrounding translator comments."""
    lines = block.splitlines()
    for i, line in enumerate(lines):
        if re.match(r"^msgstr(?:\[\d+\])?\s+", line):
            lines[i] = "msgstr " + po_quote(translated)
            j = i + 1
            while j < len(lines) and lines[j].lstrip().startswith('"'):
                del lines[j]
            return "\n".join(lines)
    return block


def placeholders(value: str) -> Counter:
    tokens = re.findall(r"%(?:\d+\$)?[0-9.+\-#]*[sdif]", value)
    tokens += re.findall(r"\{[A-Za-z_][A-Za-z0-9_]*\}", value)
    return Counter(tokens)


def apply_translations(po_text: str, overrides: list[dict]) -> tuple[str, dict]:
    """Apply exact ID+English-text matches; never overwrite existing translations."""
    by_key = {(x["context"], x["msgid"]): x["msgstr"] for x in overrides}
    found: set[tuple[str, str]] = set()
    changed = 0
    output = []

    for block in re.split(r"(\n\s*\n)", po_text):
        fields = read_po_fields(block)
        if not fields.get("msgid") or not fields.get("msgctxt"):
            output.append(block)
            continue

        key = (fields["msgctxt"], fields["msgid"])
        target = by_key.get(key)
        if target is None:
            output.append(block)
            continue

        found.add(key)
        if fields.get("msgstr"):
            output.append(block)
            continue

        if placeholders(fields["msgid"]) != placeholders(target):
            raise ValueError(f"Placeholder mismatch for {key[0]}: {fields['msgid']}")

        for tag in ("[B]", "[/B]", "[I]", "[/I]", "[COLOR", "[/COLOR]"):
            if fields["msgid"].count(tag) != target.count(tag):
                raise ValueError(f"Kodi markup mismatch for {key[0]}: {fields['msgid']}")

        output.append(replace_msgstr(block, target))
        changed += 1

    stale = len(set(by_key) - found)
    return "".join(output), {
        "overrides_available": len(by_key),
        "overrides_applied": changed,
        "stale_overrides": stale,
    }


def apply_supplemental_translations(po_text: str, supplemental_text: str) -> tuple[str, dict]:
    """Merge additional translated Kodi IDs without replacing upstream translations."""
    blocks = re.split(r"(\n\s*\n)", po_text)
    existing_keys: set[tuple[str, str]] = set()
    for block in blocks:
        fields = read_po_fields(block)
        if fields.get("msgctxt") and fields.get("msgid"):
            existing_keys.add((fields["msgctxt"], fields["msgid"]))

    additions: list[str] = []
    replaced = 0
    supplemental_entries = 0
    for block in re.split(r"\n\s*\n", supplemental_text):
        fields = read_po_fields(block)
        context, msgid, translated = (
            fields.get("msgctxt"), fields.get("msgid"), fields.get("msgstr")
        )
        if not context or not msgid or not translated:
            continue
        supplemental_entries += 1
        key = (context, msgid)
        if key in existing_keys:
            # Never overwrite an existing upstream Dutch translation.
            continue
        additions.append(block.strip())
        existing_keys.add(key)

    merged = po_text.rstrip()
    if additions:
        merged += "\n\n" + "\n\n".join(additions) + "\n"
    else:
        merged += "\n"

    return merged, {
        "supplemental_entries_available": supplemental_entries,
        "supplemental_entries_added": len(additions),
        "untranslated_entries": count_untranslated_entries(merged),
    }


def count_untranslated_entries(po_text: str) -> int:
    """Count non-empty Kodi msgid entries that lack a translated msgstr."""
    untranslated = 0
    for block in re.split(r"\n\s*\n", po_text):
        fields = read_po_fields(block)
        msgid = fields.get("msgid", "")
        if not msgid or not fields.get("msgctxt"):
            continue
        plural_keys = [key for key in fields if re.fullmatch(r"msgstr\[\d+\]", key)]
        if plural_keys:
            translated = all(bool(fields[key]) for key in plural_keys)
        else:
            translated = bool(fields.get("msgstr"))
        if not translated:
            untranslated += 1
    return untranslated


def read_supplemental_id_map(supplemental_text: str) -> dict[str, str]:
    """Return user-facing label text to Kodi string-ID mappings."""
    mapping: dict[str, str] = {}
    for block in re.split(r"\n\s*\n", supplemental_text):
        fields = read_po_fields(block)
        context = fields.get("msgctxt", "")
        msgid = fields.get("msgid", "")
        if context.startswith("#") and context[1:].isdigit() and msgid:
            mapping[msgid] = context[1:]
    return mapping


def localize_settings_xml(xml_text: str, supplemental_text: str) -> tuple[str, int]:
    """Add translated label IDs to settings option values while preserving stored values."""
    label_ids = read_supplemental_id_map(supplemental_text)
    changed = 0

    def replace_option(match: re.Match) -> str:
        nonlocal changed
        attributes, value = match.group(1), match.group(2)
        if re.search(r"\blabel\s*=", attributes):
            return match.group(0)
        label_id = label_ids.get(value.strip())
        if not label_id:
            return match.group(0)
        changed += 1
        return '<option{} label="{}">{}</option>'.format(
            attributes, label_id, value
        )

    localized = re.sub(
        r"<option\b([^>]*)>([\s\S]*?)</option>",
        replace_option,
        xml_text,
    )
    ET.fromstring(localized)
    return localized, changed


def localize_context_menu_labels(xml_text: str, supplemental_text: str) -> tuple[str, int]:
    """Replace hard-coded English add-on context labels with $ADDON language IDs."""
    label_ids = read_supplemental_id_map(supplemental_text)
    changed = 0

    def replace_label(match: re.Match) -> str:
        nonlocal changed
        prefix, text, suffix = match.groups()
        label_id = label_ids.get(text.strip())
        if not label_id:
            raise ValueError("Missing Dutch context-menu translation for: {}".format(text))
        changed += 1
        return "{}$ADDON[{} {}]{}".format(prefix, ADDON_ID, label_id, suffix)

    localized = re.sub(
        r"(<label>\$INFO\[Window\(home\)\.Property\(context\.umbrella\.showUmbrella\)\])([^<]*)(</label>)",
        replace_label,
        xml_text,
    )
    ET.fromstring(localized)
    return localized, changed


def localize_addon_metadata(xml_text: str) -> str:
    """Add Kodi-compliant metadata in en_GB and nl_NL without altering upstream fields."""
    root = ET.fromstring(xml_text)
    metadata = root.find("./extension[@point='xbmc.addon.metadata']")
    if metadata is None:
        raise ValueError("Could not locate xbmc.addon.metadata in upstream addon.xml")

    # Kodi's add-on rules require en_GB metadata. Preserve existing source text,
    # including generic en, and add the en_GB variant only where absent.
    for field in ("summary", "description", "disclaimer"):
        if metadata.find(f"{field}[@lang='en_GB']") is None:
            source = metadata.find(f"{field}[@lang='en']")
            if source is not None:
                localized = ET.Element(field, {"lang": "en_GB"})
                localized.text = source.text
                metadata.insert(list(metadata).index(source) + 1, localized)

    dutch_values = {
        "summary": "[B]Umbrella[/B] - Wij hosten geen van de gestreamde inhoud",
        "description": (
            "[B]Umbrella[/B][CR]Deze add-on maakt geen deel uit van Kodi Media Centre. "
            "Vraag geen ondersteuning voor deze add-on via de officiële Kodi-ondersteuningskanalen."
            "[CR]De auteur host geen inhoud in deze add-on en aanvaardt geen verantwoordelijkheid "
            "voor gevonden inhoud. We weten niets over een laboratorium in Raccoon City. "
            "Umbrella is geen echte paraplu en beschermt je niet tegen regen."
        ),
        "disclaimer": (
            "De auteur van deze add-on host geen van de gevonden inhoud en heeft geen banden met "
            "de aanbieders van deze inhoud. Deze add-on zoekt alleen op websites naar inhoud. "
            "Gebruik op eigen risico!"
        ),
    }
    for field, value in dutch_values.items():
        if metadata.find(f"{field}[@lang='nl_NL']") is None:
            node = ET.Element(field, {"lang": "nl_NL"})
            node.text = value
            metadata.append(node)

    return ET.tostring(root, encoding="unicode")




def bump_patch_version(version: str) -> str:
    parts = version.split(".")
    if len(parts) != 3 or not all(part.isdigit() for part in parts):
        raise ValueError(f"Unsupported upstream add-on version: {version!r}")
    patch = int(parts[2]) + 1
    parts[2] = str(patch).zfill(max(len(parts[2]), len(str(patch))))
    return ".".join(parts)

def version_tuple(version: str) -> tuple[int, int, int]:
    parts = version.split(".")
    if len(parts) != 3 or not all(part.isdigit() for part in parts):
        raise ValueError(f"Unsupported add-on version: {version!r}")
    return tuple(int(part) for part in parts)


def select_localized_version(
    upstream_version: str,
    previous_version: str = "",
    previous_fingerprint: str = "",
    current_fingerprint: str = "",
) -> str:
    """Bump Kodi's version whenever upstream, translations or builder code changes."""
    candidate = bump_patch_version(upstream_version)
    if not previous_version:
        return candidate
    if (
        previous_fingerprint
        and current_fingerprint
        and previous_fingerprint == current_fingerprint
    ):
        return max((candidate, previous_version), key=version_tuple)
    if version_tuple(candidate) > version_tuple(previous_version):
        return candidate
    return bump_patch_version(previous_version)


def create_build_fingerprint(
    upstream_sha: str,
    upstream_version: str,
    upstream_po: bytes,
) -> dict[str, str]:
    """Fingerprint every input that can change the localized add-on package."""
    overrides_bytes = OVERRIDES_FILE.read_bytes()
    builder_bytes = Path(__file__).read_bytes()
    supplemental_bytes = SUPPLEMENTAL_PO_FILE.read_bytes() if SUPPLEMENTAL_PO_FILE.is_file() else b""
    components = {
        "upstream_commit": upstream_sha,
        "upstream_version": upstream_version,
        "upstream_po_sha256": hashlib.sha256(upstream_po).hexdigest(),
        "translations_sha256": hashlib.sha256(overrides_bytes).hexdigest(),
        "builder_sha256": hashlib.sha256(builder_bytes).hexdigest(),
        "supplemental_po_sha256": hashlib.sha256(supplemental_bytes).hexdigest(),
    }
    encoded = json.dumps(components, sort_keys=True, separators=(",", ":")).encode("utf-8")
    components["build_fingerprint"] = hashlib.sha256(encoded).hexdigest()
    return components


def zip_directory(source: Path, destination: Path, top_level: str) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=8) as archive:
        for path in sorted(source.rglob("*")):
            if not path.is_file():
                continue
            if any(part in {".git", "__pycache__"} for part in path.parts) or path.suffix == ".pyc":
                continue
            archive.write(path, Path(top_level) / path.relative_to(source))


def repository_addon_xml(base_url: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<addon id="{REPOSITORY_ID}" name="Umbrella NL Repository"
       version="{REPOSITORY_VERSION}" provider-name="Umbrella NL community">
  <extension point="xbmc.addon.repository" name="Umbrella NL Repository">
    <dir>
      <info compressed="false">{base_url}/addons.xml</info>
      <checksum>{base_url}/addons.xml.md5</checksum>
      <datadir zip="true">{base_url}/</datadir>
    </dir>
  </extension>
  <extension point="xbmc.addon.metadata">
    <platform>all</platform>
    <summary lang="nl_NL">Nederlandse Umbrella-add-on met officiële updates</summary>
    <description lang="nl_NL">Community-build van Umbrella. De officiële broncode wordt bijgewerkt en de Nederlandse vertaling wordt bij iedere build opnieuw toegepast.</description>
    <summary lang="en_GB">Dutch Umbrella build with upstream updates</summary>
    <description lang="en_GB">Community build of Umbrella. Upstream source is refreshed and the Dutch translation is reapplied on every build.</description>
  </extension>
</addon>
"""


def write_repository_addon(output: Path, base_url: str) -> Path:
    addon_dir = output / REPOSITORY_ID
    addon_dir.mkdir(parents=True, exist_ok=True)
    (addon_dir / "addon.xml").write_text(repository_addon_xml(base_url), encoding="utf-8")
    (addon_dir / "changelog.txt").write_text(
        "Umbrella NL Repository 1.0.0\n- Eerste versie van de Nederlandse updatevoorziening.\n",
        encoding="utf-8",
    )
    archive = output / f"{REPOSITORY_ID}-{REPOSITORY_VERSION}.zip"
    zip_directory(addon_dir, archive, REPOSITORY_ID)
    shutil.copy2(archive, addon_dir / archive.name)
    return archive


def build(
    source: Path,
    output: Path,
    base_url: str,
    upstream_sha: str,
    previous_version: str = "",
    previous_sha: str = "",
    license_file: Path | None = None,
    previous_fingerprint: str = "",
) -> dict:
    if not source.is_dir():
        raise FileNotFoundError(f"Upstream source directory not found: {source}")

    addon_xml_path = source / "addon.xml"
    po_path = source / "resources/language/resource.language.nl_nl/strings.po"
    settings_path = source / "resources/settings.xml"
    if not addon_xml_path.is_file() or not po_path.is_file() or not settings_path.is_file():
        raise FileNotFoundError("Upstream add-on is missing addon.xml, settings.xml or Dutch strings.po")

    addon_xml_text = addon_xml_path.read_text(encoding="utf-8")
    match = re.search(r'<addon\b[^>]*\bid="([^"]+)"[^>]*\bversion="([^"]+)"', addon_xml_text)
    if not match or match.group(1) != ADDON_ID:
        raise ValueError("Unexpected upstream add-on ID or malformed addon.xml")

    upstream_version = match.group(2)
    upstream_po_bytes = po_path.read_bytes()
    fingerprint_parts = create_build_fingerprint(
        upstream_sha, upstream_version, upstream_po_bytes
    )
    localized_version = select_localized_version(
        upstream_version,
        previous_version,
        previous_fingerprint,
        fingerprint_parts["build_fingerprint"],
    )

    overrides = json.loads(OVERRIDES_FILE.read_text(encoding="utf-8"))
    po_text = upstream_po_bytes.decode("utf-8-sig")
    localized_po, translation_stats = apply_translations(po_text, overrides)
    if SUPPLEMENTAL_PO_FILE.is_file():
        supplemental_po = SUPPLEMENTAL_PO_FILE.read_text(encoding="utf-8-sig")
        localized_po, supplemental_stats = apply_supplemental_translations(
            localized_po, supplemental_po
        )
        translation_stats.update(supplemental_stats)
    translation_stats["untranslated_entries"] = count_untranslated_entries(localized_po)
    if translation_stats["untranslated_entries"]:
        raise ValueError(
            "Dutch translation is incomplete: {} untranslated entries remain".format(
                translation_stats["untranslated_entries"]
            )
        )

    # Keep a clean copy of all localized inputs for corresponding source release.
    work_dir = output.parent / "umbrella-nl-work"
    if work_dir.exists():
        shutil.rmtree(work_dir)
    staged_addon = work_dir / ADDON_ID
    shutil.copytree(source, staged_addon, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".git"))

    upstream_license = license_file or (source / "LICENSE.txt")
    if not upstream_license.is_file():
        raise FileNotFoundError(f"Upstream GPL license not found: {upstream_license}")
    shutil.copy2(upstream_license, staged_addon / "LICENSE.txt")

    staged_xml = staged_addon / "addon.xml"
    xml_text = staged_xml.read_text(encoding="utf-8")
    supplemental_po = (
        SUPPLEMENTAL_PO_FILE.read_text(encoding="utf-8-sig")
        if SUPPLEMENTAL_PO_FILE.is_file() else ""
    )
    xml_text, context_label_count = localize_context_menu_labels(
        xml_text, supplemental_po
    ) if supplemental_po else (xml_text, 0)
    xml_text = localize_addon_metadata(xml_text)
    settings_xml_path = staged_addon / "resources/settings.xml"
    settings_xml, settings_option_count = localize_settings_xml(
        settings_xml_path.read_text(encoding="utf-8"), supplemental_po
    ) if supplemental_po else (settings_xml_path.read_text(encoding="utf-8"), 0)
    settings_xml_path.write_text(settings_xml, encoding="utf-8")
    if supplemental_po and context_label_count != 26:
        raise ValueError(
            "Expected 26 translated context-menu labels, found {}".format(
                context_label_count
            )
        )
    if supplemental_po and settings_option_count != 220:
        raise ValueError(
            "Expected 220 translated settings options, found {}".format(
                settings_option_count
            )
        )
    xml_text, replacement_count = re.subn(
        r'(<addon\b[^>]*\bversion=")[^"]+(")',
        rf"\g<1>{localized_version}\2",
        xml_text,
        count=1,
    )
    if replacement_count != 1:
        raise ValueError("Could not safely update the Umbrella version")
    staged_xml.write_text(xml_text, encoding="utf-8")
    (staged_addon / "resources/language/resource.language.nl_nl/strings.po").write_text(localized_po, encoding="utf-8")

    changelog = staged_addon / "changelog.txt"
    if changelog.exists():
        previous = changelog.read_text(encoding="utf-8", errors="replace")
        changelog.write_text(
            f"[B]Umbrella NL {localized_version}[/B]\n"
            f"-- Nederlandse vertaling toegepast op officiële Umbrella {upstream_version}.\n\n"
            + previous,
            encoding="utf-8",
        )

    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    addon_zip = output / ADDON_ID / f"{ADDON_ID}-{localized_version}.zip"
    zip_directory(staged_addon, addon_zip, ADDON_ID)

    # Provide complete Corresponding Source for the distributed GPL add-on:
    # localized upstream sources, the license, translation overrides and build tools.
    source_root = work_dir / "source-distribution"
    source_addon = source_root / ADDON_ID
    shutil.copytree(staged_addon, source_addon)
    source_info = (
        "Umbrella NL corresponding source distribution\\n"
        f"Localized add-on version: {localized_version}\\n"
        f"Official upstream version: {upstream_version}\\n"
        f"Official upstream repository: https://github.com/umbrellaplug/umbrellaplug.github.io\\n"
        f"Official upstream commit: {upstream_sha}\\n"
        "This archive includes the localized add-on source, GPL license, translation overrides and build tools.\\n"
    )
    (source_addon / "SOURCE-INFO.txt").write_text(source_info, encoding="utf-8")
    (source_root / "SOURCE-INFO.txt").write_text(source_info, encoding="utf-8")
    shutil.copy2(upstream_license, source_root / "LICENSE.txt")

    build_source = source_root / "umbrella-nl-build"
    build_source.mkdir(parents=True, exist_ok=True)
    source_files = {
        "build.py": Path(__file__),
        "translation-overrides.json": OVERRIDES_FILE,
        "settings-translations.po": SUPPLEMENTAL_PO_FILE,
        "full-dutch-strings.po": BUILD_ROOT / "full-dutch-strings.po",
        "translation-audit.py": BUILD_ROOT / "translation-audit.py",
        "test_build.py": BUILD_ROOT / "test_build.py",
        "README.md": BUILD_ROOT / "README.md",
        "RELEASE-NOTES.md": BUILD_ROOT / "RELEASE-NOTES.md",
    }
    for target_name, source_file in source_files.items():
        if source_file.is_file():
            shutil.copy2(source_file, build_source / target_name)

    source_zip = output / ADDON_ID / f"{ADDON_ID}-{localized_version}-source.zip"
    zip_directory(source_root, source_zip, "")

    repository_zip = write_repository_addon(output, base_url.rstrip("/"))

    addon_metadata = ET.parse(staged_xml).getroot()
    repo_metadata = ET.parse(output / REPOSITORY_ID / "addon.xml").getroot()
    addons_root = ET.Element("addons")
    addons_root.append(addon_metadata)
    addons_root.append(repo_metadata)
    addons_xml = ET.tostring(addons_root, encoding="utf-8", xml_declaration=True)
    (output / "addons.xml").write_bytes(addons_xml)
    (output / "addons.xml.md5").write_text(hashlib.md5(addons_xml).hexdigest(), encoding="ascii")

    addon_repo_dir = output / ADDON_ID
    for asset in ("icon.png", "fanart.jpg", "changelog.txt"):
        source_asset = staged_addon / asset
        if source_asset.is_file():
            shutil.copy2(source_asset, addon_repo_dir / asset)

    readme = f"""# Umbrella Nederlands

Nederlandse community-build van Umbrella voor Kodi. Dit is een community-build en geen officiële release van de Umbrella-ontwikkelaar.

- Officiële bron: https://github.com/umbrellaplug/umbrellaplug.github.io
- Upstream-versie: {upstream_version}
- Nederlandse build: {localized_version}
- Upstream-commit: {upstream_sha}
- Nederlandse vertaaloverschrijvingen toegepast: {translation_stats['overrides_applied']}
- Verouderde vertaaloverschrijvingen: {translation_stats['stale_overrides']}
- Volledige gelokaliseerde broncode met GPL-3.0-licentie: [download broncode](plugin.video.umbrella/{ADDON_ID}-{localized_version}-source.zip).

De source-ZIP bevat de volledige gelokaliseerde add-onbroncode, GPL-licentie, `build.py`, `translation-overrides.json`, het vertaalaudit-script, tests en `SOURCE-INFO.txt` met de upstream-herkomst.

## Installatie

1. Download `repository.umbrella.nl-{REPOSITORY_VERSION}.zip` vanaf de GitHub Pages-pagina van deze repository.
2. Installeer het ZIP-bestand via Kodi → Add-ons → Add-onbrowser → Installeren vanuit zipbestand.
3. Open de **Umbrella NL Repository** en installeer Umbrella.
4. Staat de officiële Umbrella al op je Kodi? Open dan de informatiepagina van Umbrella via Add-ons → Mijn add-ons → Video-add-ons → Umbrella en kies **Bijwerken** om eenmalig over te stappen naar de Nederlandse repository. Controleer daarna dat Umbrella als bron de **Umbrella NL Repository** gebruikt.
5. Ga naar Kodi → Instellingen → Add-ons → Updates en stel **Officiële add-ons bijwerken vanuit** in op **Elke repository**.
6. Schakel automatische updates in voor Umbrella. Controleer bij updates dat de Nederlandse repository boven de officiële bron blijft geselecteerd.

De oorspronkelijke add-on-ID blijft `plugin.video.umbrella`. Daardoor blijven instellingen, accounts en bestaande Kodi-verwijzingen behouden. Nieuwe officiële upstream-versies worden automatisch opgehaald, de Nederlandse vertalingen worden opnieuw toegepast en de build krijgt een hoger versienummer.
"""
    (output / "README.md").write_text(readme, encoding="utf-8")

    info = {
        "addon_id": ADDON_ID,
        "upstream_version": upstream_version,
        "localized_version": localized_version,
        "upstream_repository": "https://github.com/umbrellaplug/umbrellaplug.github.io",
        "upstream_commit": upstream_sha,
        "previous_localized_version": previous_version or None,
        "previous_upstream_commit": previous_sha or None,
        "previous_build_fingerprint": previous_fingerprint or None,
        **fingerprint_parts,
        "built_at_utc": datetime.now(timezone.utc).isoformat(),
        "localized_context_menu_labels": context_label_count,
        "localized_settings_options": settings_option_count,
        **translation_stats,
    }
    (output / "build-info.json").write_text(json.dumps(info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    ET.parse(staged_xml)
    ET.parse(output / REPOSITORY_ID / "addon.xml")
    if not addon_zip.is_file() or not repository_zip.is_file():
        raise RuntimeError("One or more Kodi package ZIP files are missing")

    expected_md5 = hashlib.md5(addons_xml).hexdigest()
    actual_md5 = (output / "addons.xml.md5").read_text(encoding="ascii").strip()
    if expected_md5 != actual_md5:
        raise RuntimeError("Kodi repository addons.xml checksum mismatch")

    with zipfile.ZipFile(addon_zip) as archive:
        names = archive.namelist()
        if not any(name.endswith("/addon.xml") for name in names):
            raise RuntimeError("Umbrella ZIP does not contain addon.xml")
        if not any("resource.language.nl_nl/strings.po" in name for name in names):
            raise RuntimeError("Umbrella ZIP does not contain Dutch strings.po")

    return info


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--upstream-sha", default="unknown")
    parser.add_argument("--previous-version", default="")
    parser.add_argument("--previous-sha", default="")
    parser.add_argument("--license-file", type=Path)
    parser.add_argument("--previous-fingerprint", default="")
    args = parser.parse_args()
    result = build(
        args.source.resolve(),
        args.output.resolve(),
        args.base_url,
        args.upstream_sha,
        args.previous_version,
        args.previous_sha,
        args.license_file.resolve() if args.license_file else None,
        args.previous_fingerprint,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"BUILD FAILED: {error}", file=sys.stderr)
        raise
