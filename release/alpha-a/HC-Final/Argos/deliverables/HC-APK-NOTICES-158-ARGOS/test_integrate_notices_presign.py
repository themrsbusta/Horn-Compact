from pathlib import Path
import io
import unittest
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from integrate_notices_presign import build_unsigned_copy


class PresignNoticeTests(unittest.TestCase):
    def make_apk(self):
        b = io.BytesIO()
        with ZipFile(b, "w") as z:
            z.writestr("AndroidManifest.xml", b"manifest", compress_type=ZIP_STORED)
            z.writestr("assets/project.binary", b"fixture-project", compress_type=ZIP_DEFLATED)
            z.writestr("META-INF/MANIFEST.MF", b"manifest-signature")
            z.writestr("META-INF/HC-TEST.SF", b"signature-file")
            z.writestr("META-INF/HC-TEST.RSA", b"signature-block")
        return b.getvalue()

    def test_preserves_payload_and_adds_notice_unsigned(self):
        source = self.make_apk()
        notice = {"assets/licenses/hc-startup-64-gc/LICENSE.txt": b"license"}
        output, audit = build_unsigned_copy(source, notice)
        self.assertEqual(audit["output_signed"], False)
        self.assertEqual(audit["retained_payload_hashes_unchanged"], True)
        self.assertEqual(audit["removed_signature_entries"], [
            "META-INF/MANIFEST.MF", "META-INF/HC-TEST.SF", "META-INF/HC-TEST.RSA"
        ])
        with ZipFile(io.BytesIO(output)) as z:
            self.assertEqual(z.read("assets/project.binary"), b"fixture-project")
            self.assertEqual(z.read("assets/licenses/hc-startup-64-gc/LICENSE.txt"), b"license")
            self.assertIsNone(z.testzip())

    def test_rejects_duplicate_notice_destination(self):
        with self.assertRaisesRegex(ValueError, "already exists"):
            build_unsigned_copy(self.make_apk(), {"assets/project.binary": b"overwrite"})

    def test_rejects_unsafe_notice_destination(self):
        with self.assertRaisesRegex(ValueError, "unsafe notice destination"):
            build_unsigned_copy(self.make_apk(), {"assets/../escape.txt": b"bad"})


if __name__ == "__main__":
    unittest.main()
