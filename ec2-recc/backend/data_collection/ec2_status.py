import logging
from typing import Any, Dict

import boto3

logger = logging.getLogger(__name__)


class EC2StatusCollector:
    """
    Collects EC2 instance metadata and status checks via boto3.
    """

    def __init__(self, region: str):
        self.region = region
        self.client = boto3.client("ec2", region_name=region)

    def get_instance_info(self, instance_id: str) -> Dict[str, Any]:
        """Describe the EC2 instance — type, state, IPs, tags, etc."""
        try:
            resp = self.client.describe_instances(InstanceIds=[instance_id])
            reservations = resp.get("Reservations", [])
            if not reservations:
                return {"error": f"Instance {instance_id} not found", "instance_id": instance_id}

            inst = reservations[0]["Instances"][0]
            tags = {t["Key"]: t["Value"] for t in inst.get("Tags", [])}

            launch_time = inst.get("LaunchTime")
            return {
                "instance_id": instance_id,
                "name": tags.get("Name", instance_id),
                "instance_type": inst.get("InstanceType"),
                "state": inst.get("State", {}).get("Name"),
                "launch_time": launch_time.isoformat() if launch_time else None,
                "availability_zone": inst.get("Placement", {}).get("AvailabilityZone"),
                "private_ip": inst.get("PrivateIpAddress"),
                "public_ip": inst.get("PublicIpAddress"),
                "ami_id": inst.get("ImageId"),
                "platform": inst.get("Platform", "linux"),
                "vpc_id": inst.get("VpcId"),
                "subnet_id": inst.get("SubnetId"),
                "security_groups": [sg["GroupName"] for sg in inst.get("SecurityGroups", [])],
                "tags": tags,
            }
        except Exception as exc:
            logger.error(f"[EC2Status] get_instance_info error: {exc}")
            return {"error": str(exc), "instance_id": instance_id}

    def get_instance_status(self, instance_id: str) -> Dict[str, Any]:
        """Fetch system and instance status check results."""
        try:
            resp = self.client.describe_instance_status(
                InstanceIds=[instance_id],
                IncludeAllInstances=True,
            )
            statuses = resp.get("InstanceStatuses", [])
            if not statuses:
                return {"error": "No status data", "instance_id": instance_id}

            s = statuses[0]
            sys_s = s.get("SystemStatus", {})
            inst_s = s.get("InstanceStatus", {})

            def parse_details(details):
                return [
                    {
                        "name": d.get("Name"),
                        "status": d.get("Status"),
                        "impaired_since": str(d.get("ImpairedSince", "")),
                    }
                    for d in details
                ]

            return {
                "instance_id": instance_id,
                "instance_state": s.get("InstanceState", {}).get("Name"),
                "system_status": {
                    "overall": sys_s.get("Status"),
                    "details": parse_details(sys_s.get("Details", [])),
                },
                "instance_status": {
                    "overall": inst_s.get("Status"),
                    "details": parse_details(inst_s.get("Details", [])),
                },
                "is_healthy": (
                    sys_s.get("Status") == "ok" and inst_s.get("Status") == "ok"
                ),
                "scheduled_events": [
                    {
                        "code": ev.get("Code"),
                        "description": ev.get("Description"),
                        "not_before": str(ev.get("NotBefore", "")),
                        "not_after": str(ev.get("NotAfter", "")),
                    }
                    for ev in s.get("Events", [])
                ],
            }
        except Exception as exc:
            logger.error(f"[EC2Status] get_instance_status error: {exc}")
            return {"error": str(exc), "instance_id": instance_id}

    def collect(self, instance_id: str) -> Dict[str, Any]:
        """Collect both instance info and status checks."""
        return {
            "info": self.get_instance_info(instance_id),
            "status": self.get_instance_status(instance_id),
        }
