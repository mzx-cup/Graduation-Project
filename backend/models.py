from datetime import datetime,timezone
from sqlalchemy import String,Integer,Float,JSON,Text,DateTime,Index
from sqlalchemy.orm import Mapped,mapped_column
from .database import Base
def now():return datetime.now(timezone.utc).replace(tzinfo=None)

class Observation(Base):
    __tablename__='fact_observation'
    key:Mapped[str]=mapped_column(String(64),primary_key=True)
    city:Mapped[str]=mapped_column(String(30),index=True)
    region:Mapped[str]=mapped_column(String(80))
    year:Mapped[int]=mapped_column(Integer,index=True)
    period:Mapped[str]=mapped_column(String(20))
    frequency:Mapped[str]=mapped_column(String(20))
    population:Mapped[str]=mapped_column(String(20))
    indicator:Mapped[str]=mapped_column(String(160),index=True)
    value:Mapped[float]=mapped_column(Float)
    unit:Mapped[str]=mapped_column(String(50))
    statistic:Mapped[str]=mapped_column(String(30))
    scope:Mapped[str]=mapped_column(String(30),index=True)
    source_url:Mapped[str]=mapped_column(Text)
    source_file:Mapped[str]=mapped_column(Text)
    source_locator:Mapped[str]=mapped_column(Text)
    source_sha256:Mapped[str]=mapped_column(String(64))
    verification:Mapped[str]=mapped_column(String(80))
    dataset_version:Mapped[str]=mapped_column(String(60))
    __table_args__=(Index('ix_research_filter','city','year','population'),)

class DatasetSnapshot(Base):
    __tablename__='dataset_snapshot'
    name:Mapped[str]=mapped_column(String(80),primary_key=True)
    version:Mapped[str]=mapped_column(String(60))
    payload:Mapped[dict]=mapped_column(JSON)
    updated_at:Mapped[datetime]=mapped_column(DateTime,default=now)

class PipelineRun(Base):
    __tablename__='etl_run'
    id:Mapped[str]=mapped_column(String(36),primary_key=True)
    status:Mapped[str]=mapped_column(String(20),default='queued')
    started_at:Mapped[datetime]=mapped_column(DateTime,default=now)
    finished_at:Mapped[datetime|None]=mapped_column(DateTime,nullable=True)
    current_stage:Mapped[str]=mapped_column(String(80),default='等待执行')
    stages:Mapped[list]=mapped_column(JSON,default=list)
    summary:Mapped[dict]=mapped_column(JSON,default=dict)
    error:Mapped[str|None]=mapped_column(Text,nullable=True)
    log_file:Mapped[str|None]=mapped_column(Text,nullable=True)

class SourceVersion(Base):
    __tablename__='fact_source_version'
    id:Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    observation_key:Mapped[str]=mapped_column(String(64),index=True)
    run_id:Mapped[str]=mapped_column(String(36),index=True)
    payload:Mapped[dict]=mapped_column(JSON)

class QualityIssue(Base):
    __tablename__='quality_issue'
    id:Mapped[int]=mapped_column(Integer,primary_key=True,autoincrement=True)
    run_id:Mapped[str]=mapped_column(String(36),index=True)
    kind:Mapped[str]=mapped_column(String(80))
    observation_key:Mapped[str|None]=mapped_column(String(64),nullable=True)
    details:Mapped[dict]=mapped_column(JSON)
