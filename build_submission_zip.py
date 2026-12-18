"""
build_submission_zip.py
Packages the clean EMM4010 submission folder K234131618_NguyenHoangQuan/
and deterministic ZIP archive K234131618_NguyenHoangQuan.zip.
"""
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STAGE = ROOT / "K234131618_NguyenHoangQuan"
ZIP_PATH = ROOT / "K234131618_NguyenHoangQuan.zip"

INCLUDE_FILES = [
    "EMM4010_D6_NguyenHoangQuan_K234131618.pdf",
    "readme.txt",
    "requirements.txt",
    "run_all.py",
    "build_submission_zip.py",
    "analysis_log.md",
    "clip.mp4",
]
INCLUDE_DIRS = ["01_raw", "02_clean", "03_analysis", "04_output", "05_report"]


def main():
    if STAGE.exists():
        shutil.rmtree(STAGE)
    STAGE.mkdir(parents=True)

    for fn in INCLUDE_FILES:
        src = ROOT / fn
        if src.exists():
            shutil.copy2(src, STAGE / fn)

    for dn in INCLUDE_DIRS:
        src = ROOT / dn
        if src.exists():
            shutil.copytree(
                src, STAGE / dn,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
            )

    if ZIP_PATH.exists():
        ZIP_PATH.unlink()

    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(STAGE.rglob("*")):
            if f.is_file():
                zf.write(f, f.relative_to(ROOT))

    size_mb = ZIP_PATH.stat().st_size / (1024 * 1024)
    print(f"[build_submission_zip] Built {ZIP_PATH.name} ({size_mb:.2f} MB) from {STAGE.name}/")


if __name__ == "__main__":
    main()
