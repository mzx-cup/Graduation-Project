from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker,DeclarativeBase
from .config import settings

engine=create_engine(settings.database_url(),pool_pre_ping=True,pool_recycle=1800,connect_args={'connect_timeout':5})
Session=sessionmaker(engine,expire_on_commit=False)
class Base(DeclarativeBase):pass
def get_db():
    with Session() as db:yield db
