import pandas as pd
import sqlalchemy as sql
from sqlalchemy import event, orm
from sqlalchemy.exc import IntegrityError
from sqlalchemy.sql.selectable import TypedReturnsRows

from webapp.config import Env

from .models import Associate, Base, Log, Supervisor, Workplace

UPDATE_LOG_SUPERVISOR_STMT = "UPDATE log SET supervisor_id=? WHERE log.id = ?"


class DatabaseManager:
    def __init__(self, db_path: str | None = None):
        if db_path is None:
            env = Env()
            db_path = env.db_path

        self.engine = sql.create_engine(f"sqlite:///{db_path}", echo=True)

        @event.listens_for(self.engine, "connect")
        def enable_foreign_keys(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        self.sessionmaker = orm.sessionmaker(bind=self.engine)
        Base.metadata.create_all(self.engine)

    def session(self):
        return self.sessionmaker()

    # save changes to database
    def save(self, model: type[Base], changes: dict):
        if model == Log:
            df = self.log_df
        else:
            df = self.supervisor_df

        self.save_edited(model, changes.get("edited_rows", {}), df)
        self.save_deleted(model, changes.get("deleted_rows", []), df)

    def save_edited(
        self, model: type[Base], edited_rows: dict[int, dict], df: pd.DataFrame
    ):
        # extract ids from dataframe
        updates = []
        for df_idx, row in edited_rows.items():
            try:
                row["id"] = int(df.iloc[df_idx]["id"])
                if model == Log:
                    row = validate_log_hours(row, df, df_idx)
                updates.append(row)
            except KeyError:
                raise KeyError(
                    f"Failed to update {model}: no row at dataframe index {df_idx}"
                )

        try:
            if len(updates) > 0:
                self.operation_many(sql.update(model), updates)
        except IntegrityError as e:
            if model == Log:
                explain_log_integrity_err(e, df)

    def save_deleted(
        self, model: type[Base], deleted_rows: list[int], df: pd.DataFrame
    ):
        # extract ids from dataframe
        deletes = []
        for df_idx in deleted_rows:
            try:
                log_id = int(df.iloc[df_idx]["id"])
                deletes.append(log_id)
            except KeyError:
                raise KeyError(
                    f"Failed to delete {model}: no row at dataframe index {df_idx}"
                )

        if len(deletes) > 0:
            stmt = sql.delete(model).where(model.id.in_(deletes))
            self.operation_many(stmt)

    # get models as dataframe
    def get_logs_as_df(self) -> pd.DataFrame:
        df = pd.read_sql_query(sql.select(Log), con=self.engine)
        df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d")
        self.log_df = df.sort_values(by="date", ascending=True)
        return self.log_df

    def get_associates_as_df(self) -> pd.DataFrame:
        df = pd.read_sql_query(sql.select(Associate), con=self.engine)
        self.associate_df = df.sort_values(by=["first_name"], ascending=True)
        return self.associate_df

    def get_supervisors_as_df(self) -> pd.DataFrame:
        df = pd.read_sql_query(sql.select(Supervisor), con=self.engine)
        self.supervisor_df = df.sort_values(by=["name", "workplace_id"], ascending=True)
        return self.supervisor_df

    def get_workplaces_as_df(self) -> pd.DataFrame:
        df = pd.read_sql_query(sql.select(Workplace), con=self.engine)
        self.workplace_df = df.sort_values(by=["name"], ascending=True)
        return self.workplace_df

    # generic query for models
    def get_associates(self) -> list[Associate]:
        self.associates = self.query(sql.select(Associate))
        return self.associates

    def get_supervisors(self) -> list[Supervisor]:
        self.supervisors = self.query(sql.select(Supervisor))
        return self.supervisors

    def get_workplaces(self) -> list[Workplace]:
        self.workplaces = self.query(sql.select(Workplace))
        return self.workplaces

    def query(self, stmt: TypedReturnsRows):
        with self.session() as session:
            return session.scalars(stmt).all()

    def insert(self, data: Base | list):
        with self.session() as session:
            if isinstance(data, list):
                session.add_all(data)
            else:
                session.add(data)
            session.commit()

    def operation_many(self, stmt, data: list | None = None):
        with self.sessionmaker() as session:
            if data:
                session.execute(stmt, data)
            else:
                session.execute(stmt)
            session.commit()


def validate_log_hours(row: dict, df: pd.DataFrame, idx: int) -> dict:
    df_row = df.iloc[idx]

    hours_a = row.get("hours_a", df_row["hours_a"])
    hours_a1 = row.get("hours_a1", df_row["hours_a1"])
    hours_b = row.get("hours_b", df_row["hours_b"])
    hours_b1 = row.get("hours_b1", df_row["hours_b1"])
    hours_b2 = row.get("hours_b2", df_row["hours_b2"])

    # Maintain that A >= A1 and B >= B1 + B2
    if hours_a < hours_a1:
        row["hours_a"] = hours_a1
    if hours_b < hours_b1 + hours_b2:
        row["hours_b"] = hours_b1 + hours_b2

    return row


def explain_log_integrity_err(e: IntegrityError, df: pd.DataFrame):
    if not e.params or not e.statement:
        raise e

    if e.statement.lower() == UPDATE_LOG_SUPERVISOR_STMT.lower():
        if isinstance(e.params, list):
            dates = []
            for _, log_id in e.params:
                log = df[df["id"] == log_id].iloc[0]
                date = log["date"].date().strftime("%Y-%m-%d")
                dates.append(date)
            raise RuntimeError(f"Duplicate log entries with same supervisor: {dates}")
        elif isinstance(e.params, tuple):
            log_id = e.params[1]
            log = df[df["id"] == log_id].iloc[0]
            log_date: pd.Timestamp = log["date"].date().strftime("%Y-%m-%d")
            raise RuntimeError(
                f"Duplicate log entries with same supervisor: {log_date}"
            )
    raise e
