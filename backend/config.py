from pathlib import Path
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

ROOT=Path(__file__).resolve().parents[1]
class Settings(BaseSettings):
    mysql_host:str='127.0.0.1'
    mysql_port:int=3307
    mysql_user:str='root'
    mysql_password:SecretStr|None=None
    database_backend:str|None=None
    sqlite_path:Path=ROOT/'.runtime'/'research.sqlite3'
    spark_java_home:Path|None=None
    spark_python:Path|None=None
    ollama_port: int = Field(default=11434, ge=1, le=65535)
    ollama_model:str='qwen2.5:1.5b'
    ollama_chat_model:str|None=None
    ollama_thinking_model:str|None=None
    ollama_vulkan:bool=False
    ollama_chat_cpu:bool|None=None
    mysql_database:str='urban_rural_research'
    api_host:str='127.0.0.1'
    api_port:int=8000
    model_config=SettingsConfigDict(env_file=ROOT/'.env',extra='ignore')
    @property
    def ollama_url(self):
        return f'http://127.0.0.1:{self.ollama_port}'

    @property
    def uses_sqlite(self):
        backend=self.database_backend or ('mysql' if self.mysql_password is not None else 'sqlite')
        if backend not in {'mysql','sqlite'}:
            raise ValueError('DATABASE_BACKEND 须为 mysql 或 sqlite')
        return backend=='sqlite'
    def database_url(self,include_database=True):
        if self.uses_sqlite:
            return URL.create('sqlite',database=str(self.sqlite_path))
        if self.mysql_password is None:
            raise ValueError('请在 .env 中配置 MYSQL_PASSWORD')
        return URL.create('mysql+pymysql',username=self.mysql_user,password=self.mysql_password.get_secret_value(),host=self.mysql_host,port=self.mysql_port,database=self.mysql_database if include_database else None,query={'charset':'utf8mb4'})
settings=Settings()

