"""Explicit aggregate-only exchange adapters. External calls require operator configuration."""
import hashlib,json,re
from datetime import date
from ..core import DailyAggregate,METRICS
from .knowledge import forecast

def validated_rows(records):
    if not isinstance(records,list) or not 1<=len(records)<=10000:raise ValueError("expected bounded aggregate batch")
    result=[DailyAggregate.model_validate(r) for r in records]
    if len({(r.day,r.platform,r.workflow) for r in result})!=len(result):raise ValueError("duplicate cohort")
    return result
def forecast_cached(client,tenant,report):
    material=json.dumps([tenant,report["start"],report["end"],report["platform"],report["days"]],sort_keys=True)
    key="analytics:forecast:v1:"+hashlib.sha256(material.encode()).hexdigest()
    # Cache only deterministic forecast output, never authorization decisions.
    try:
        cached=client.get(key)
        if cached:return json.loads(cached)
    except Exception:pass
    value=forecast(report)
    try:client.setex(key,120,json.dumps(value))
    except Exception:pass
    return value
def publish_kafka(producer,topic,records,revision):
    if type(revision) is not int or not 1<=revision<=2**63-1:raise ValueError("invalid revision")
    rows=validated_rows(records); failures=[]
    def ack(err,msg):
        if err:failures.append(str(err))
    for row in rows:
        data=row.model_dump(mode="json");data["revision"]=revision
        key="|".join((data["day"],data["platform"],data["workflow"]))
        producer.produce(topic,key=key,value=json.dumps(data),on_delivery=ack)
        producer.poll(0)
    if producer.flush(30) or failures:raise RuntimeError("Kafka delivery incomplete")
    return len(rows)
def export_clickhouse(client,records,revision):
    rows=validated_rows(records)
    if type(revision) is not int or not 1<=revision<=2**63-1:raise ValueError("invalid revision")
    names=["day","platform","workflow",*METRICS,"revision"]
    client.insert("agent_daily",[[getattr(r,n) if n!="revision" else revision for n in names] for r in rows],column_names=names)
    return len(rows)
def export_bigquery(client,table,records,revision):
    """Append validated revisions; queries select the latest revision per cohort."""
    from google.cloud import bigquery
    if not re.fullmatch(r"[\w-]+\.\w+\.\w+",table):raise ValueError("invalid configured table")
    if type(revision) is not int or not 1<=revision<=2**63-1:raise ValueError("invalid revision")
    rows=[{**r.model_dump(mode="json"),"revision":revision} for r in validated_rows(records)]
    job=client.load_table_from_json(rows,table,job_config=bigquery.LoadJobConfig(write_disposition="WRITE_APPEND"))
    job.result(timeout=120)
    return len(rows)
def emit_otel(meter,records):
    """Instrument aggregate import counts, without payloads, identities or request traces."""
    rows=validated_rows(records)
    meter.create_counter("analytics_aggregate_records").add(len(rows))
    return len(rows)
