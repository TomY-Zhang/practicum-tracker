import io
from datetime import date
from enum import StrEnum, auto
from pathlib import Path

from pypdf import PdfReader, PdfWriter

from webapp.config import config


class Column(StrEnum):
    A = auto()
    A1 = auto()
    B = auto()
    B1 = auto()
    B2 = auto()
    C = auto()


class TemplateEditor:
    def __init__(self, path: Path):
        self.reader = PdfReader(path)
        self.writer = PdfWriter()
        self.writer.append(self.reader)
        self.updates: dict[str, str] = {}

    def write_to_bytes(self) -> bytes:
        self.writer.update_page_form_field_values(self.writer.pages[0], self.updates)
        ostream = io.BytesIO()
        self.writer.write(ostream)
        return ostream.getvalue()

    def update_field(self, field: str, value: str) -> None:
        self.updates[config.field_map[field]] = value

    def set_first_name(self, value: str) -> None:
        self.update_field("first_name", value)

    def set_middle_name(self, value: str) -> None:
        self.update_field("middle_name", value)

    def set_last_name(self, value: str) -> None:
        self.update_field("last_name", value)

    def set_supervisor_name(self, value: str) -> None:
        self.update_field("supervisor_name", value)

    def set_workplace_name(self, value: str) -> None:
        self.update_field("workplace_name", value)

    def set_workplace_address(self, value: str) -> None:
        self.update_field("workplace_address", value)

    def set_bbs_file_number(self, value: int) -> None:
        self.update_field("bbs_file_number", str(value))

    def set_amft_check_box(self, value: bool) -> None:
        checked = "/Yes" if value else "/No"
        self.update_field("amft_check_box", checked)

    def set_amft_number(self, value: int) -> None:
        self.update_field("amft_number", str(value))

    def set_year(self, value: int) -> None:
        self.update_field("year", str(value))

    def set_week_date(self, week_no: int, value: date) -> None:
        self.update_field(f"week_{week_no}", f"{value.month}/{value.day}")

    def set_table_cell(self, column: Column, week_no: int, value: float):
        self.update_field(f"{column}_{week_no}", str(value))

    def set_column_total(self, column: Column, value: int) -> None:
        self.update_field(f"{column}_total", str(value))
