"""Shared real Spark transformations used by production and isolated tests."""
from pyspark.sql import functions as F
from backend.research import research_scope
KEY_FIELDS=['city', 'region', 'period', 'frequency', 'population', 'indicator', 'unit', 'statistic']

def normalize_and_validate(df, scope_name="formal"):
    window=research_scope(scope_name)
    for field in ['city','region','population','indicator','unit','statistic','scope']:
        df=df.withColumn(field,F.trim(F.regexp_replace(F.col(field),'[\\u00a0\\u3000]',' ')))
    df=df.withColumn('year',F.col('year').cast('int')).withColumn('value',F.regexp_replace('value','[,，\\s]','').cast('double')).withColumn('priority',F.coalesce(F.col('priority').cast('int'),F.lit(100))).withColumn('publication_year',F.coalesce(F.col('publication_year').cast('int'),F.lit(0)))
    df=df.withColumn('key',F.sha2(F.concat_ws('\u001f',*[F.col(f) for f in KEY_FIELDS]),256))
    required=F.lit(True)
    for field in KEY_FIELDS+['city','source_url','source_file','source_locator','source_sha256']:
        required=required&F.col(field).isNotNull()&(F.length(F.col(field))>0)
    valid=required&F.col('value').isNotNull()&(~F.isnan('value'))&(F.abs('value')<1e15)&F.col('year').between(window['startYear'],window['endYear'])&F.col('city').isin(['北京','上海','天津','重庆'])&F.col('population').isin(['城镇','农村','全体'])&F.col('_source_ok')
    nonnegative=(~(F.col('indicator').isin(['可支配收入','消费支出'])|F.col('indicator').startswith('消费构成/')))|(F.col('value')>=0)
    period_ok=((F.col('frequency')=='annual') & (F.col('period')==F.col('year').cast('string'))) | ((F.col('frequency')=='quarterly') & F.col('period').rlike(r'^20[0-9]{2}Q[1-4]$') & (F.substring('period',1,4)==F.col('year').cast('string'))) | ((F.col('frequency')=='monthly') & F.col('period').rlike(r'^20[0-9]{2}-(0[1-9]|1[0-2])$') & (F.substring('period',1,4)==F.col('year').cast('string')))
    valid=F.coalesce(valid&nonnegative&period_ok&F.col('scope').isin(['core','auxiliary']),F.lit(False))
    return df, valid
