#!/bin/sh
set -eu
dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
exec python3 - "$dir" <<'PY'
import os
import shlex
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

if sys.version_info < (3, 9):
    raise SystemExit("需要 Python 3.9 或更新版本。")
if os.geteuid() == 0:
    raise SystemExit("请用普通用户运行。")
origin = Path(sys.argv[1])
version = "2.4.0"
root = Path(os.environ.get("PLANET_QA_DATA_DIR", Path.home() / ".local/share/planet-qa")) / "versions"
destination = root / version
bindir = Path(os.environ.get("PLANET_QA_BIN_DIR", Path.home() / ".local/bin"))
launcher = bindir / "planet-qa"
files = ("planetqa.py", "qa_pipeline.py", "triage.py", "reply_boundary.py",
         "question_bank.py", "workbench.html", "examples/config.example.json",
         "examples/materials.json", "examples/question-bank.json")
entry = "#!/bin/sh\n# planet-qa installer managed\nexec python3 -B " + shlex.quote(str(destination / "planetqa.py")) + ' "$@"\n'
if launcher.is_symlink() or (launcher.exists() and "# planet-qa installer managed\n" not in launcher.read_text()):
    raise SystemExit("现有 planet-qa 启动文件需要先手动核对。")
root.mkdir(parents=True, exist_ok=True)
bindir.mkdir(parents=True, exist_ok=True)
if not destination.exists():
    with tempfile.TemporaryDirectory(prefix=".setup-", dir=root) as tmp:
        stage = Path(tmp) / "release"
        for name in files:
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(origin / name, target)
        stage.rename(destination)
for name in files:
    if (origin / name).read_bytes() != (destination / name).read_bytes():
        raise SystemExit("同版本安装目录已有不同内容，请保留副本后再处理。")
with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=bindir, delete=False) as f:
    temp = Path(f.name)
    f.write(entry)
    f.flush()
try:
    temp.chmod(0o755)
    temp.replace(launcher)
finally:
    temp.unlink(missing_ok=True)
subprocess.run([str(launcher), "demo"], check=True)
print("启动命令", launcher)
print("离线工作台", destination / "workbench.html")
PY
