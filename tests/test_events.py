import json

import boto3
from moto import mock_aws

from dde.features.store import OnlineStore
from dde.infra.events import drain


@mock_aws
def test_drain_applies_once_and_leaves_bad_messages():
    sqs = boto3.client("sqs", region_name="eu-west-1")
    url = sqs.create_queue(QueueName="disputes", Attributes={"VisibilityTimeout": "0"})["QueueUrl"]
    events = [
        {"event_id": "e1", "type": "dispute_received", "merchant_id": "m1", "occurred_at": "2026-11-01T09:00:00Z"},
        {"event_id": "e2", "type": "dispute_won", "merchant_id": "m1", "occurred_at": "2026-11-20T09:00:00Z"},
        {"event_id": "e2", "type": "dispute_won", "merchant_id": "m1", "occurred_at": "2026-11-20T09:00:00Z"},
        {"event_id": "e3", "type": "dispute_lost", "merchant_id": "m1", "occurred_at": "2026-11-21T09:00:00Z"},
    ]
    for e in events:
        sqs.send_message(QueueUrl=url, MessageBody=json.dumps(e))
    sqs.send_message(QueueUrl=url, MessageBody="not json")
    store = OnlineStore()
    stats = drain(sqs, url, store, max_batches=3)
    assert stats["applied"] == 3 and stats["duplicates"] == 1 and stats["rejected"] >= 1
    assert store.resolved["m1"] == 2 and store.wins["m1"] == 1
    left = sqs.get_queue_attributes(QueueUrl=url, AttributeNames=["ApproximateNumberOfMessages"])["Attributes"]
    assert left["ApproximateNumberOfMessages"] == "1"
