import json
import os
import sys
from pathlib import Path


class Config:
    def __init__(self):
        if getattr(sys, "frozen", False):
            self.app_root = Path(getattr(sys, "_MEIPASS", os.getcwd()))
            self.webapp_dir = self.app_root
        else:
            self.app_root = Path(__file__).resolve().parents[2]
            self.webapp_dir = self.app_root / "src" / "webapp"

        self.assets_dir = self.app_root / "assets"
        self.template_file_path = self.assets_dir / "template.pdf"
        self.field_map_path = self.assets_dir / "field_map.json"
        self.generated_pdf_name = "weekly_log.pdf"

        with open(self.field_map_path, "r") as file:
            self.field_map = json.load(file)

        self.db_path = os.getenv("DATABASE_PATH")
