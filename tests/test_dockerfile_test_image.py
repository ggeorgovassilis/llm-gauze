"""Guard the parity between the Docker test image and what the suite reads.

``./scripts/test.sh`` bind-mounts ``./source``, ``./tests``, ``./docs`` and
``.env.example`` into the test container, while CI builds the ``test`` target of
the ``Dockerfile`` with no mounts at all. ``config/`` is deliberately not
mounted: the committed rule sets reach the container only through the
``Dockerfile`` ``test`` stage, exactly as in CI. Any repo file a test reads must
therefore also be ``COPY``'d into that image, or the suite goes green locally
and red in CI — the failure mode behind #171, where
``config/prompt_rules.vscode.example.json`` was read by two tests but never
copied into the image.

These tests parse the ``Dockerfile`` rather than rebuilding it: they pin the
contract (every committed example rule set is copied, by name) so a new example
file cannot be added without extending the image.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DOCKERFILE = REPO_ROOT / "Dockerfile"
CONFIG_DIR = REPO_ROOT / "config"


def _instructions(text: str) -> list[tuple[str, str]]:
    """Return ``(directive, arguments)`` for each Dockerfile instruction.

    Continuation lines are joined and comment lines dropped, matching how Docker
    itself reads the file.
    """
    instructions: list[tuple[str, str]] = []
    buffer = ""
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.endswith("\\"):
            buffer = f"{buffer} {line[:-1].strip()}"
            continue
        buffer = f"{buffer} {line}"
        directive, _, arguments = buffer.strip().partition(" ")
        instructions.append((directive.upper(), " ".join(arguments.split())))
        buffer = ""
    assert buffer == "", "Dockerfile ends with a dangling continuation"
    return instructions


def _copied_sources(stage: str) -> list[list[str]]:
    """Return the source lists of every ``COPY`` in the named build stage."""
    sources: list[list[str]] = []
    inside = False
    for directive, arguments in _instructions(DOCKERFILE.read_text(encoding="utf-8")):
        if directive == "FROM":
            inside = bool(re.search(rf"\bAS\s+{re.escape(stage)}\b", arguments, re.IGNORECASE))
            continue
        if not inside or directive != "COPY":
            continue
        arguments = [argument for argument in arguments.split() if not argument.startswith("--")]
        assert len(arguments) >= 2, f"COPY in stage {stage!r} has no destination"
        sources.append(arguments[:-1])
    assert sources, f"no COPY instructions found in stage {stage!r}"
    return sources


def _example_rule_files() -> list[str]:
    """The committed example rule sets under ``config/``."""
    return sorted(path.name for path in CONFIG_DIR.glob("*.example.json"))


def test_example_rule_sets_exist() -> None:
    # The parity assertions below are only meaningful if the glob finds the files.
    assert _example_rule_files() == [
        "prompt_rules.example.json",
        "prompt_rules.vscode.example.json",
    ]


def test_test_image_copies_every_committed_example_rule_set() -> None:
    copied = _copied_sources("test")
    for name in _example_rule_files():
        assert any(sources.count(f"config/{name}") for sources in copied), (
            f"config/{name} is read by the test suite but not copied into the "
            "Dockerfile's test stage, so it is missing from the test image and "
            "the suite fails in CI (and in the local container, which does not "
            "mount config/)"
        )


def test_test_image_copies_config_by_name_not_as_a_directory() -> None:
    # A whole-directory COPY would bake the gitignored operator rules file
    # (config/prompt_rules.json) into the image, hiding the same drift in the
    # other direction: green in CI, red for anyone without that file. Reject
    # both `COPY config` and `COPY config/`: Docker reads the two spellings as
    # the same directory copy, even though the parser here sees `config` vs
    # `config/`.
    for sources in _copied_sources("test"):
        for source in sources:
            assert source.rstrip("/") != "config", (
                f"the test stage copies {source!r} as a directory; copy the "
                "committed example rule sets by name instead so the gitignored "
                "operator rules file config/prompt_rules.json cannot be baked "
                "into the image"
            )


def test_test_image_carries_the_repo_files_the_suite_reads() -> None:
    # tests/test_config.py compares the generated config artefacts against
    # source/app/config.py; tests/conftest.py imports the analysis script; the
    # record-schema tests read docs/. All must exist in the image, not only
    # under the bind mounts scripts/test.sh adds.
    copied = [source for sources in _copied_sources("test") for source in sources]
    for required in (
        "pyproject.toml",
        "source/",
        "tests/",
        ".env.example",
        "docs/",
        "scripts/analyse-prompt-preambles",
        # This module reads the Dockerfile itself, so the image needs it too.
        "Dockerfile",
    ):
        assert required in copied, f"{required} is missing from the test stage"
