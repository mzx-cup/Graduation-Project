import math
from collections import Counter

from .spark_io import read_json_frame

def score_records(records):
    keys=['urbanIncome','ruralIncome','urbanConsumption','ruralConsumption','incomeRatio','consumptionRatio']
    for r in records:
        r.update(incomeRatio=r['urbanIncome']/r['ruralIncome'],consumptionRatio=r['urbanConsumption']/r['ruralConsumption'],incomeGap=r['urbanIncome']-r['ruralIncome'],consumptionGap=r['urbanConsumption']-r['ruralConsumption'],urbanRate=r['urbanConsumption']/r['urbanIncome']*100,ruralRate=r['ruralConsumption']/r['ruralIncome']*100)
    normalized={};diversity={}
    for key in keys:
        lo=min(r[key] for r in records);hi=max(r[key] for r in records)
        zs=[(r[key]-lo)/(hi-lo) if hi!=lo else 0 for r in records]
        if key.endswith('Ratio'):zs=[1-z for z in zs]
        normalized[key]=zs;total=sum(zs)
        ps=[z/total if total else 0 for z in zs]
        diversity[key]=1+sum(p*math.log(p) for p in ps if p)/math.log(len(records)) if total else 0
    denom=sum(diversity.values());weights={k:d/denom if denom else 1/len(keys) for k,d in diversity.items()}
    for i,r in enumerate(records):
        r['normalized']={k:normalized[k][i]*100 for k in keys}
        r['score']=sum(normalized[k][i]*weights[k] for k in keys)*100
    return weights

def clustering(spark,records,input_path):
    from pyspark.ml.clustering import KMeans
    from pyspark.ml.evaluation import ClusteringEvaluator
    from pyspark.ml.feature import StandardScaler,VectorAssembler

    rows=[]
    for r in records:
        for pop,prefix in [('城镇','urban'),('农村','rural')]:
            income=r[prefix+'Income'];consumption=r[prefix+'Consumption']
            rows.append({'city':r['city'],'year':r['year'],'population':pop,'income':float(income),'consumption':float(consumption),'consumption_rate':float(consumption/income*100)})
    data=read_json_frame(spark, rows, input_path,
                         'city STRING, year INT, population STRING, income DOUBLE, consumption DOUBLE, consumption_rate DOUBLE')
    assembled=VectorAssembler(inputCols=['income','consumption','consumption_rate'],outputCol='raw_features').transform(data)
    scaler=StandardScaler(inputCol='raw_features',outputCol='features',withMean=True,withStd=True).fit(assembled)
    scaled=scaler.transform(assembled).cache()
    candidates=[];best=None
    for k in [2,3,4]:
        model=KMeans(k=k,seed=42,featuresCol='features',maxIter=60,tol=1e-5).fit(scaled)
        pred=model.transform(scaled).cache()
        sizes={str(r['prediction']):r['count'] for r in pred.groupBy('prediction').count().collect()}
        silhouette=ClusteringEvaluator(featuresCol='features',predictionCol='prediction').evaluate(pred)
        eligible=len(sizes)==k and min(sizes.values())>=2
        candidate={'k':k,'silhouette':silhouette,'sse':float(model.summary.trainingCost),'clusterSizes':sizes,'eligible':eligible}
        candidates.append(candidate)
        if eligible and (best is None or silhouette>best[0]['silhouette']):
            best=(candidate,[{**r.asDict(),'cluster':int(r['prediction'])} for r in pred.select('city','year','population','income','consumption','consumption_rate','prediction').collect()])
        pred.unpersist()
    scaled.unpersist()
    if best is None:raise RuntimeError('No clustering model meets the minimum cluster size')
    points=best[1]
    for p in points:p.pop('prediction',None)
    summaries=[]
    for cluster in sorted({p['cluster'] for p in points}):
        ps=[p for p in points if p['cluster']==cluster]
        summaries.append({'cluster':cluster,'count':len(ps),'income':sum(p['income'] for p in ps)/len(ps),'consumption':sum(p['consumption'] for p in ps)/len(ps),'consumptionRate':sum(p['consumption_rate'] for p in ps)/len(ps),'populationCounts':dict(Counter(p['population'] for p in ps))})
    return {'algorithm':'PySpark MLlib KMeans','mode':'exploratory','seed':42,'features':['人均可支配收入','人均消费支出','消费率'],'standardization':'StandardScaler withMean=True, withStd=True','sampleCount':len(points),'selectedK':best[0]['k'],'silhouette':best[0]['silhouette'],'candidates':candidates,'clusters':summaries,'points':points,'period':'2020—2025','limitations':['城市—年度—城乡观测有时序相关，48条不是48户独立住户样本','轮廓系数用于探索性分组，不代表因果或预测准确率','全部研究期样本参与标准化与聚类；没有伪造训练/测试精度']}
