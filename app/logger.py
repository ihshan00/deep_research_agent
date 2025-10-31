from collections import defaultdict
from datetime import datetime
import os
from typing import Dict
from .models import ResearchState
_session_logs = defaultdict(list)
_session_done = {}
_session_states: Dict[str, ResearchState] = {}
LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

def log(session_id: str, message: str):
    timestamped = f"[{datetime.now().isoformat(timespec='seconds')}] {message}"
    _session_logs[session_id].append(timestamped)
    with open(os.path.join(LOG_DIR, f"{session_id}.log"), "a") as f:
        f.write(timestamped + "\n")

def get_logs(session_id: str) -> list:
    return _session_logs.get(session_id, [])

def mark_done(session_id: str):
    _session_done[session_id] = True

def is_session_done(session_id: str) -> bool:
    return _session_done.get(session_id, False)

def reset_session(session_id: str):
    _session_logs[session_id] = []
    _session_done.pop(session_id, None)
    
def save_state(session_id: str, state: ResearchState):
    _session_states[session_id] = state

def get_state(session_id: str) -> ResearchState:  
    return _session_states.get(session_id)