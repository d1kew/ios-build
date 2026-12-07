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

    phases = {}
    for start, end, object_id, body in blocks(text):
        if ("isa = PBXCopyFilesBuildPhase;" in body
                and 'name = "Embed Frameworks";' in body
                and "MatchProtect.framework in Embed Frameworks" in body):
            if re.search(r"(?m)^[ \t]*dstSubfolderSpec = 10;$", body):
                phases[object_id] = (end - len(body), body)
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

    entry = re.compile(
        r"(?m)^[ \t]*[A-F0-9]{24} /\* MatchProtect\.framework in Embed Frameworks \*/,[ \t]*\n"
    )
    attached = re.findall(r"(?m)^[ \t]*([A-F0-9]{24})\b", phase_list.group(1))
    copies = []
    for phase in attached:
        if phase in phases:
            start, body = phases[phase]
            copies.extend((start + item.start(), start + item.end()) for item in entry.finditer(body))
    for start, end in sorted(copies[1:], reverse=True):
        text = text[:start] + text[end:]
    if len(copies) > 1:
        project.write_text(text, encoding="utf-8")
    print(f"Removed {max(0, len(copies) - 1)} duplicate MatchProtect copy entries from Unity-iPhone")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
