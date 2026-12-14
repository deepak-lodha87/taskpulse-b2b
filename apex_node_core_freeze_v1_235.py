import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
FREEZE_TAG = "CHAIN_FROZEN_AT_V1_235"
LOG_FILE = "apex_node_core.log"
POST_FINAL_SEAL_GUARD_FILE = "apex_node_maintenance_package_post_final_seal_continuity_guard_v1_235.json"
FREEZE_FILE = "apex_freeze_v1_235.json"


def sho556_digest(material_str):
    raw = material_str.encode("utf-8")
    h1 = hashlib.sha512(b"SHO556:A:" + raw).hexdigest()
    h2 = hashlib.sha3_512(b"SHO556:B:" + raw).hexdigest()
    return (h1 + h2)[:139]


def run_freeze():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    v235_exists = os.path.isfile(POST_FINAL_SEAL_GUARD_FILE)
    v235_pass = False

    if v235_exists:
        try:
            with open(POST_FINAL_SEAL_GUARD_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
            v235_pass = isinstance(d, dict) and d.get("gate_result") == "PASS"
        except Exception:
            v235_pass = False

    freeze_record = {
        "frozen_at": now_str,
        "server_name": SERVER_NAME,
        "freeze_tag": FREEZE_TAG,
        "stopped_at_checkpoint": "v1.235",
        "v1_235_artifact_present": v235_exists,
        "v1_235_gate_pass": v235_pass,
        "next_phase": "FUNCTIONAL_MODULES (apex_server.py -> apex_doctor.py -> apex_worker.py)",
        "sho556_freeze_digest": sho556_digest(f"{SERVER_NAME}:{FREEZE_TAG}:{v235_pass}:{now_str}"),
    }

    with open(FREEZE_FILE, "w", encoding="utf-8") as out:
        json.dump(freeze_record, out, indent=2, ensure_ascii=False)

    line = f"[{now_str}] [{SERVER_NAME}] [{FREEZE_TAG}] Verification chain closed at v1.235 -> {FREEZE_FILE}"
    print(line)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as lf:
            lf.write(line + "\n")
    except Exception:
        pass


if __name__ == "__main__":
    run_freeze()
