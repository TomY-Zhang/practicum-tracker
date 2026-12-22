import pandas as pd
import sqlalchemy as sql
from sqlalchemy import event, orm
from sqlalchemy.sql.selectable import TypedReturnsRows

from webapp.config import Env

from .models import Associate, Base, Log, Supervisor, Workplace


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

    def save(self, model: type[Base], changes: dict):
        if model == Log:
            df = self.log_df
        else:
            df = self.supervisor_df

        self.save_edited(model, changes.get("edited_rows", {}), df)
        self.save_deleted(model, changes.get("deleted_rows", []), df)

    def save_edited(self, model: type[Base], edited_rows: dict, df: pd.DataFrame):
        updates = []
        for df_idx, row in edited_rows.items():
            try:
                row["id"] = int(df.iloc[df_idx]["id"])
                updates.append(row)
            except KeyError:
                raise KeyError(
                    f"Failed to update {model}: no row at dataframe index {df_idx}"
                )
        if len(updates) > 0:
            self.operation_many(sql.update(model), updates)

    def save_deleted(
        self, model: type[Base], deleted_rows: list[int], df: pd.DataFrame
    ):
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
