from __future__ import annotations

import logging
import zipfile
from pathlib import Path
from typing import Union


# -----------------------------------------------------------------------------
# LOGGING
# -----------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


# -----------------------------------------------------------------------------
# UNZIP MODULE
# -----------------------------------------------------------------------------

class DatasetExtractor:
    """
    Handles extraction of dataset ZIP files into a structured folder.
    """

    def __init__(
        self,
        extract_dir: Union[str, Path] = "input",
        overwrite: bool = False,
    ) -> None:

        self.extract_dir = Path(extract_dir)
        self.overwrite = overwrite

    # -------------------------------------------------------------------------
    # MAIN FUNCTION
    # -------------------------------------------------------------------------

    def extract(self, zip_path: Union[str, Path]) -> Path:
        """
        Extract ZIP file into input directory.

        Returns:
            Path to extracted dataset folder.
        """

        zip_path = Path(zip_path)

        if not zip_path.exists():
            raise FileNotFoundError(f"ZIP file not found: {zip_path}")

        self.extract_dir.mkdir(parents=True, exist_ok=True)

        # ---------------------------------------------------------------------
        # OPTIONAL CLEANUP
        # ---------------------------------------------------------------------

        if self.overwrite and self.extract_dir.exists():

            logger.warning(
                "Overwriting existing dataset directory: %s",
                self.extract_dir
            )

            for item in self.extract_dir.iterdir():

                if item.is_dir():
                    self._delete_dir(item)
                else:
                    item.unlink()

        # ---------------------------------------------------------------------
        # EXTRACT ZIP
        # ---------------------------------------------------------------------

        logger.info("Extracting dataset: %s", zip_path)

        with zipfile.ZipFile(zip_path, "r") as zip_ref:
            zip_ref.extractall(self.extract_dir)

        logger.info(
            "Extraction completed → %s",
            self.extract_dir
        )

        return self.extract_dir

    # -------------------------------------------------------------------------
    # UTILS
    # -------------------------------------------------------------------------

    def _delete_dir(self, path: Path) -> None:
        """
        Recursively delete a directory.
        """

        for item in path.iterdir():

            if item.is_dir():
                self._delete_dir(item)
            else:
                item.unlink()

        path.rmdir()