"""Local Spark configuration and JVM-native staging shared by the pipeline and tests."""
import json
import os
import sys

from backend.config import settings


def _configure_local_temp():
    """Keep Spark's launcher files in a directory this process can write on Windows."""
    if os.name != 'nt':
        return
    directory = settings.sqlite_path.parent / 'spark-tmp'
    directory.mkdir(parents=True, exist_ok=True)
    os.environ['TEMP'] = str(directory)
    os.environ['TMP'] = str(directory)


def configure_local_spark():
    _configure_local_temp()
    os.environ.setdefault('SPARK_LOCAL_IP', '127.0.0.1')
    os.environ['PYSPARK_PYTHON'] = sys.executable
    java = settings.spark_java_home
    if java is not None:
        binary = java / 'bin' / ('java.exe' if os.name == 'nt' else 'java')
        if not binary.is_file():
            raise ValueError(f'SPARK_JAVA_HOME 下找不到 {binary.name}')
        os.environ['JAVA_HOME'] = str(java)


def read_json_frame(spark, records, path, schema):
    with path.open('w', encoding='utf-8', newline='\n') as output:
        for record in records:
            output.write(json.dumps(record, ensure_ascii=False) + '\n')
    return spark.read.schema(schema).json(path.resolve().as_uri())
