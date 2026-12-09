from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker,DeclarativeBase
from .config import settings

connect_args={'timeout':10} if settings.uses_sqlite else {'connect_timeout':5}
engine=create_engine(settings.database_url(),pool_pre_ping=True,pool_recycle=1800,connect_args=connect_args)
if settings.uses_sqlite:
    @event.listens_for(engine, 'connect')
    def configure_sqlite_connection(connection, _):
        connection.execute('PRAGMA temp_store=MEMORY')

Session=sessionmaker(engine,expire_on_commit=False)
class Base(DeclarativeBase):pass
def get_db():
    with Session() as db:yield db
