"""Build dist/backend-<git_sha>.zip: app, alembic, risk_engine, config, seeds and vendored deps
(manylinux x86_64 wheels, so the instances never run pip). Usage: python3 scripts/build_release.py"""
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip() or "dev"
out = ROOT / "build" / "release"
shutil.rmtree(out, ignore_errors=True)
(out / "vendor").mkdir(parents=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--target", str(out / "vendor"), "--platform",
                "manylinux2014_x86_64", "--only-binary=:all:", "--python-version", "3.12",
                "-r", str(ROOT / "backend/requirements.txt")], check=True)
ign = shutil.ignore_patterns("__pycache__", "tests")
shutil.copytree(ROOT / "backend/app", out / "app", ignore=ign)
shutil.copytree(ROOT / "backend/alembic", out / "alembic", ignore=ign)
shutil.copy(ROOT / "backend/alembic.ini", out / "alembic.ini")
shutil.copytree(ROOT / "risk_engine", out / "risk_engine", ignore=ign)
shutil.copytree(ROOT / "config", out / "config")
(out / "ml" / "artifacts").mkdir(parents=True)  # forecast inference: features.py + meta only
shutil.copy(ROOT / "ml/features.py", out / "ml/features.py")
for f in ("forecast_meta.json", "eval.json"):
    if (ROOT / "ml/artifacts" / f).exists():
        shutil.copy(ROOT / "ml/artifacts" / f, out / "ml/artifacts" / f)
(out / "scripts").mkdir()
(out / "scripts" / "__init__.py").touch()
shutil.copytree(ROOT / "scripts/seed", out / "scripts/seed", ignore=ign)
(ROOT / "dist").mkdir(exist_ok=True)
z = ROOT / "dist" / f"backend-{sha}.zip"
with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
    for f in sorted(out.rglob("*")):
        if f.is_file() and "__pycache__" not in f.parts:
            zf.write(f, f.relative_to(out))
print(f"{z.name}: {z.stat().st_size / 1e6:.1f} MB")
