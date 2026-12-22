from sqlalchemy import Float, ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    MappedColumn,
    mapped_column,
    relationship,
)


class Base(DeclarativeBase):
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)


class Associate(Base):
    __tablename__ = "associate"

    first_name: Mapped[str] = mapped_column(String(50), nullable=False)
    middle_name: Mapped[str] = mapped_column(String(50), nullable=True)
    last_name: Mapped[str] = mapped_column(String(50), nullable=False)
    bbs_file_number: Mapped[int | None] = mapped_column(Integer, unique=True)
    amft_number: Mapped[int | None] = mapped_column(Integer, unique=True)


class Supervisor(Base):
    __tablename__ = "supervisor"
    __table_args__ = (Index("uq_supervisor", "name", "workplace_id", unique=True),)

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    workplace_id: Mapped[int | None] = mapped_column(
        ForeignKey("workplace.id", ondelete="SET NULL"), nullable=True
    )

    workplace: Mapped[Workplace | None] = relationship(back_populates="supervisor")
    logs: Mapped[list[Log]] = relationship(
        back_populates="supervisor", passive_deletes=True
    )


class Workplace(Base):
    __tablename__ = "workplace"
    __table_args__ = (
        Index(
            "uq_workplace", "name", "street", "city", "state", "zipcode", unique=True
        ),
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    street: Mapped[str] = mapped_column(String(50), nullable=False)
    city: Mapped[str] = mapped_column(String(50), nullable=False)
    state: Mapped[str] = mapped_column(String(2), nullable=False)
    zipcode: Mapped[int] = mapped_column(Integer, nullable=False)

    supervisor: Mapped[Supervisor] = relationship(
        back_populates="workplace", passive_deletes=True
    )


class Log(Base):
    __tablename__ = "log"
    __table_args__ = (Index("uq_log", "date", "supervisor_id", unique=True),)

    def _float_column() -> MappedColumn:
        return mapped_column(Float, nullable=False, default=0, server_default=text("0"))

    date: Mapped[str] = mapped_column(String(10), nullable=False)
    hours_a: Mapped[int] = _float_column()
    hours_a1: Mapped[int] = _float_column()
    hours_b: Mapped[int] = _float_column()
    hours_b1: Mapped[int] = _float_column()
    hours_b2: Mapped[int] = _float_column()
    supervisor_id: Mapped[int | None] = mapped_column(
        ForeignKey("supervisor.id", ondelete="SET NULL"), nullable=True
    )

    supervisor: Mapped[Supervisor | None] = relationship(back_populates="logs")
