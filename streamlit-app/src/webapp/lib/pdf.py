import io
from dataclasses import dataclass
from datetime import date
from enum import StrEnum, auto
from pathlib import Path

from pypdf import PdfReader, PdfWriter

from webapp.config import FIELD_MAP, TEMPLATE_FILE_PATH


class Column(StrEnum):
    A = auto()
    A1 = auto()
    B = auto()
    B1 = auto()
    B2 = auto()
    C = auto()


@dataclass
class WeekLog:
    date: date
    column_a: float = 0.0
    column_a1: float = 0.0
    column_b: float = 0.0
    column_b1: float = 0.0
    column_b2: float = 0.0


@dataclass
class Associate:
    first_name: str
    middle_name: str
    last_name: str
    bbs_file_number: int | None
    amft_number: int | None


@dataclass
class Supervisor:
    name: str
    workplace_name: str | None
    workplace_address: str | None


class Timesheet:
    def __init__(
        self,
        logs: list[WeekLog],
        assoc: Associate | None = None,
        sup: Supervisor | None = None,
    ):
        self.logs = logs
        self.assoc = assoc
        self.sup = sup

    def export_pdf(self) -> bytes:
        writer = TemplateWriter(TEMPLATE_FILE_PATH)

        logs = self.logs[:10]
        column_totals = {
            Column.A: 0.0,
            Column.A1: 0.0,
            Column.B: 0.0,
            Column.B1: 0.0,
            Column.B2: 0.0,
            Column.C: 0.0,
        }

        for i, log in enumerate(logs, start=1):
            writer.set_week_date(i, log.date)
            writer.set_table_cell(Column.A, i, log.column_a)
            writer.set_table_cell(Column.A1, i, log.column_a1)
            writer.set_table_cell(Column.B, i, log.column_b)
            writer.set_table_cell(Column.B1, i, log.column_b1)
            writer.set_table_cell(Column.B2, i, log.column_b2)
            writer.set_table_cell(Column.C, i, log.column_a + log.column_b)

            column_totals[Column.A] += log.column_a
            column_totals[Column.A1] += log.column_a1
            column_totals[Column.B] += log.column_b
            column_totals[Column.B1] += log.column_b1
            column_totals[Column.B2] += log.column_b2
            column_totals[Column.C] += log.column_a + log.column_b

        for column, total in column_totals.items():
            writer.set_column_total(column, total)
        writer.set_year(logs[0].date.year)

        if self.assoc:
            writer.set_first_name(self.assoc.first_name)
            writer.set_middle_name(self.assoc.middle_name)
            writer.set_last_name(self.assoc.last_name)
            if self.assoc.bbs_file_number:
                writer.set_bbs_file_number(self.assoc.bbs_file_number)
            if self.assoc.amft_number:
                writer.set_amft_check_box(True)
                writer.set_amft_number(self.assoc.amft_number)

        if self.sup:
            writer.set_supervisor_name(self.sup.name)
            if self.sup.workplace_name:
                writer.set_workplace_name(self.sup.workplace_name)
            if self.sup.workplace_address:
                writer.set_workplace_address(self.sup.workplace_address)

        return writer.write_to_bytes()


class TemplateWriter:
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
        self.updates[FIELD_MAP[field]] = value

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
        checked = "/On" if value else "/Off"
        self.update_field("amft_check_box", checked)

    def set_amft_number(self, value: int) -> None:
        self.update_field("amft_number", str(value))

    def set_year(self, value: int) -> None:
        self.update_field("year", str(value))

    def set_week_date(self, week_no: int, value: date) -> None:
        self.update_field(f"week_{week_no}", f"{value.month}/{value.day}")

    def set_table_cell(self, column: Column, week_no: int, value: float):
        self.update_field(f"{column}_{week_no}", str(value))

    def set_column_total(self, column: Column, value: float) -> None:
        self.update_field(f"{column}_total", str(value))
