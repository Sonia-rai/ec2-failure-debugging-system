import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import boto3

logger = logging.getLogger(__name__)

# Metrics to collect — covers both default EC2 and CloudWatch Agent namespaces
METRIC_DEFINITIONS: List[Dict[str, str]] = [
    # Always available via AWS/EC2
    {"namespace": "AWS/EC2", "name": "CPUUtilization",          "stat": "Average"},
    {"namespace": "AWS/EC2", "name": "NetworkIn",               "stat": "Sum"},
    {"namespace": "AWS/EC2", "name": "NetworkOut",              "stat": "Sum"},
    {"namespace": "AWS/EC2", "name": "DiskReadBytes",           "stat": "Sum"},
    {"namespace": "AWS/EC2", "name": "DiskWriteBytes",          "stat": "Sum"},
    {"namespace": "AWS/EC2", "name": "DiskReadOps",             "stat": "Sum"},
    {"namespace": "AWS/EC2", "name": "DiskWriteOps",            "stat": "Sum"},
    {"namespace": "AWS/EC2", "name": "StatusCheckFailed",       "stat": "Maximum"},
    {"namespace": "AWS/EC2", "name": "StatusCheckFailed_Instance", "stat": "Maximum"},
    {"namespace": "AWS/EC2", "name": "StatusCheckFailed_System",   "stat": "Maximum"},
    # Available when CloudWatch Agent is installed
    {"namespace": "CWAgent", "name": "mem_used_percent",        "stat": "Average"},
    {"namespace": "CWAgent", "name": "disk_used_percent",       "stat": "Average"},
    {"namespace": "CWAgent", "name": "cpu_usage_user",          "stat": "Average"},
    {"namespace": "CWAgent", "name": "cpu_usage_system",        "stat": "Average"},
    {"namespace": "CWAgent", "name": "net_bytes_recv",          "stat": "Sum"},
    {"namespace": "CWAgent", "name": "net_bytes_sent",          "stat": "Sum"},
]


class CloudWatchMetricsCollector:
    """
    Fetches CloudWatch metrics for an EC2 instance.
    Gracefully skips metrics that are unavailable (e.g. CWAgent not installed).
    """

    def __init__(self, region: str):
        self.region = region
        self.client = boto3.client("cloudwatch", region_name=region)

    def _fetch_one_metric(
        self,
        instance_id: str,
        namespace: str,
        metric_name: str,
        stat: str,
        start_time: datetime,
        end_time: datetime,
        period: int,
    ) -> Optional[Dict[str, Any]]:
        """Fetch a single metric timeseries. Returns None if unavailable."""
        try:
            dimensions = [{"Name": "InstanceId", "Value": instance_id}]
            resp = self.client.get_metric_statistics(
                Namespace=namespace,
                MetricName=metric_name,
                Dimensions=dimensions,
                StartTime=start_time,
                EndTime=end_time,
                Period=period,
                Statistics=[stat],
            )
            datapoints = sorted(
                resp.get("Datapoints", []), key=lambda x: x["Timestamp"]
            )
            if not datapoints:
                return None

            values = [dp.get(stat, 0) for dp in datapoints]
            return {
                "metric_name": metric_name,
                "namespace": namespace,
                "stat": stat,
                "datapoints": [
                    {
                        "timestamp": dp["Timestamp"].isoformat(),
                        "value": round(dp.get(stat, 0), 4),
                    }
                    for dp in datapoints
                ],
                "stats": {
                    "min":    round(min(values), 4),
                    "max":    round(max(values), 4),
                    "avg":    round(sum(values) / len(values), 4),
                    "latest": round(values[-1], 4),
                },
            }
        except Exception as exc:
            logger.debug(f"[CWMetrics] Skipping {namespace}/{metric_name}: {exc}")
            return None

    def _build_summary(self, metrics: Dict[str, Any]) -> Dict[str, Any]:
        """Derive human-readable health summary from metric stats."""
        summary: Dict[str, Any] = {"alerts": []}

        cpu = metrics.get("cpuutilization")
        if cpu:
            peak = cpu["stats"]["max"]
            summary["cpu_peak_pct"] = peak
            if peak > 95:
                summary["alerts"].append(f"CRITICAL: CPU peaked at {peak:.1f}%")
            elif peak > 80:
                summary["alerts"].append(f"WARNING: CPU peaked at {peak:.1f}%")

        mem = metrics.get("mem_used_percent")
        if mem:
            peak = mem["stats"]["max"]
            summary["memory_peak_pct"] = peak
            if peak > 95:
                summary["alerts"].append(f"CRITICAL: Memory peaked at {peak:.1f}%")
            elif peak > 85:
                summary["alerts"].append(f"WARNING: Memory peaked at {peak:.1f}%")

        disk = metrics.get("disk_used_percent")
        if disk:
            peak = disk["stats"]["max"]
            summary["disk_peak_pct"] = peak
            if peak > 90:
                summary["alerts"].append(f"CRITICAL: Disk usage at {peak:.1f}%")
            elif peak > 80:
                summary["alerts"].append(f"WARNING: Disk usage at {peak:.1f}%")

        scf = metrics.get("statuscheckfailed")
        if scf and scf["stats"]["max"] > 0:
            summary["status_check_failed"] = True
            summary["alerts"].append("CRITICAL: Status check failures detected")

        return summary

    def collect_all_metrics(
        self,
        instance_id: str,
        lookback_hours: int = 24,
        period_seconds: int = 300,
    ) -> Dict[str, Any]:
        """
        Collect all available metrics for the EC2 instance over the lookback window.
        Missing metrics (no datapoints) are silently omitted.
        """
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(hours=lookback_hours)

        metrics: Dict[str, Any] = {}
        for m in METRIC_DEFINITIONS:
            result = self._fetch_one_metric(
                instance_id=instance_id,
                namespace=m["namespace"],
                metric_name=m["name"],
                stat=m["stat"],
                start_time=start_time,
                end_time=end_time,
                period=period_seconds,
            )
            if result:
                metrics[m["name"].lower()] = result

        logger.info(
            f"[CWMetrics] Collected {len(metrics)} metric streams for {instance_id}"
        )

        return {
            "instance_id": instance_id,
            "time_range": {
                "start": start_time.isoformat(),
                "end": end_time.isoformat(),
            },
            "period_seconds": period_seconds,
            "metrics": metrics,
            "available_metrics": list(metrics.keys()),
            "summary": self._build_summary(metrics),
        }
