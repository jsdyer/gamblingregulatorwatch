#!/usr/bin/env python3
"""Refresh sources independently. Retain the previous complete capture on failure."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import json
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from model import PAUSED, ROOT, active_regulators, edition, read
from cga_profile import certificate_receipt


def collect(regulator):
    if regulator in PAUSED:
        raise ValueError(f"Register collection paused for {regulator}")
    filename = regulator + ".json"
    with TemporaryDirectory() as directory:
        work = Path(directory)
        shutil.copytree(ROOT/"collectors", work/"collectors",ignore=shutil.ignore_patterns("__pycache__"))
        (work/"sources").mkdir()
        (work/"config").mkdir()
        shutil.copy2(ROOT/"config/paused-regulators.json", work/"config")
        cached = ROOT/"sources"/filename
        captured = work/"sources"/filename
        shutil.copy2(cached, captured)
        if regulator in {"aglc", "mgcb", "njccc", "ngc"}:
            args = ["north_america.py", regulator]
        elif regulator in {"agco", "tobique", "kahnawake"}:
            args = ["canadian_registers.py", regulator]
        else:
            args = [regulator+".py"]
            if regulator in {"ukgc", "ksa"}:
                args.extend(["--output", str(captured)])
        try:
            subprocess.run([sys.executable, str(work/"collectors"/args[0]), *args[1:]],
                           cwd=work, check=True, timeout=720)
            source = read(captured)
            if source["id"] != regulator or not source["licences"] or not source.get("checked_at"):
                raise ValueError("Collector output needs a dated register")
            edition([source])
            if regulator == 'cga':
                certificate_receipt(source)
            pending = cached.with_suffix(".tmp")
            shutil.copyfile(captured, pending)
            pending.replace(cached)
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            print(f"Retained {regulator} after collection error: {error}", file=sys.stderr)
            return regulator, False
    return regulator, True


def main():
    regulators = active_regulators(ROOT)
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = dict(pool.map(collect, regulators))
    if not any(results.values()):
        raise SystemExit("All source checks failed. The published edition is retained.")
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    path = ROOT/"sources/check.json"
    previous = read(path) if path.exists() else {}
    receipt = {"last_attempt": timestamp, "failed_sources":[k for k,ok in results.items() if not ok],
               "source_checks": dict(previous.get("source_checks",{}))}
    # Carry a dated independent review only while that source remains on the
    # reviewed copy. A later successful collector supersedes the review.
    prior_notes = {rid:note for rid,note in previous.get("independent_checks",{}).items()
                   if rid in receipt["failed_sources"] and
                   note.get("checked_at","") >= receipt["source_checks"].get(rid,"")}
    if prior_notes:
        receipt["independent_checks"] = prior_notes
    if previous.get("checked_at"):
        receipt["checked_at"] = previous["checked_at"]
    receipt["source_checks"].update({k:timestamp for k,ok in results.items() if ok})
    inbox = ROOT/"sources/notice-index.json"
    try:
        check = subprocess.run([sys.executable,str(ROOT/"collectors/notice_index.py")],cwd=ROOT,timeout=420)
        if check.returncode not in (0,1) or not inbox.exists():
            raise ValueError("Unable to validate publication indexes")
        failures = [s["regulator"] for s in read(inbox)["sources"] if s["availability"]=="unavailable"]
        receipt["failed_notice_indexes"] = failures or (["notice collection"] if check.returncode else [])
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as error:
        print(f"Retaining publication inbox after error: {error}",file=sys.stderr)
        receipt["failed_notice_indexes"]=["notice collection"]
    try:
        warnings = subprocess.run([sys.executable,str(ROOT/"collectors/operator_warnings.py")],cwd=ROOT,timeout=180)
        receipt["failed_warning_lists"] = ["domain warnings"] if warnings.returncode else []
    except (OSError, subprocess.SubprocessError) as error:
        print(f"Retaining warning lists after error: {error}", file=sys.stderr)
        receipt["failed_warning_lists"] = ["domain warnings"]
    if "cga" in results:
        checks = certificate_receipt(read(ROOT/"sources/cga.json"))
        receipt["failed_certificate_checks"] = [c["licence_id"] for c in checks if c["state"] != "verified"]
    if not any(receipt.get(key) for key in ("failed_sources", "failed_notice_indexes", "failed_warning_lists", "failed_certificate_checks")):
        receipt["checked_at"] = timestamp
    path.write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print(f"Validated {sum(results.values())} of {len(results)} register imports.")


if __name__=="__main__":
    main()
