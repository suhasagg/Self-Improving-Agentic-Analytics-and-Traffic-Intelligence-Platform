"""Explicit operator transport of pre-aggregated, approved snapshots."""
import argparse,json,os
from pathlib import Path
from .integrations import validated_rows,publish_kafka,export_clickhouse,export_bigquery,emit_otel

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("destination",choices=["kafka","clickhouse","bigquery","otel"])
    parser.add_argument("file",type=Path)
    parser.add_argument("--revision",type=int,default=1)
    args=parser.parse_args()
    if args.file.stat().st_size>16*1024*1024:parser.error("file too large")
    records=json.loads(args.file.read_text());validated_rows(records)
    if args.destination=="kafka":
        from confluent_kafka import Producer
        config=json.loads(Path(os.environ["ANALYTICS_KAFKA_CONFIG"]).read_text())
        config.update({"enable.idempotence":True,"acks":"all"})
        count=publish_kafka(Producer(config),os.environ["ANALYTICS_KAFKA_TOPIC"],records,args.revision)
    elif args.destination=="clickhouse":
        import clickhouse_connect
        config=json.loads(Path(os.environ["ANALYTICS_CLICKHOUSE_CONFIG"]).read_text())
        client=clickhouse_connect.get_client(**config)
        try:count=export_clickhouse(client,records,args.revision)
        finally:client.close()
    elif args.destination=="bigquery":
        from google.cloud import bigquery
        count=export_bigquery(bigquery.Client(),os.environ["ANALYTICS_BIGQUERY_TABLE"],records,args.revision)
    else:
        from opentelemetry.sdk.metrics import MeterProvider
        from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
        from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
        provider=MeterProvider(metric_readers=[PeriodicExportingMetricReader(OTLPMetricExporter())])
        try:count=emit_otel(provider.get_meter("agent-analytics"),records);provider.force_flush()
        finally:provider.shutdown()
    print(f"Processed {count} authorized aggregate rows through {args.destination}")

if __name__=="__main__":main()
