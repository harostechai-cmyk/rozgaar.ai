import sys
import os
import asyncio
import json
import time
from pathlib import Path
from dotenv import load_dotenv

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../backend"))
sys.path.insert(0, os.path.dirname(__file__))

# Load .env from project root before any ADK/genai imports
load_dotenv(Path(__file__).parent.parent / ".env")

# Vertex AI + ADC — no API key needed, uses gcloud credentials
# These must be set before google.adk / google.genai are imported
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "1"
os.environ["GOOGLE_CLOUD_PROJECT"]       = os.getenv("GOOGLE_CLOUD_PROJECT", "rozgaar-ai-2026-496706")
os.environ["GOOGLE_CLOUD_LOCATION"]      = os.getenv("GOOGLE_CLOUD_LOCATION", "global")

from google.adk import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from agents.rozgaar_agent import rozgaar_agent
from db import get_db, generate_trace_id

APP_NAME = "rozgaar-ai"


async def run_adk_pipeline(session_id: str, user_message: str) -> dict:
    # Fresh session service per request — ADC credentials used automatically
    session_service = InMemorySessionService()
    await session_service.create_session(
        app_name=APP_NAME,
        user_id="user_" + session_id,
        session_id=session_id,
    )

    runner = Runner(
        agent=rozgaar_agent,
        app_name=APP_NAME,
        session_service=session_service,
    )

    content = types.Content(
        role="user",
        parts=[types.Part(text=user_message)],
    )

    events     = []
    final_text = ""
    t_start    = time.time()

    async for event in runner.run_async(
        user_id="user_" + session_id,
        session_id=session_id,
        new_message=content,
    ):
        event_dict = {
            "type":   type(event).__name__,
            "author": getattr(event, "author", None),
        }

        if hasattr(event, "content") and event.content:
            for part in event.content.parts:
                if hasattr(part, "text") and part.text:
                    final_text += part.text
                    event_dict["text"] = part.text[:200]
                if hasattr(part, "function_call") and part.function_call:
                    event_dict["tool_call"] = part.function_call.name
                if hasattr(part, "function_response") and part.function_response:
                    event_dict["tool_response"] = part.function_response.name

        events.append(event_dict)

    latency_ms = round((time.time() - t_start) * 1000)
    trace_id   = generate_trace_id()

    conn = get_db()
    try:
        conn.execute(
            """
            INSERT INTO agent_traces (id, session_id, steps, latency_ms)
            VALUES (?, ?, ?, ?)
            """,
            (trace_id, session_id, json.dumps(events, ensure_ascii=False), latency_ms),
        )
        conn.commit()
    finally:
        conn.close()

    return {
        "adk_used":       True,
        "final_response": final_text,
        "events":         events,
        "session_id":     session_id,
        "trace_id":       trace_id,
        "latency_ms":     latency_ms,
        "status":         "completed",
    }


def run_pipeline_sync(session_id: str, user_message: str) -> dict:
    try:
        try:
            loop = asyncio.get_event_loop()
            if loop.is_closed():
                raise RuntimeError("closed")
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        return loop.run_until_complete(
            run_adk_pipeline(session_id, user_message)
        )
    except Exception as e:
        return {
            "adk_used": False,
            "error":    str(e),
            "status":   "failed",
        }
