import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build


class BuildTests(unittest.TestCase):
    def test_patch_version_increments_and_preserves_padding(self):
        self.assertEqual(build.bump_patch_version("6.8.04"), "6.8.05")
        self.assertEqual(build.bump_patch_version("6.8.99"), "6.8.100")
        self.assertEqual(build.bump_patch_version("6.9.9"), "6.9.10")

    def test_rejects_non_numeric_or_non_triplet_version(self):
        with self.assertRaises(ValueError):
            build.bump_patch_version("6.8.beta")
        with self.assertRaises(ValueError):
            build.bump_patch_version("6.8")

    def test_version_bumps_when_upstream_or_translation_inputs_change(self):
        self.assertEqual(
            build.select_localized_version("6.8.04", "6.8.05", "fingerprint-old", "fingerprint-new"),
            "6.8.06",
        )

    def test_version_stays_stable_when_build_fingerprint_is_unchanged(self):
        self.assertEqual(
            build.select_localized_version("6.8.04", "6.8.05", "same-fingerprint", "same-fingerprint"),
            "6.8.05",
        )

    def test_translation_change_bumps_version_even_when_upstream_version_is_unchanged(self):
        self.assertEqual(
            build.select_localized_version("6.8.04", "6.8.05", "old-translation-fingerprint", "new-translation-fingerprint"),
            "6.8.06",
        )

    def test_upstream_version_upgrade_is_preserved(self):
        self.assertEqual(
            build.select_localized_version("6.8.06", "6.8.05", "fingerprint-old", "fingerprint-new"),
            "6.8.07",
        )

    def test_addon_metadata_gets_dutch_localization_once(self):
        source = (
            '<addon><extension point="xbmc.addon.metadata">\\n'
            '<summary lang="en">English summary</summary>\\n'
            '<description lang="en">English description</description>\\n'
            '<disclaimer lang="en">English disclaimer</disclaimer>\\n'
            '<platform>all</platform></extension></addon>'
        )
        localized = build.localize_addon_metadata(source)
        root = ET.fromstring(localized)
        metadata = root.find("./extension[@point='xbmc.addon.metadata']")
        self.assertIsNotNone(metadata)
        for tag in ("summary", "description", "disclaimer"):
            self.assertIsNotNone(metadata.find(f"{tag}[@lang='nl_NL']"))
            self.assertIsNotNone(metadata.find(f"{tag}[@lang='en_GB']"))
        self.assertEqual(build.localize_addon_metadata(localized), localized)

    def test_metadata_fills_missing_fields_without_duplicate_summary(self):
        source = (
            '<addon><extension point="xbmc.addon.metadata">\\n'
            '<summary lang="nl_NL">Bestaande titel</summary>\\n'
            '<platform>all</platform></extension></addon>'
        )
        localized = build.localize_addon_metadata(source)
        root = ET.fromstring(localized)
        metadata = root.find("./extension[@point='xbmc.addon.metadata']")
        self.assertIsNotNone(metadata)
        self.assertEqual(len(metadata.findall("summary[@lang='nl_NL']")), 1)
        self.assertEqual(len(metadata.findall("description[@lang='nl_NL']")), 1)
        self.assertEqual(len(metadata.findall("disclaimer[@lang='nl_NL']")), 1)
        self.assertIsNone(metadata.find("summary[@lang='en_GB']"))

    def test_reads_multiline_gettext_values(self):
        block = (
            'msgctxt "#10001"\n'
            'msgid ""\n'
            '"First line\\n"\n'
            '"Second line %s"\n'
            'msgstr ""\n'
        )
        fields = build.read_po_fields(block)
        self.assertEqual(fields["msgid"], "First line\nSecond line %s")
        self.assertEqual(build.placeholders(fields["msgid"]), {"%s": 1})

    def test_applies_only_empty_exact_matches(self):
        source = (
            'msgctxt "#10001"\nmsgid "Movies"\nmsgstr ""\n\n'
            'msgctxt "#10002"\nmsgid "Series"\nmsgstr "Series"\n'
        )
        overrides = [
            {"context": "#10001", "msgid": "Movies", "msgstr": "Films"},
            {"context": "#10002", "msgid": "Series", "msgstr": "Reeksen"},
        ]
        translated, stats = build.apply_translations(source, overrides)
        self.assertIn('msgstr "Films"', translated)
        self.assertIn('msgstr "Series"', translated)
        self.assertEqual(stats["overrides_applied"], 1)
        self.assertEqual(stats["stale_overrides"], 0)

    def test_rejects_placeholder_loss(self):
        source = 'msgctxt "#10003"\nmsgid "Hello %s"\nmsgstr ""\n'
        overrides = [{"context": "#10003", "msgid": "Hello %s", "msgstr": "Hallo"}]
        with self.assertRaises(ValueError):
            build.apply_translations(source, overrides)

    def test_rejects_kodi_markup_loss(self):
        source = 'msgctxt "#10004"\nmsgid "[B]Open[/B]"\nmsgstr ""\n'
        overrides = [{"context": "#10004", "msgid": "[B]Open[/B]", "msgstr": "Open"}]
        with self.assertRaises(ValueError):
            build.apply_translations(source, overrides)

    def test_kodi_repository_build_writes_install_and_metadata_files(self):
        import json
        import tempfile
        import zipfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            source = temp / "source"
            (source / "resources/language/resource.language.nl_nl").mkdir(parents=True)
            (source / "addon.xml").write_text(
                '<addon id="plugin.video.umbrella" version="6.8.04">'
                '<extension point="xbmc.addon.metadata">'
                '<summary lang="en">English</summary>'
                '<description lang="en">Description</description>'
                '<disclaimer lang="en">Disclaimer</disclaimer>'
                '<platform>all</platform></extension></addon>',
                encoding="utf-8"
            )
            (source / "resources/language/resource.language.nl_nl/strings.po").write_text(
                'msgctxt "#10001"\nmsgid "Movies"\nmsgstr ""\n', encoding="utf-8"
            )
            original_overrides = build.OVERRIDES_FILE
            build.OVERRIDES_FILE = temp / "test-overrides.json"
            build.OVERRIDES_FILE.write_text(
                '[{"context":"#10001","msgid":"Movies","msgstr":"Films"}]',
                encoding="utf-8",
            )
            (source / "LICENSE.txt").write_text("GPL-3.0 test license", encoding="utf-8")
            (source / "default.py").write_text("print('hello')", encoding="utf-8")

            output = temp / "site"
            info = build.build(
                source=source,
                output=output,
                base_url="https://example.invalid/repository",
                upstream_sha="test-sha",
                previous_version="",
                previous_sha="",
                license_file=source / "LICENSE.txt",
            )
            self.assertEqual(info["localized_version"], "6.8.05")
            self.assertTrue((output / "plugin.video.umbrella/plugin.video.umbrella-6.8.05.zip").is_file())
            source_zip = output / "plugin.video.umbrella/plugin.video.umbrella-6.8.05-source.zip"
            self.assertTrue(source_zip.is_file())

            with zipfile.ZipFile(source_zip) as source_archive:
                source_files = source_archive.namelist()
                self.assertIn("plugin.video.umbrella/LICENSE.txt", source_files)
                self.assertIn("plugin.video.umbrella/SOURCE-INFO.txt", source_files)
                self.assertIn("plugin.video.umbrella/default.py", source_files)
                self.assertIn("LICENSE.txt", source_files)
                self.assertIn("SOURCE-INFO.txt", source_files)
                self.assertIn("umbrella-nl-build/build.py", source_files)
                self.assertIn("umbrella-nl-build/translation-overrides.json", source_files)
                self.assertIn("umbrella-nl-build/translation-audit.py", source_files)
                self.assertIn("umbrella-nl-build/test_build.py", source_files)
                source_po = source_archive.read(
                    "plugin.video.umbrella/resources/language/resource.language.nl_nl/strings.po"
                ).decode("utf-8")
                self.assertIn('msgstr "Films"', source_po)
            self.assertTrue((output / "repository.umbrella.nl-1.0.0.zip").is_file())
            self.assertTrue((output / "plugin.video.umbrella/icon.png").is_file() is False)
            self.assertTrue((output / "addons.xml").is_file())
            self.assertTrue((output / "addons.xml.md5").is_file())

            with zipfile.ZipFile(output / "plugin.video.umbrella/plugin.video.umbrella-6.8.05.zip") as archive:
                files = archive.namelist()
                self.assertIn("plugin.video.umbrella/LICENSE.txt", files)
                addon_xml = ET.fromstring(archive.read("plugin.video.umbrella/addon.xml"))
                self.assertEqual(addon_xml.attrib["id"], "plugin.video.umbrella")
                self.assertEqual(addon_xml.attrib["version"], "6.8.05")
                metadata = addon_xml.find("./extension[@point='xbmc.addon.metadata']")
                self.assertIsNotNone(metadata.find("summary[@lang='nl_NL']"))
                translated_po = archive.read(
                    "plugin.video.umbrella/resources/language/resource.language.nl_nl/strings.po"
                ).decode("utf-8")
                self.assertIn('msgstr "Films"', translated_po)

            root = ET.parse(output / "addons.xml").getroot()
            self.assertEqual(len(root.findall("addon")), 2)
            readme = (output / "README.md").read_text(encoding="utf-8")
            self.assertIn("community-build", readme)
            json.loads((output / "build-info.json").read_text(encoding="utf-8"))
            build.OVERRIDES_FILE = original_overrides


if __name__ == "__main__":
    unittest.main(verbosity=2)
