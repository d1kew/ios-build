#!/usr/bin/env python3
"""Remove duplicate MatchProtect framework copy phases from a Unity Xcode export."""

from __future__ import annotations

import re
import sys
from pathlib import Path


def blocks(text: str):
    """Yield (start, end, object_id, body) for top-level PBX objects."""
    pattern = re.compile(r"(?m)^[ \t]+([A-F0-9]{24})(?:[ \t]*/\*.*?\*/)? = \{")
    for match in pattern.finditer(text):
        depth = 0
        end = None
        for pos in range(match.end() - 1, len(text)):
            if text[pos] == "{":
                depth += 1
            elif text[pos] == "}":
                depth -= 1
                if depth == 0:
                    end = pos + 2 if pos + 1 < len(text) and text[pos + 1] == ";" else pos + 1
                    break
        if end is not None:
            yield match.start(), end, match.group(1), text[match.end():end]


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: dedupe_ios_framework_embeds.py <Unity-iPhone.xcodeproj>", file=sys.stderr)
        return 2
    project = Path(sys.argv[1]) / "project.pbxproj"
    text = project.read_text(encoding="utf-8")

    phases = []
    for start, end, object_id, body in blocks(text):
        if ("isa = PBXCopyFilesBuildPhase;" in body
                and 'name = "Embed Frameworks";' in body
                and "MatchProtect.framework in Embed Frameworks" in body):
            phases.append(object_id)

    if len(phases) < 2:
        print(f"MatchProtect embed phases: {len(phases)}; no duplicate found")
        return 0

    keep = phases[0]
    remove = set(phases[1:])
    native_target = re.search(
        r'(?ms)^[ \t]+[A-F0-9]{24} /\* Unity-iPhone \*/ = \{\r?\n[ \t]+isa = PBXNativeTarget;.*?^[ \t]+\};',
        text,
    )
    if not native_target:
        raise SystemExit("Unity-iPhone native target not found")

    target = native_target.group(0)
    phase_list = re.search(r"(?ms)(\t\t\tbuildPhases = \(.*?\n\t\t\t\);)", target)
    if not phase_list:
        raise SystemExit("Unity-iPhone build phase list not found")

    original = phase_list.group(1)
    filtered = "\n".join(
        line for line in original.split("\n")
        if not any(re.search(rf"\b{phase_id}\b", line) for phase_id in remove)
    )
    if filtered == original:
        raise SystemExit("Duplicate MatchProtect phases were found but none were attached to Unity-iPhone")
    text = text.replace(target, target.replace(original, filtered), 1)
    project.write_text(text, encoding="utf-8", newline="")
    print(f"Removed duplicate MatchProtect embed phases: {', '.join(sorted(remove))}; kept {keep}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
