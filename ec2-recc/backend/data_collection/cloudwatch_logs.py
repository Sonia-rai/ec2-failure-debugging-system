import logging
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Any, Dict, List, Optional

import boto3

logger = logging.getLogger(__name__)


class CloudWatchLogsCollector:
    """
    Auto-discovers and fetches all CloudWatch log groups related to an EC2 instance.

    Discovery strategy (two-pass):
      1. Check each log group for streams whose name contains the instance_id.
      2. For groups with no named streams, sample-filter log events for the instance_id.
    Both passes run in parallel for speed.
    """

    def __init__(self, region: str):
        self.region = region
        self.client = boto3.client("logs", region_name=region)

    # ── Discovery ──────────────────────────────────────────────────────────

    def _get_all_log_groups(self) -> List[str]:
        """Return every CloudWatch log group name (paginated)."""
        groups: List[str] = []
        paginator = self.client.get_paginator("describe_log_groups")
        for page in paginator.paginate():
            groups.extend(lg["logGroupName"] for lg in page.get("logGroups", []))
        logger.info(f"[CWLogs] Total log groups in account: {len(groups)}")
        return groups

    def _check_group_for_instance(
        self,
        group_name: str,
        instance_id: str,
        start_ms: int,
        end_ms: int,
    ) -> Optional[str]:
        """
        Return group_name if it contains logs for the given instance, else None.
        Two checks are performed:
          1. Stream name prefix = instance_id
          2. filter_log_events with instance_id as pattern (sample: limit=5)
        """
        # Pass 1 – stream name prefix
        try:
            resp = self.client.describe_log_streams(
                logGroupName=group_name,
                logStreamNamePrefix=instance_id,
                limit=1,
            )
            if resp.get("logStreams"):
                return group_name
        except Exception:
            pass

        # Pass 2 – content sampling
        try:
            resp = self.client.filter_log_events(
                logGroupName=group_name,
                startTime=start_ms,
                endTime=end_ms,
                filterPattern=instance_id,
                limit=5,
            )
            if resp.get("events"):
                return group_name
        except self.client.exceptions.ResourceNotFoundException:
            pass
        except Exception as exc:
            logger.debug(f"[CWLogs] Skip {group_name}: {exc}")

        return None

    def discover_relevant_log_groups(
        self, instance_id: str, lookback_hours: int = 24
    ) -> List[str]:
        """
        Auto-discover every log group that contains data for *instance_id*.
        Scans all groups in parallel (up to 20 threads).
        """
        end_ms = int(datetime.utcnow().timestamp() * 1000)
        start_ms = end_ms - lookback_hours * 3_600_000

        all_groups = self._get_all_log_groups()
        logger.info(
            f"[CWLogs] Scanning {len(all_groups)} groups for instance {instance_id} …"
        )

        relevant: List[str] = []
        with ThreadPoolExecutor(max_workers=20) as pool:
            future_map = {
                pool.submit(
                    self._check_group_for_instance,
                    g,
                    instance_id,
                    start_ms,
                    end_ms,
                ): g
                for g in all_groups
            }
            for fut in as_completed(future_map):
                result = fut.result()
                if result:
                    relevant.append(result)
                    logger.info(f"[CWLogs]   ✓ Relevant: {result}")

        logger.info(f"[CWLogs] Discovered {len(relevant)} relevant log groups")
        return relevant

    # ── Fetching ───────────────────────────────────────────────────────────

    def _fetch_group_events(
        self,
        group_name: str,
        start_ms: int,
        end_ms: int,
        max_events: int = 500,
    ) -> List[Dict[str, Any]]:
        """Fetch log events from one log group, sorted by timestamp."""
        events: List[Dict[str, Any]] = []
        try:
            paginator = self.client.get_paginator("filter_log_events")
            for page in paginator.paginate(
                logGroupName=group_name,
                startTime=start_ms,
                endTime=end_ms,
                PaginationConfig={"MaxItems": max_events},
            ):
                for ev in page.get("events", []):
                    events.append(
                        {
                            "timestamp": ev["timestamp"],
                            "timestamp_str": datetime.utcfromtimestamp(
                                ev["timestamp"] / 1000
                            ).isoformat(),
                            "message": ev["message"].strip(),
                            "log_group": group_name,
                            "log_stream": ev.get("logStreamName", ""),
                        }
                    )
                if len(events) >= max_events:
                    break
        except Exception as exc:
            logger.error(f"[CWLogs] Error fetching {group_name}: {exc}")
        return events

    # ── Public entry point ─────────────────────────────────────────────────

    def collect_all_logs(
        self,
        instance_id: str,
        lookback_hours: int = 24,
        max_events_per_group: int = 300,
    ) -> Dict[str, Any]:
        """
        Discover relevant log groups and collect all log events for *instance_id*.

        Returns a structured dict:
        {
            instance_id, log_groups, total_events, events (sorted),
            lookback_hours, time_range
        }
        """
        end_ms = int(datetime.utcnow().timestamp() * 1000)
        start_ms = end_ms - lookback_hours * 3_600_000

        relevant_groups = self.discover_relevant_log_groups(instance_id, lookback_hours)

        if not relevant_groups:
            logger.warning(f"[CWLogs] No log groups found for {instance_id}")
            return {
                "instance_id": instance_id,
                "log_groups": [],
                "total_events": 0,
                "events": [],
                "lookback_hours": lookback_hours,
                "time_range": {
                    "start": datetime.utcfromtimestamp(start_ms / 1000).isoformat(),
                    "end": datetime.utcfromtimestamp(end_ms / 1000).isoformat(),
                },
            }

        all_events: List[Dict[str, Any]] = []
        with ThreadPoolExecutor(max_workers=5) as pool:
            futures = [
                pool.submit(
                    self._fetch_group_events,
                    g,
                    start_ms,
                    end_ms,
                    max_events_per_group,
                )
                for g in relevant_groups
            ]
            for fut in as_completed(futures):
                all_events.extend(fut.result())

        # Chronological sort across all groups
        all_events.sort(key=lambda e: e["timestamp"])

        logger.info(
            f"[CWLogs] Collected {len(all_events)} events from {len(relevant_groups)} groups"
        )
        return {
            "instance_id": instance_id,
            "log_groups": relevant_groups,
            "total_events": len(all_events),
            "events": all_events,
            "lookback_hours": lookback_hours,
            "time_range": {
                "start": datetime.utcfromtimestamp(start_ms / 1000).isoformat(),
                "end": datetime.utcfromtimestamp(end_ms / 1000).isoformat(),
            },
        }
