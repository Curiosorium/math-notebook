"""Deterministic, reviewable parsing for pasted exam specifications.

This parser does not use an LLM and never invents syllabus topics. It groups
headings and list items while preserving the exact imported source separately.
"""
from __future__ import annotations

import re

MAX_SYLLABUS_CHARS = 200_000

_HEADING = re.compile(
    r"^(?:#{1,6}\s+.+|第[一二三四五六七八九十百零〇0-9]+[章节部分篇].*|"
    r"[一二三四五六七八九十]+[、.．]\s*\S.*|"
    r"(?:Chapter|CHAPTER|Unit|UNIT|Part|PART)\s+[0-9IVXivx]+\b.*|"
    r"\d+(?:\.\d+){0,3}\s+\S.*)$"
)
_BULLET = re.compile(r"^\s*(?:[-*+•▪●]\s+|\d+[.)、]\s+|\([0-9]+\)\s+|[（(][一二三四五六七八九十]+[）)]\s*)(.+)$")


def parse_syllabus(text: str) -> dict:
    if not isinstance(text, str):
        raise TypeError("Syllabus must be text")
    if len(text) > MAX_SYLLABUS_CHARS:
        raise ValueError(f"Syllabus exceeds {MAX_SYLLABUS_CHARS} characters")
    source = text.strip()
    if not source:
        raise ValueError("Please paste the exam specification first")

    sections = []
    current = None
    preamble = []

    def add_section(title, line_number):
        nonlocal current
        current = {"title": title.strip().lstrip("#").strip(), "topics": [], "source_lines": [line_number]}
        sections.append(current)

    for line_number, raw_line in enumerate(source.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        heading = _HEADING.match(line)
        bullet = _BULLET.match(line)
        if heading and not bullet:
            add_section(re.sub(r"^#{1,6}\s*", "", line), line_number)
            continue
        if current is None:
            # Keep pre-heading text as context. If the whole document has no
            # headings, it becomes a single unclassified topic section.
            preamble.append((line, line_number))
            continue
        topic = bullet.group(1).strip() if bullet else line
        if topic and topic not in current["topics"]:
            current["topics"].append(topic)
            current["source_lines"].append(line_number)

    if not sections and preamble:
        add_section("未分类内容", preamble[0][1])
        for line, line_number in preamble:
            if line not in current["topics"]:
                current["topics"].append(line)
                current["source_lines"].append(line_number)

    sections = [section for section in sections if section["topics"]]
    markdown = []
    for index, section in enumerate(sections, start=1):
        markdown.append(f"## {index}. {section['title']}")
        markdown.extend(f"- {topic}" for topic in section["topics"])
        markdown.append("")
    return {
        "sections": sections,
        "preamble": "\n".join(line for line, _ in preamble) if sections and preamble else "",
        "markdown": "\n".join(markdown).strip(),
        "topic_count": sum(len(section["topics"]) for section in sections),
        "section_count": len(sections),
    }
