"""Build dist/<name>.zip for each Lambda (arm64, python3.12). Usage: python3 scripts/build_lambdas.py [name ...]
Layout in each zip: handler.py, shared/, (risk_engine/ + config/ for analysis-worker), pip deps."""
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST, BUILD = ROOT / "dist", ROOT / "build" / "lambdas"
LAMBDAS = {  # name -> (source dir, extra pip packages, include risk_engine)
    "price-fetcher": ("price_fetcher", ["beautifulsoup4==4.12.3"], False),
    "prices-ingest": ("prices_ingest", ["pg8000==1.31.6", "scramp==1.5.0", "python-dateutil==2.9.0.post0"], False),
    "csv-ingest": ("csv_ingest", ["pg8000==1.31.6", "scramp==1.5.0", "python-dateutil==2.9.0.post0"], False),
    "analysis-worker": ("analysis_worker", ["pg8000==1.31.6", "scramp==1.5.0", "python-dateutil==2.9.0.post0", "reportlab==4.2.5",
                         "numpy==2.5.4", "pandas==3.1.1", "tzdata==2026.6"], True),  # own numpy/pandas: the AWS layer segfaults on DatetimeIndex
    "market-api": ("market_api", ["pg8000==1.31.6", "scramp==1.5.0", "python-dateutil==2.9.0.post0"], False),
}

def copy_ml(dst):
    """Forecast inference needs only ml/features.py + forecast_meta.json (not the training code)."""
    (dst / "ml" / "artifacts").mkdir(parents=True)
    shutil.copy(ROOT / "ml" / "features.py", dst / "ml" / "features.py")
    for f in ("forecast_meta.json", "eval.json"):
        if (ROOT / "ml/artifacts" / f).exists():
            shutil.copy(ROOT / "ml/artifacts" / f, dst / "ml/artifacts" / f)


def build(name: str) -> Path:
    src, pkgs, engine = LAMBDAS[name]
    out = BUILD / name
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--target", str(out), "--platform",
                    "manylinux2014_aarch64", "--platform", "manylinux_2_28_aarch64", "--only-binary=:all:", "--python-version", "3.12", *pkgs], check=True)
    for t in list(out.rglob("tests")) + list(out.rglob("__pycache__")):  # trim size; keeps the zip under the 50 MB upload limit
        shutil.rmtree(t, ignore_errors=True)
    shutil.copy(ROOT / "lambdas" / src / "handler.py", out / "handler.py")
    shutil.copytree(ROOT / "lambdas" / "shared", out / "shared", ignore=shutil.ignore_patterns("__pycache__"))
    if engine:
        shutil.copytree(ROOT / "risk_engine", out / "risk_engine", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / "config", out / "config")
        copy_ml(out)
    DIST.mkdir(exist_ok=True)
    zpath = DIST / f"{name}.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                z.write(f, f.relative_to(out))
    return zpath


if __name__ == "__main__":
    for n in sys.argv[1:] or LAMBDAS:
        p = build(n)
        print(f"{n}: {p.stat().st_size / 1e6:.1f} MB")
