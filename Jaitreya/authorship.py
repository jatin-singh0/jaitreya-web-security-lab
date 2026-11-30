# Jaitreya - Copyright (c) 2026 Jatin Singh Kushwaha. MIT License (see LICENSE). Do not remove this notice.
"""Authorship / attribution for Jaitreya.

This project is released under the MIT License, which legally requires the
copyright notice below to be kept in every copy. On top of the legal
requirement, this module adds a *technical* attribution check:

  * the author's name lives in ONE place (AUTHOR_NAME) and is rendered in the
    page footer, <meta name="author">, JSON-LD, the X-Author response header
    and /humans.txt;
  * at start-up verify_attribution() checks that the name still matches its
    stored SHA-256 fingerprint and that LICENSE / NOTICE / README / CITATION
    still credit the author -- if not, the app refuses to start.

Honest limitation: anyone with the source code can delete this check. It is a
deterrent plus proof of origin (together with the license, the git history and
the published repository); it is not an unbreakable lock.
"""
# Copyright (c) 2026 Jatin Singh Kushwaha. Licensed under the MIT License (see LICENSE).
import hashlib
import os

PROJECT_NAME = "Jaitreya"
AUTHOR_NAME = "Jatin Singh Kushwaha"
COPYRIGHT_YEAR = "2026"
LICENSE_NAME = "MIT"

# Fill these in once your profiles exist (they appear in JSON-LD / humans.txt).
GITHUB_PROFILE_URL = ""      # e.g. "https://github.com/<your-username>"
GITHUB_REPO_URL = ""         # e.g. "https://github.com/<your-username>/Jaitreya"
LINKEDIN_URL = ""            # optional
WEBSITE_URL = ""             # optional

# SHA-256 of AUTHOR_NAME -- changing the name above without also changing this
# fingerprint makes verify_attribution() fail.
_AUTHOR_SHA256 = "05d2943cf508bed04c47e901b103480e041f180d863600de17f8a7aaa0d59b7a"

# Files that must keep crediting the author.
_CREDIT_FILES = ("LICENSE", "NOTICE", "README.md", "CITATION.cff")


def author_info():
    """Dictionary exposed to every Jinja template as `author`."""
    links = [u for u in (GITHUB_PROFILE_URL, LINKEDIN_URL, WEBSITE_URL) if u]
    person = {"@type": "Person", "name": AUTHOR_NAME}
    if links:
        person["sameAs"] = links
    jsonld = {"@context": "https://schema.org", "@type": "SoftwareSourceCode",
              "name": PROJECT_NAME, "author": person,
              "license": "https://opensource.org/licenses/MIT"}
    if GITHUB_REPO_URL:
        jsonld["codeRepository"] = GITHUB_REPO_URL
    return {
        "jsonld": jsonld,
        "name": AUTHOR_NAME,
        "project": PROJECT_NAME,
        "year": COPYRIGHT_YEAR,
        "license": LICENSE_NAME,
        "links": links,
        "repo": GITHUB_REPO_URL,
    }


def verify_attribution(base_dir):
    """Return a list of problems (empty list == attribution intact)."""
    problems = []
    if hashlib.sha256(AUTHOR_NAME.encode("utf-8")).hexdigest() != _AUTHOR_SHA256:
        problems.append("AUTHOR_NAME in authorship.py was changed.")
    for fname in _CREDIT_FILES:
        path = os.path.join(base_dir, fname)
        try:
            with open(path, encoding="utf-8") as fh:
                if AUTHOR_NAME not in fh.read():
                    problems.append(f"{fname} no longer credits {AUTHOR_NAME}.")
        except OSError:
            problems.append(f"{fname} is missing.")
    return problems


def assert_attribution(base_dir):
    problems = verify_attribution(base_dir)
    if problems:
        raise RuntimeError(
            "Attribution check failed -- this project is MIT-licensed and must "
            f"keep crediting its author, {AUTHOR_NAME}.\n  - " + "\n  - ".join(problems)
        )


def humans_txt():
    lines = [
        "/* TEAM */",
        f"Author: {AUTHOR_NAME}",
    ]
    if GITHUB_PROFILE_URL:
        lines.append(f"GitHub: {GITHUB_PROFILE_URL}")
    lines += ["", "/* PROJECT */", f"Name: {PROJECT_NAME}", f"License: {LICENSE_NAME}",
              "Purpose: Educational web-security lab (SQLi / XSS / IDOR / CSRF) on a demo store.", ""]
    return "\n".join(lines)
