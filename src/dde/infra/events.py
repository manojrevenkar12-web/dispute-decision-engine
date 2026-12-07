"""Dispute events from SQS into the online feature store.

At-least-once delivery means duplicates and reordering. The consumer applies each event once (event
ids are remembered by the store), deletes a message only after it was applied, and leaves a message
it cannot parse on the queue so the queue's redrive policy moves it to the dead-letter queue.
"""

from __future__ import annotations

import json
from datetime import datetime

from ..features.store import OnlineStore
from ..service.app import days


def apply(store: OnlineStore, event: dict) -> bool:
    t = days(datetime.fromisoformat(event["occurred_at"].replace("Z", "+00:00")))
    if event["type"] == "dispute_received":
        return store.on_dispute(event["event_id"], event["merchant_id"], t)
    if event["type"] in ("dispute_won", "dispute_lost"):
        return store.on_resolution(event["event_id"], event["merchant_id"], event["type"] == "dispute_won")
    raise ValueError(f"unknown event type {event['type']!r}")


def drain(sqs, queue_url: str, store: OnlineStore, max_batches: int = 100) -> dict:
    stats = {"applied": 0, "duplicates": 0, "rejected": 0}
    for _ in range(max_batches):
        msgs = sqs.receive_message(QueueUrl=queue_url, MaxNumberOfMessages=10, WaitTimeSeconds=0).get("Messages", [])
        if not msgs:
            break
        for m in msgs:
            try:
                fresh = apply(store, json.loads(m["Body"]))
            except (ValueError, KeyError, json.JSONDecodeError):
                stats["rejected"] += 1  # stays on the queue; redrive sends it to the DLQ
                continue
            stats["applied" if fresh else "duplicates"] += 1
            sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=m["ReceiptHandle"])
    return stats
