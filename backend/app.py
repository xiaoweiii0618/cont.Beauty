"""FastAPI bridge between the HTML dashboard and YouCam Skin Analysis."""

from __future__ import annotations

import json
import io
import os
import time
from datetime import date
from pathlib import Path
from typing import Any

import requests
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image, UnidentifiedImageError


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MAX_IMAGE_BYTES = 10 * 1024 * 1024
DEFAULT_BASE_URL = "https://yce-api-01.makeupar.com"
DEFAULT_ACTIONS = ["hd_wrinkle", "hd_pore", "hd_texture", "hd_acne"]

app = FastAPI(title="cont.Beauty API", version="0.1.0")
frontend_origins = [
    origin.strip()
    for origin in os.getenv("FRONTEND_ORIGINS", "").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=frontend_origins,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?$",
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def _read_simple_config(path: Path) -> dict[str, str]:
    """Read the two simple KEY = \"value\" settings without printing secrets."""
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def config_value(name: str, default: str = "") -> str:
    env_value = os.getenv(name, "").strip()
    if env_value:
        return env_value
    for path in (PROJECT_ROOT / ".streamlit" / "secrets.toml", PROJECT_ROOT / "backend" / ".env"):
        value = _read_simple_config(path).get(name, "").strip()
        if value:
            return value
    return default


def api_key() -> str:
    return config_value("YOUCAM_API_KEY")


def base_url() -> str:
    return config_value("YOUCAM_API_BASE", DEFAULT_BASE_URL).rstrip("/")


def actions() -> list[str]:
    raw = config_value("YOUCAM_ACTIONS")
    return [item.strip() for item in raw.split(",") if item.strip()] or DEFAULT_ACTIONS


def api_json(response: requests.Response) -> dict[str, Any]:
    try:
        payload = response.json()
    except ValueError:
        payload = {"raw": response.text}
    if not response.ok:
        raise HTTPException(
            status_code=response.status_code,
            detail=payload.get("error", payload) if isinstance(payload, dict) else payload,
        )
    if not isinstance(payload, dict):
        raise HTTPException(status_code=502, detail="Unexpected YouCam response.")
    return payload


def analyze_with_youcam(image_bytes: bytes, filename: str, content_type: str) -> dict[str, Any]:
    key = api_key()
    if not key:
        raise HTTPException(status_code=503, detail="YOUCAM_API_KEY is not configured on the backend.")

    headers = {"Authorization": f"Bearer {key}"}
    file_info_response = requests.post(
        f"{base_url()}/s2s/v2.1/file/skin-analysis",
        headers={**headers, "Content-Type": "application/json"},
        json={"files": [{
            "content_type": content_type or "image/jpeg",
            "file_name": filename or "skin-selfie.jpg",
            "file_size": len(image_bytes),
        }]},
        timeout=30,
    )
    upload_info = api_json(file_info_response)
    file_info = upload_info["data"]["files"][0]
    upload_request = file_info["requests"][0]

    upload_response = requests.put(
        upload_request["url"],
        headers=upload_request.get("headers", {}),
        data=image_bytes,
        timeout=60,
    )
    if not upload_response.ok:
        raise HTTPException(status_code=502, detail="Image upload to YouCam storage failed.")

    task_response = requests.post(
        f"{base_url()}/s2s/v2.1/task/skin-analysis",
        headers={**headers, "Content-Type": "application/json"},
        json={
            "src_file_id": file_info["file_id"],
            "dst_actions": actions(),
            "format": "json",
            "pf_camera_kit": False,
        },
        timeout=30,
    )
    task_info = api_json(task_response)
    task_id = task_info["data"]["task_id"]

    for _ in range(30):
        status_response = requests.get(
            f"{base_url()}/s2s/v2.1/task/skin-analysis/{task_id}",
            headers=headers,
            timeout=30,
        )
        status_info = api_json(status_response)
        data = status_info.get("data", {})
        task_status = str(data.get("task_status", "")).lower()
        if task_status == "success":
            output = data.get("results", {}).get("output", [])
            scores = {
                str(row.get("type", "")).replace("hd_", ""): row.get("ui_score", row.get("raw_score"))
                for row in output
                if isinstance(row, dict) and row.get("type")
            }
            return {"task_id": task_id, "scores": scores, "data": data}
        if task_status == "error":
            raise HTTPException(status_code=502, detail=data)
        time.sleep(2)

    raise HTTPException(status_code=504, detail="YouCam analysis timed out while polling.")


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "youcam_configured": bool(api_key()), "base_url": base_url()}


@app.post("/analyze-skin")
async def analyze_skin(
    file: UploadFile = File(...),
    checkin_date: str | None = Form(None),
) -> dict[str, Any]:
    selected_date = date.today()
    if checkin_date:
        try:
            selected_date = date.fromisoformat(checkin_date)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="checkin_date must use YYYY-MM-DD format.") from exc
        if selected_date > date.today():
            raise HTTPException(status_code=422, detail="checkin_date cannot be in the future.")
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=415, detail="Please upload a JPG, JPEG, or PNG image.")
    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="The uploaded image is empty.")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image must be smaller than 10 MB.")
    try:
        with Image.open(io.BytesIO(image_bytes)) as image:
            width, height = image.size
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(status_code=415, detail="The uploaded file is not a readable image.") from exc
    short_side = min(width, height)
    if short_side < 1080:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "error_below_min_image_size",
                "error_message": "Input image resolution is too small for HD skin analysis.",
                "width": width,
                "height": height,
                "minimum_short_side": 1080,
            },
        )
    result = analyze_with_youcam(image_bytes, file.filename or "skin-selfie.jpg", file.content_type)
    result["checkin_date"] = selected_date.isoformat()
    return result
