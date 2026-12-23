"""Every relative link in the documentation names a file that exists, and every name of muharrir's that a reader is told
to use is one the library has.

    python3 -I -B scripts/doc_links.py

Reads the Markdown files at the root and under docs/; links to other sites and to headings are not followed. The names are
those in the README, docs/guides/ and docs/architecture/, read against src/.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    files = [*ROOT.glob("*.md"), *(ROOT / "docs").rglob("*.md")]
    links = [(f, m) for f in sorted(files) for m in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", f.read_text(encoding="utf-8"))
             if not re.match(r"[a-z]+:", m)]
    # One that leads out of the repository is a page of GitHub's beside it, such as ../../security/advisories.
    links = [(f, m) for f, m in links if (f.parent / m).resolve().is_relative_to(ROOT)]
    broken = [(f, m) for f, m in links if not (f.parent / m).exists()]
    for f, m in broken:
        print(f"  {f.relative_to(ROOT)}: {m}")
    has = set(re.findall(r"\w+", "\n".join(b.read_text(encoding="utf-8") for b in (ROOT / "src").glob("*.cyr"))))
    guides = [ROOT / "README.md", *(ROOT / "docs" / "guides").glob("*.md"), *(ROOT / "docs" / "architecture").glob("*.md")]
    # `muharrir_*` and the like are patterns.
    used = {(f, n) for f in guides for n in re.findall(r"\b(?:muharrir_|Muharrir(?=[A-Z])|MUHARRIR_)\w+(?![\w*])", f.read_text(encoding="utf-8"))}
    unknown = sorted((str(f.relative_to(ROOT)), n) for f, n in used if n not in has)
    for f, n in unknown:
        print(f"  {f}: {n} is no name of the library")
    print(f"doc links: {len(links)} relative links in {len(files)} files, {len(broken)} broken, "
          f"{len({n for _, n in used})} names, {len(unknown)} unknown")
    return 1 if broken or unknown or not links else 0


if __name__ == "__main__":
    sys.exit(main())
