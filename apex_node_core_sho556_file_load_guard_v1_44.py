import os
import sys
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.44.0-sho556-file-load-guard"
LOG_FILE = "apex_node_core.log"
REPORT_FILE = "apex_node_file_load_v1_44.json"

RED = "\033[91m"
GREEN = "\033[92m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def red_text(msg):
    return f"{RED}{BOLD}{msg}{RESET}"


def green_text(msg):
    return f"{GREEN}{msg}{RESET}"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    if level in ("ERROR", "WARN", "CRITICAL"):
        print(red_text(line))
    else:
        print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def sho556_digest(material_str):
    raw = material_str.encode("utf-8")
    h1 = hashlib.sha512(b"SHO556:A:" + raw).hexdigest()
    h2 = hashlib.sha3_512(b"SHO556:B:" + raw).hexdigest()
    return (h1 + h2)[:139]


def scan_file_load(target_dir=".", max_files=500, max_total_mb=250.0):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    clean_max_files = max(1, int(max_files))
    clean_max_mb = max(0.1, float(max_total_mb))

    if not os.path.isdir(target_dir):
        msg = f"[ERROR] Directory not found: '{target_dir}'"
        print(red_text(msg))
        write_log("ERROR", msg)
        return

    file_count = 0
    total_bytes = 0
    largest_file = {"name": None, "bytes": 0}
    ext_counts = {}

    for root, _, files in os.walk(target_dir):
        for fname in files:
            fpath = os.path.join(root, fname)
            try:
                if os.path.islink(fpath):
                    continue
                sz = os.path.getsize(fpath)
            except Exception as exc:
                err = f"[ERROR] Cannot read file '{fpath}': {exc}"
                print(red_text(err))
                write_log("ERROR", err)
                continue

            file_count += 1
            total_bytes += sz
            if sz > largest_file["bytes"]:
                largest_file = {"name": fpath, "bytes": sz}

            ext = os.path.splitext(fname)[1].lower() or "<none>"
            ext_counts[ext] = ext_counts.get(ext, 0) + 1

    total_mb = round(total_bytes / (1024 * 1024), 4)
    file_util_pct = round((file_count / clean_max_files) * 100.0, 2)
    mb_util_pct = round((total_mb / clean_max_mb) * 100.0, 2)
    overloaded = (file_count > clean_max_files) or (total_mb > clean_max_mb)
    status = "OVERLOAD" if overloaded else "HEALTHY"

    proof = sho556_digest(f"LOAD:{target_dir}:files={file_count}:bytes={total_bytes}:{now_str}")

    report = {
        "scanned_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "target_dir": os.path.abspath(target_dir),
        "status": status,
        "file_count": file_count,
        "max_files_limit": clean_max_files,
        "file_capacity_pct": file_util_pct,
        "total_bytes": total_bytes,
        "total_mb": total_mb,
        "max_mb_limit": clean_max_mb,
        "size_capacity_pct": mb_util_pct,
        "largest_file": largest_file,
        "extensions": ext_counts,
        "sho556_load_proof": proof,
    }

    with open(REPORT_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 FILE & STORAGE LOAD GUARD ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Target Path     : {report['target_dir']}")
    print(f"  Load Status     : {red_text(status) if overloaded else green_text(status)}")
    print(f"  Files Load      : {file_count}/{clean_max_files} files ({file_util_pct}%)")
    print(f"  Storage Load    : {total_mb} MB / {clean_max_mb} MB ({mb_util_pct}%)")
    if largest_file["name"]:
        print(f"  Largest File    : {largest_file['name']} ({largest_file['bytes']} bytes)")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {REPORT_FILE}")
    print("=" * 78)

    if overloaded:
        warn_msg = f"[ERROR] File/storage load threshold exceeded! files={file_count}/{clean_max_files}, size={total_mb}/{clean_max_mb}MB"
        print(red_text(warn_msg))
        write_log("ERROR", warn_msg)
    else:
        write_log("INFO", f"File load HEALTHY | files={file_count}/{clean_max_files} | size={total_mb}MB/{clean_max_mb}MB")


def main():
    args = sys.argv[1:]
    tdir = args[0] if len(args) > 0 else "."
    max_f = int(args[1]) if len(args) > 1 and args[1].isdigit() else 500
    max_mb = float(args[2]) if len(args) > 2 else 250.0
    scan_file_load(target_dir=tdir, max_files=max_f, max_total_mb=max_mb)


if __name__ == "__main__":
    main()
