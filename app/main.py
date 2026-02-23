import base64
import logging
import traceback
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import MAX_IMAGE_SIZE, MODEL_MAP, SUPPORTED_MEDIA_TYPES
from app.ppt_builder import generate_pptx
from app.vision import analyze_image

import asyncio
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("img2ppt")

app = FastAPI(title="Image to PPT Converter")


class NoCacheMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api"):
            return response
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response


app.add_middleware(NoCacheMiddleware)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@app.post("/api/convert")
async def convert(
    file: UploadFile | None = File(None),
    model: str = Form("sonnet"),
):
    if model not in MODEL_MAP:
        raise HTTPException(400, f"Invalid model. Choose from: {', '.join(MODEL_MAP.keys())}")

    if not file or not file.filename:
        raise HTTPException(400, "No image provided.")

    content_type = file.content_type or "application/octet-stream"
    if content_type not in SUPPORTED_MEDIA_TYPES:
        raise HTTPException(400, f"Unsupported file type: {content_type}")

    image_bytes = await file.read()
    if len(image_bytes) > MAX_IMAGE_SIZE:
        raise HTTPException(400, f"Image too large. Max size: {MAX_IMAGE_SIZE // (1024*1024)}MB")

    logger.info(f"Received: {file.filename}, {len(image_bytes)} bytes, type={content_type}, model={model}")

    # Stream Server-Sent Events for progress
    async def event_stream():
        def send_event(event, data):
            return f"event: {event}\ndata: {json.dumps(data)}\n\n"

        try:
            yield send_event("progress", {"step": 1, "total": 4, "message": "Image uploaded, resizing..."})

            # Run vision analysis in a thread (it's blocking subprocess calls)
            loop = asyncio.get_event_loop()
            yield send_event("progress", {"step": 2, "total": 4, "message": "Analyzing image with AI... (this may take 2-5 minutes)"})

            analysis = await loop.run_in_executor(
                None, analyze_image, image_bytes, content_type, model
            )
            logger.info(f"Analysis complete: {len(analysis.shapes)} shapes")

            yield send_event("progress", {"step": 3, "total": 4, "message": f"Found {len(analysis.shapes)} shapes, generating PowerPoint..."})

            pptx_bytes = await loop.run_in_executor(
                None, generate_pptx, analysis
            )
            logger.info(f"PPTX generated: {len(pptx_bytes)} bytes")

            yield send_event("progress", {"step": 4, "total": 4, "message": "Done! Preparing download..."})

            # Send shapes data for the table
            shapes_data = []
            for s in analysis.shapes:
                shapes_data.append({
                    "shape_type": s.shape_type.value,
                    "x": round(s.x_px),
                    "y": round(s.y_px),
                    "w": round(s.width_px),
                    "h": round(s.height_px),
                    "fill": f"rgb({s.fill_color.r},{s.fill_color.g},{s.fill_color.b})" if s.fill_color else "none",
                    "text": s.text.content if s.text else "",
                })
            yield send_event("shapes", {"shapes": shapes_data})

            # Send the pptx as base64 in the final event
            import base64 as b64
            pptx_b64 = b64.b64encode(pptx_bytes).decode("utf-8")
            yield send_event("complete", {"pptx_base64": pptx_b64, "size": len(pptx_bytes)})

        except Exception as e:
            logger.error(f"Pipeline failed:\n{traceback.format_exc()}")
            yield send_event("error", {"message": str(e)})

    return StreamingResponse(event_stream(), media_type="text/event-stream")


app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")
