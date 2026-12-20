"""Shared plug-in / plug-out safety switch for each exam agency.

Priority order:
1. Environment variable ENABLE_<AGENCY> (e.g. ENABLE_CSC=false or ENABLE_DOST=true)
2. config.json -> "agencies": { "prc": true, "sc_bar": true, "pnpa": true, "csc": true, "dost": true }
3. Defaults to True if not listed.
"""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG_FILE = ROOT / "config.json"


def is_enabled(agency_key, default=True):
    env_key = f"ENABLE_{agency_key.upper()}"
    env_val = os.environ.get(env_key, "").strip().lower()
    if env_val in ("false", "0", "no", "off"):
        print(f"[SWITCH] {agency_key} is unplugged ({env_key}={env_val}). Exiting cleanly.")
        return False
    if env_val in ("true", "1", "yes", "on"):
        return True
    try:
        cfg = json.loads(CFG_FILE.read_text(encoding="utf-8"))
        agencies = cfg.get("agencies")
        if isinstance(agencies, dict) and agency_key in agencies:
            if not bool(agencies[agency_key]):
                print(f"[SWITCH] {agency_key} is unplugged in config.json (agencies.{agency_key}=false). Exiting cleanly.")
                return False
            return True
    except Exception as e:
        print(f"[SWITCH] Could not read config.json ({e}); using default={default}.")
    return default
