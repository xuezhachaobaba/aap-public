"""Compile a final bilingual v7 paper using the retained T09 toolchain."""
from pathlib import Path
import datetime
import hashlib
import json
import os
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
TOOLS = REPO / "scratch/ikvqwx-ikvqx2/paper"
lang = sys.argv[1]
if lang not in ("zh", "en"):
    raise SystemExit("language must be zh or en")
stem = "aap-paper-v7" + ("-en" if lang == "en" else "")
output = HERE / ("build-" + lang)
output.mkdir(exist_ok=True)
tmp = HERE / "tmp"
tmp.mkdir(exist_ok=True)
compiler = TOOLS / "tools/compiler"
env = dict(os.environ, XDG_CACHE_HOME=str(TOOLS / "cache"), TECTONIC_CACHE_DIR=str(TOOLS / "cache/Tectonic"), TMPDIR=str(tmp), FONTCONFIG_FILE=str(TOOLS / "fontconfig.conf"), LD_LIBRARY_PATH=str(compiler / "lib"), SSL_CERT_FILE="/etc/ssl/certs/ca-certificates.crt")
command = [str(compiler / "bin/tectonic"), "--keep-logs", "--keep-intermediates", "-o", str(output), stem + ".tex"]
started = time.time()
with (HERE / f"compile-{lang}.stdout.log").open("wb") as log:
    result = subprocess.run(command, cwd=REPO / "paper", env=env, stdout=log, stderr=subprocess.STDOUT)
record = {"language": lang, "command": command, "cwd": str(REPO / "paper"), "exit_code": result.returncode, "duration_s": time.time() - started, "finished_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "source_sha256": hashlib.sha256((REPO / "paper" / (stem + ".tex")).read_bytes()).hexdigest(), "environment": {k: env[k] for k in ["XDG_CACHE_HOME", "TECTONIC_CACHE_DIR", "TMPDIR", "FONTCONFIG_FILE", "LD_LIBRARY_PATH", "SSL_CERT_FILE"]}}
(HERE / f"compile-{lang}.json").write_text(json.dumps(record, indent=2) + "\n")
print(json.dumps({k: record[k] for k in ["language", "exit_code", "duration_s"]}), flush=True)
raise SystemExit(result.returncode)
