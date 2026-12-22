import os

from sqlalchemy import create_engine, orm

from webapp.config import Config

from .models import Base

config = Config()

if not config.db_path:
    raise KeyError("'DATABASE_PATH' environment variable not set")
if not os.path.exists(config.db_path):
    raise FileNotFoundError(f"File at '{config.db_path}' does not exist")

engine = create_engine(f"sqlite:///{config.db_path}", echo=True)
Session = orm.sessionmaker(bind=engine)

Base.metadata.create_all(engine)
