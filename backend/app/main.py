"""FastAPI WebSocket entry point for sign-language inference."""

from __future__ import annotations

import asyncio
import logging
from collections import Counter
from contextlib import suppress
from typing import Optional

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from app import __version__
from app.config import (
    ALLOWED_ORIGINS,
    FRAME_WINDOW,
    HOST,
    MAX_CONCURRENT_INFERENCE,
    MAX_CONNECTIONS,
    MIN_VOTES,
    MODEL_KIND,
    NO_HAND_VOTES,
    PORT,
)
from app.predictor import Predictor

LOGGER = logging.getLogger("inference")

app = FastAPI(title="Sign Language Inference API", version=__version__)
app.state.active_connections = 0
app.state.inference_semaphore = asyncio.Semaphore(MAX_CONCURRENT_INFERENCE)


def _origin_allowed(origin: Optional[str]) -> bool:
    if not ALLOWED_ORIGINS or "*" in ALLOWED_ORIGINS:
        return True
    return origin in ALLOWED_ORIGINS


@app.get("/")
async def root() -> dict:
    return {"status": "ok", "model": MODEL_KIND}


@app.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "model": MODEL_KIND,
        "connections": app.state.active_connections,
    }


@app.websocket("/predict")
async def predict(websocket: WebSocket) -> None:
    if not _origin_allowed(websocket.headers.get("origin")):
        await websocket.close(code=1008, reason="Origin not allowed")
        return

    await websocket.accept()
    if app.state.active_connections >= MAX_CONNECTIONS:
        await websocket.close(code=1013, reason="Server busy")
        return

    predictor = Predictor()
    app.state.active_connections += 1
    latest_frame: asyncio.Queue[Optional[bytes]] = asyncio.Queue(maxsize=1)
    LOGGER.info("WebSocket connected (%s active)", app.state.active_connections)

    async def read_frames() -> None:
        try:
            while True:
                payload = await websocket.receive_bytes()
                # Drop the previous frame if inference has not consumed it yet.
                with suppress(asyncio.QueueEmpty):
                    latest_frame.get_nowait()
                latest_frame.put_nowait(payload)
        except WebSocketDisconnect:
            pass
        except Exception as exc:  # malformed frame, transport error, etc.
            LOGGER.debug("Receive loop ended: %s", exc)
        finally:
            with suppress(asyncio.QueueEmpty):
                latest_frame.get_nowait()
            with suppress(asyncio.QueueFull):
                latest_frame.put_nowait(None)

    reader = asyncio.create_task(read_frames())
    votes: Counter[str] = Counter()
    frames = 0
    no_hand_frames = 0
    hand_was_present = False

    try:
        while True:
            payload = await latest_frame.get()
            if payload is None:
                break

            async with app.state.inference_semaphore:
                try:
                    label, hand_seen = await asyncio.to_thread(
                        predictor.process, payload
                    )
                except Exception as exc:
                    LOGGER.warning("Frame inference failed: %s", exc)
                    label, hand_seen = None, False

            frames += 1
            if label:
                votes[label] += 1
            if not hand_seen:
                no_hand_frames += 1

            if frames < FRAME_WINDOW:
                continue

            message: Optional[str] = None
            if votes:
                label, count = votes.most_common(1)[0]
                if count >= MIN_VOTES:
                    message = label
                    hand_was_present = True
            elif no_hand_frames >= NO_HAND_VOTES and hand_was_present:
                # Emit a single word separator when the hand leaves the frame.
                message = " "
                hand_was_present = False

            votes.clear()
            frames = 0
            no_hand_frames = 0

            if message:
                await websocket.send_text(message)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        reader.cancel()
        with suppress(asyncio.CancelledError):
            await reader
        predictor.close()
        app.state.active_connections -= 1
        LOGGER.info("WebSocket disconnected (%s active)", app.state.active_connections)


if __name__ == "__main__":
    uvicorn.run(
        app,
        host=HOST,
        port=PORT,
        ws_ping_interval=20,
        ws_ping_timeout=20,
    )
