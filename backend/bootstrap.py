from sqlalchemy import create_engine,text
from .config import settings
from .database import engine,Base
from . import models

def bootstrap():
    if settings.uses_sqlite:
        settings.sqlite_path.parent.mkdir(parents=True,exist_ok=True)
        Base.metadata.create_all(engine)
        return
    # Database name is configured locally and strictly validated before quoting.
    name=settings.mysql_database
    if not name.replace('_','').isalnum():raise ValueError('Invalid database name')
    admin=create_engine(settings.database_url(False))
    try:
        with admin.begin() as connection:connection.execute(text(f'CREATE DATABASE IF NOT EXISTS `{name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci'))
    finally:admin.dispose()
    Base.metadata.create_all(engine)
if __name__=='__main__':bootstrap();print('Research database schema ready.')
