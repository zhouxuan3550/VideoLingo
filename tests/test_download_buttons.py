import os
import tempfile
import unittest
from unittest.mock import patch

from core.st_utils import imports_and_utils as utils


class DownloadFileButtonTests(unittest.TestCase):
    def test_download_file_button_uses_mp4_defaults(self):
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp_file:
            tmp_file.write(b"video-bytes")
            tmp_path = tmp_file.name

        try:
            with patch.object(utils.st, "download_button") as mock_download_button:
                rendered = utils.download_file_button(
                    tmp_path,
                    "Download Subtitle Video",
                )

            self.assertTrue(rendered)
            mock_download_button.assert_called_once_with(
                label="Download Subtitle Video",
                data=b"video-bytes",
                file_name=os.path.basename(tmp_path),
                mime="video/mp4",
            )
        finally:
            os.unlink(tmp_path)

    def test_download_file_button_skips_missing_file(self):
        missing_path = os.path.join(tempfile.gettempdir(), "missing-video.mp4")

        with patch.object(utils.st, "download_button") as mock_download_button:
            rendered = utils.download_file_button(
                missing_path,
                "Download Subtitle Video",
            )

        self.assertFalse(rendered)
        mock_download_button.assert_not_called()

    def test_download_file_button_can_fill_container_width(self):
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp_file:
            tmp_file.write(b"video-bytes")
            tmp_path = tmp_file.name

        try:
            with patch.object(utils.st, "download_button") as mock_download_button:
                rendered = utils.download_file_button(
                    tmp_path,
                    "Download Subtitle Video",
                    use_container_width=True,
                )

            self.assertTrue(rendered)
            mock_download_button.assert_called_once_with(
                label="Download Subtitle Video",
                data=b"video-bytes",
                file_name=os.path.basename(tmp_path),
                mime="video/mp4",
                use_container_width=True,
            )
        finally:
            os.unlink(tmp_path)


if __name__ == "__main__":
    unittest.main()
