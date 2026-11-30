"""Document current V2 acceptance gaps with isolated in-memory Spark fixtures.

This is a diagnostic, not a statement that V3 requirements pass. No test
fixtures or probe results are inserted into the research fact table.
"""
import json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pyspark.sql import SparkSession,types as T
from pipeline.cleaning import normalize_and_validate
from pipeline.run import FIELDS
os.environ['SPARK_LOCAL_IP']='127.0.0.1';os.environ['PYSPARK_PYTHON']=sys.executable
spark=SparkSession.builder.master('local[2]').appName('S0AcceptanceGapProbe').config('spark.ui.enabled','false').config('spark.driver.bindAddress','127.0.0.1').getOrCreate()
spark.sparkContext.setLogLevel('ERROR')
try:
    base=dict(city='北京',region='探针测试区',year='2023',period='2023',frequency='annual',population='城镇',indicator='可支配收入',value='1234.5',unit='元/人',statistic='level',scope='core',source_url='https://www.stats.gov.cn/fixture',source_file='data/fixture',source_locator='S0 synthetic in-memory only',source_sha256='fixture',verification='待逐格复核',priority='10',publication_year='2024',_source_ok=True)
    cases={'unreviewed':{},'unknown_indicator':{'indicator':'非字典指标'},'unknown_unit':{'unit':'未登记单位'},'unknown_statistic':{'statistic':'未登记统计量'},'historical_2019':{'year':'2019','period':'2019'}}
    result=[]
    schema=T.StructType([T.StructField(k,T.StringType()) for k in FIELDS]+[T.StructField('_source_ok',T.BooleanType(),False)])
    for case,patch in cases.items():
        df,valid=normalize_and_validate(spark.createDataFrame([{**base,**patch}],schema))
        result.append({'case':case,'v2Accepted':df.filter(valid).count()==1,'fixtureSourceCheckBypassedForIsolation':True})
    path=Path(__file__).resolve().parents[1]/'outputs/v3/s0/risk_probe.json'
    path.write_text(json.dumps({'notAnAcceptancePass':True,'researchDatabaseWritten':False,'cases':result},ensure_ascii=False,indent=2))
    print(json.dumps(result,ensure_ascii=False))
finally:spark.stop()
