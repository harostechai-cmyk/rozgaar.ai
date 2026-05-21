import time
import sys
import os
import json
import uuid
import concurrent.futures
import bcrypt
from datetime import datetime, timedelta
from typing import Optional

try:
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../antigravity'))
    from orchestrator import run_pipeline_sync
    ADK_AVAILABLE = True
except Exception:
    ADK_AVAILABLE = False
