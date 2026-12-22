import pytest
import sqlalchemy
from sqlalchemy import event, orm

from webapp.lib.models import Associate, Base, Log, Supervisor, Workplace


class TestModels:
    @pytest.fixture(scope="class")
    @classmethod
    def sessionmaker(self):
        engine = sqlalchemy.create_engine("sqlite:///:memory:", echo=True)

        @event.listens_for(engine, "connect")
        def enable_foreign_keys(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        Base.metadata.create_all(engine)
        yield orm.sessionmaker(bind=engine)

    @pytest.fixture(scope="function")
    @classmethod
    def session(self, sessionmaker: orm.sessionmaker[orm.Session]):
        with sessionmaker() as session:
            yield session
            session.execute(sqlalchemy.delete(Log))
            session.execute(sqlalchemy.delete(Supervisor))
            session.execute(sqlalchemy.delete(Workplace))
            session.execute(sqlalchemy.delete(Associate))
            session.commit()

    def test_delete_supervisor_with_children(self, session: orm.Session):
        session.add(
            Supervisor(
                name="Test Supervisor",
                workplace_id=None,
            )
        )
        session.add(
            Log(
                date="2024-01-01",
                hours_a=8,
                hours_b=4,
                hours_b1=2,
                hours_b2=2,
                supervisor_id=1,
            )
        )
        session.commit()
        session.delete(session.get(Supervisor, 1))

        log = session.get(Log, 1)
        assert log is not None
        assert log.supervisor_id is None

    def test_delete_workplace_with_children(self, session: orm.Session):
        session.add(
            Workplace(
                name="Test Workplace",
                street="123 Main St",
                city="Testville",
                state="TS",
                zipcode=12345,
            )
        )
        session.add(
            Supervisor(
                name="Test Supervisor",
                workplace_id=1,
            )
        )
        session.commit()
        session.delete(session.get(Workplace, 1))

        supervisor = session.get(Supervisor, 1)
        assert supervisor is not None
        assert supervisor.workplace_id is None

    def test_delete_workplace_with_grandchildren(self, session: orm.Session):
        session.add(
            Workplace(
                name="Test Workplace",
                street="123 Main St",
                city="Testville",
                state="TS",
                zipcode=12345,
            )
        )
        session.add(
            Supervisor(
                name="Test Supervisor",
                workplace_id=1,
            )
        )
        session.add(
            Log(
                date="2024-01-01",
                hours_a=8,
                hours_b=4,
                hours_b1=2,
                hours_b2=2,
                supervisor_id=1,
            )
        )
        session.commit()
        session.delete(session.get(Workplace, 1))

        supervisor = session.get(Supervisor, 1)
        assert supervisor is not None
        assert supervisor.workplace_id is None

        log = session.get(Log, 1)
        assert log is not None
        assert log.supervisor_id == 1
