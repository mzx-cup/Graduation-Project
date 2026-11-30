from pathlib import Path
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

ROOT=Path(__file__).resolve().parents[1]
class Settings(BaseSettings):
    mysql_host:str='127.0.0.1'
    mysql_port:int=3307
    mysql_user:str='root'
    mysql_password:SecretStr
    mysql_database:str='urban_rural_research'
    api_host:str='127.0.0.1'
    api_port:int=8000
    model_config=SettingsConfigDict(env_file=ROOT/'.env',extra='ignore')
    def database_url(self,include_database=True):
        return URL.create('mysql+pymysql',username=self.mysql_user,password=self.mysql_password.get_secret_value(),host=self.mysql_host,port=self.mysql_port,database=self.mysql_database if include_database else None,query={'charset':'utf8mb4'})
settings=Settings()
