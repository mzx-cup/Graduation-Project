"""Synthetic fixtures stay in memory; never inserted in the research database."""
import os,sys
import pytest
from pyspark.sql import SparkSession,types as T,functions as F,Window
from pipeline.cleaning import normalize_and_validate
from pipeline.run import FIELDS,evidence_ok,json_safe
from backend.config import ROOT

@pytest.fixture(scope='module')
def spark():
    os.environ.setdefault('SPARK_LOCAL_IP','127.0.0.1');os.environ['PYSPARK_PYTHON']=sys.executable
    session=SparkSession.builder.master('local[2]').appName('IsolatedCleaningTests').config('spark.ui.enabled','false').config('spark.driver.bindAddress','127.0.0.1').getOrCreate()
    session.sparkContext.setLogLevel('ERROR');yield session;session.stop()

def frame(spark,patches):
    row=dict(city='北京',region='测试区',year='2023',period='2023',frequency='annual',population='城镇',indicator='可支配收入',value='1,234.5',unit='元/人',statistic='level',scope='core',source_url='https://www.stats.gov.cn/example',source_file='data/test',source_locator='test fixture',source_sha256='x',verification='TEST ONLY',priority='10',publication_year='2024',_source_ok=True)
    schema=T.StructType([T.StructField(k,T.StringType()) for k in FIELDS]+[T.StructField('_source_ok',T.BooleanType(),False)])
    return spark.createDataFrame([{**row,**p} for p in patches],schema)

def test_rejects_missing_nonfinite_wrong_period_and_source(spark):
    patches=[{},dict(value=None),dict(year=None),dict(value='NaN'),dict(value='Infinity'),dict(value='-1'),dict(city='广州'),dict(_source_ok=False),dict(period='2022'),dict(scope='unknown'),dict(frequency='monthly',period='2023-13'),dict(frequency='quarterly',period='2023Q2',statistic='cumulative')]
    df,valid=normalize_and_validate(frame(spark,patches))
    assert df.filter(valid).count()==2
    assert df.filter(~valid).count()==len(patches)-2
    assert df.filter(valid).first()['value']==1234.5

def test_dedup_does_not_merge_same_named_regions_in_different_cities(spark):
    df,valid=normalize_and_validate(frame(spark,[{},dict(priority='30',value='2345'),dict(city='上海')]))
    good=df.filter(valid)
    assert good.select('key').distinct().count()==2
    assert good.groupBy('key').agg(F.countDistinct('value').alias('n')).filter('n>1').count()==1
    clean=good.withColumn('rn',F.row_number().over(Window.partitionBy('key').orderBy('priority'))).filter('rn=1')
    assert clean.count()==2
    assert all(r['value']==1234.5 for r in clean.collect())

def test_source_integrity_rejects_wrong_hash_and_path_escape():
    assert not evidence_ok({'source_url':'https://www.stats.gov.cn/test','source_file':'../outside','source_sha256':'x'})
    assert not evidence_ok({'source_url':'https://example.com/test','source_file':'data/sources/reference_values.json','source_sha256':'x'})


def test_rejected_nonfinite_values_can_be_saved_in_mysql_json():
    import json
    payload=json_safe({'value':float('nan'),'nested':[float('inf')]})
    assert json.dumps(payload,allow_nan=False)
    assert payload=={'value':'nan','nested':['inf']}

def test_real_spark_dual_scope_does_not_change_formal_default(spark):
    raw=frame(spark,[dict(year='2013',period='2013'),dict(year='2019',period='2019'),dict(year='2020',period='2020'),dict(year='2025',period='2025'),dict(year='2012',period='2012'),dict(year='2026',period='2026')])
    df,valid=normalize_and_validate(raw)
    assert {r['year'] for r in df.filter(valid).collect()}=={2020,2025}
    df,valid=normalize_and_validate(raw,'extended')
    assert {r['year'] for r in df.filter(valid).collect()}=={2013,2019,2020,2025}
