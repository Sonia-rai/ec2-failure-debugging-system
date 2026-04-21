import logging
import os
from datetime import datetime
from typing import Optional

import boto3
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from pipeline.graph import get_analysis_graph

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s — %(message)s",
)
logger = logging.getLogger("ec2-debugger")

# ── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="EC2 Failure Debugger",
    description=(
        "Automated EC2 Failure Debugging System — "
        "LangGraph multi-agent pipeline powered by AWS Bedrock (Claude 3.5 Sonnet)"
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Schemas ───────────────────────────────────────────────────────────────────

class AnalyzeRequest(BaseModel):
    instance_id: str = Field(..., description="EC2 instance ID (e.g. i-0abc123def456789a)")
    region: str = Field(default="ap-south-1", description="AWS region")
    lookback_hours: int = Field(default=24, ge=1, le=168, description="Log lookback window (hours)")
    model_id: Optional[str] = Field(
        default=None,
        description="Bedrock model ID override (defaults to env BEDROCK_MODEL_ID)",
    )


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/health", tags=["System"])
async def health_check():
    """Verify AWS connectivity and return caller identity."""
    try:
        region = os.getenv("AWS_DEFAULT_REGION", "ap-south-1")
        sts = boto3.client("sts", region_name=region)
        identity = sts.get_caller_identity()
        return {
            "status": "healthy",
            "aws_account": identity.get("Account"),
            "aws_arn": identity.get("Arn"),
            "region": region,
            "bedrock_model": os.getenv(
                "BEDROCK_MODEL_ID",
                "anthropic.claude-3-5-sonnet-20241022-v2:0",
            ),
            "timestamp": datetime.utcnow().isoformat(),
        }
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"AWS connectivity error: {exc}")


@app.get("/instances", tags=["EC2"])
async def list_instances(region: str = "ap-south-1"):
    """List EC2 instances (running / stopped / pending) in the given region."""
    try:
        ec2 = boto3.client("ec2", region_name=region)
        resp = ec2.describe_instances(
            Filters=[
                {
                    "Name": "instance-state-name",
                    "Values": ["running", "stopped", "pending", "stopping"],
                }
            ]
        )
        instances = []
        for reservation in resp.get("Reservations", []):
            for inst in reservation.get("Instances", []):
                tags = {t["Key"]: t["Value"] for t in inst.get("Tags", [])}
                lt = inst.get("LaunchTime")
                instances.append(
                    {
                        "instance_id": inst["InstanceId"],
                        "name": tags.get("Name", inst["InstanceId"]),
                        "state": inst.get("State", {}).get("Name"),
                        "instance_type": inst.get("InstanceType"),
                        "availability_zone": inst.get("Placement", {}).get(
                            "AvailabilityZone"
                        ),
                        "private_ip": inst.get("PrivateIpAddress"),
                        "public_ip": inst.get("PublicIpAddress"),
                        "launch_time": lt.isoformat() if lt else None,
                        "tags": tags,
                    }
                )
        return {"instances": instances, "count": len(instances), "region": region}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/analyze", tags=["Analysis"])
async def analyze_instance(request: AnalyzeRequest):
    """
    Run the full multi-agent LangGraph debugging pipeline on an EC2 instance.

    Pipeline steps:
      1. collect_data    — Real CloudWatch Logs + Metrics + EC2 Status (parallel)
      2. parallel_skills — 5 Bedrock-powered analysis skills (4 parallel + 1 serial)
      3. aggregate       — Merge, deduplicate, and rank root causes
      4. build_timeline  — Chronological failure event timeline
      5. generate_report — Final structured incident report
    """
    logger.info(f"[/analyze] {request.instance_id} | {request.region} | last {request.lookback_hours}h")

    graph = get_analysis_graph()
    initial_state = {
        "instance_id": request.instance_id,
        "region": request.region,
        "lookback_hours": request.lookback_hours,
        "model_id": request.model_id
        or os.getenv("BEDROCK_MODEL_ID", "anthropic.claude-3-5-sonnet-20241022-v2:0"),
        "raw_logs": {},
        "metrics": {},
        "ec2_data": {},
        "skill_outputs": {},
        "aggregated_results": {},
        "timeline": [],
        "report": {},
        "error": None,
        "progress": [],
    }

    try:
        final_state = graph.invoke(initial_state)
        if final_state.get("error"):
            raise HTTPException(
                status_code=500,
                detail=f"Pipeline error: {final_state['error']}",
            )
        return {"status": "success", "report": final_state.get("report", {})}
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"[/analyze] Unhandled error: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", 8000)),
        reload=True,
    )
