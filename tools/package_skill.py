"""Build separate WorkBuddy and portable skill packages from the same sources."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import sys

ROOT = Path(__file__).resolve().parents[1]
NAME = "report-acceptance-review"
FILES = ("SKILL.md", "references/checks.md", "references/output.md",
         "scripts/render_review.py", "scripts/review.html")


def build(dest, market):
    dest.mkdir(parents=True, exist_ok=True)
    archive = dest / (NAME + ("-workbuddy" if market else "") + ".zip")
    with ZipFile(archive, "x") as z:
        for path in FILES + (() if market else ("agents/openai.yaml",)):
            data = (ROOT / path).read_bytes()
            if market and path == "SKILL.md":
                meta = (ROOT / "tools/workbuddy.yaml").read_text(encoding="utf-8")
                header, body = data.decode().split("\n---\n", 1)
                data = (header + "\n" + meta.rstrip() + "\n---\n" + body).encode()
            info = ZipInfo(NAME + "/" + path)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, compress_type=ZIP_DEFLATED)
    print(archive)


if __name__ == "__main__":
    for market in (False, True):
        build(Path(sys.argv[1] if len(sys.argv) > 1 else "dist"), market)
