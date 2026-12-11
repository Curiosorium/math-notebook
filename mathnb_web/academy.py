"""Local Markdown-backed course and daily-learning storage.

The Markdown files are the source of truth. No database or cloud account is
required to create, read, or update an Academy course.
"""
from __future__ import annotations

import fcntl
from io import BytesIO
import json
import os
import re
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .syllabus import parse_syllabus
from pypdf import PdfReader

MAX_TEXT = 200_000
COURSE_ID = re.compile(r"^[0-9a-f]{32}$")


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _text(value, field, limit=MAX_TEXT):
    if not isinstance(value, str):
        raise TypeError(f"{field} must be text")
    value = value.strip()
    if len(value) > limit:
        raise ValueError(f"{field} exceeds {limit} characters")
    return value


def _frontmatter(metadata: dict, body: str) -> str:
    # JSON is a valid YAML 1.2 flow document, so Obsidian can read the
    # properties while this service can parse them without extra dependencies.
    return "---\n" + json.dumps(metadata, ensure_ascii=False, indent=2) + "\n---\n\n" + body.rstrip() + "\n"


def _parse_markdown(path: Path):
    raw = path.read_text(encoding="utf-8")
    match = re.match(r"\A---\n(.*?)\n---\n?(.*)\Z", raw, re.S)
    if not match:
        raise ValueError(f"Invalid Math Notebook frontmatter: {path.name}")
    metadata = json.loads(match.group(1))
    if not isinstance(metadata, dict):
        raise ValueError("Frontmatter must contain an object")
    return metadata, match.group(2).strip("\n")


class AcademyService:
    """Stores courses below <project>/.mathnb/academy as editable Markdown."""

    def __init__(self, project_root: Path):
        self.root = (Path(project_root).resolve() / ".mathnb" / "academy" / "courses")
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._lock_path = self.root.parent / "academy.lock"

    def _transaction(self):
        class Lock:
            def __init__(inner, service):
                inner.service = service
                inner.handle = None

            def __enter__(inner):
                self._lock.acquire()
                inner.handle = self._lock_path.open("a")
                fcntl.flock(inner.handle, fcntl.LOCK_EX)
                return inner

            def __exit__(inner, *_):
                fcntl.flock(inner.handle, fcntl.LOCK_UN)
                inner.handle.close()
                self._lock.release()
        return Lock(self)

    def _course_dir(self, course_id: str) -> Path:
        if not isinstance(course_id, str) or not COURSE_ID.fullmatch(course_id):
            raise ValueError("Invalid course id")
        path = self.root / course_id
        resolved = path.resolve()
        if resolved.parent != self.root:
            raise ValueError("Course path escapes Academy")
        return path

    @staticmethod
    def _atomic_write(path: Path, content: str):
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".mathnb-", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    @staticmethod
    def _atomic_write_bytes(path: Path, content: bytes):
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".mathnb-", dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    @staticmethod
    def _normalize_day(day: dict, index: int):
        if not isinstance(day, dict):
            raise TypeError("Each daily unit must be an object")
        day_id = day.get("id") or uuid.uuid4().hex
        if not isinstance(day_id, str) or not COURSE_ID.fullmatch(day_id):
            raise ValueError("Invalid daily unit id")
        status = day.get("status", "planned")
        if status not in ("planned", "learning", "submitted", "completed", "review"):
            raise ValueError("Invalid daily unit status")
        number = int(day.get("number", index + 1))
        if number < 1 or number > 9999:
            raise ValueError("Daily unit number must be between 1 and 9999")
        return {
            "id": day_id,
            "number": number,
            "title": _text(day.get("title", f"Day {index + 1}"), "day title", 200),
            "topics": _text(day.get("topics", ""), "topics", 5000),
            "reading": _text(day.get("reading", ""), "reading", 5000),
            "assignment": _text(day.get("assignment", ""), "assignment", 10000),
            "status": status,
            "notes": _text(day.get("notes", ""), "daily notes", MAX_TEXT),
        }

    def _read_course(self, course_dir: Path):
        course_file = course_dir / "course.md"
        if course_file.is_symlink() or course_file.resolve().parent != course_dir.resolve():
            raise ValueError("Invalid course file location")
        metadata, body = _parse_markdown(course_file)
        days = []
        daily_dir = course_dir / "daily"
        if daily_dir.is_symlink() or (daily_dir.exists() and daily_dir.resolve().parent != course_dir.resolve()):
            raise ValueError("Invalid daily directory")
        for item in metadata.get("days", []):
            if not isinstance(item, dict) or not COURSE_ID.fullmatch(str(item.get("id", ""))):
                raise ValueError("Invalid daily unit reference")
            number = int(item.get("number", 0))
            if number < 1 or number > 9999:
                raise ValueError("Invalid daily unit number")
            day_path = course_dir / "daily" / f"day-{number:03d}-{item['id']}.md"
            if course_dir.resolve() not in day_path.resolve().parents or day_path.is_symlink():
                raise ValueError("Daily unit path escapes its course")
            day_meta, day_body = _parse_markdown(day_path)
            days.append({**day_meta, "notes": day_body})
        return {**metadata, "overview": body, "days": days}

    def list_courses(self):
        with self._transaction():
            courses = []
            for directory in sorted(self.root.iterdir()):
                if directory.is_symlink() or not directory.is_dir() or not COURSE_ID.fullmatch(directory.name):
                    continue
                path = directory / "course.md"
                if not path.is_file():
                    continue
                metadata, _ = _parse_markdown(path)
                courses.append({
                    "id": metadata["id"],
                    "title": metadata["title"],
                    "kind": metadata.get("kind", "course"),
                    "status": metadata.get("status", "planning"),
                    "target_date": metadata.get("target_date", ""),
                    "updated_at": metadata.get("updated_at", ""),
                    "day_count": len(metadata.get("days", [])),
                    "completed_days": sum(1 for d in metadata.get("days", []) if d.get("status") == "completed"),
                })
            return courses

    def get_course(self, course_id: str):
        with self._transaction():
            directory = self._course_dir(course_id)
            if not (directory / "course.md").is_file():
                raise FileNotFoundError("Course not found")
            return self._read_course(directory)

    def create_course(self, payload: dict):
        if not isinstance(payload, dict):
            raise TypeError("Course payload must be an object")
        title = _text(payload.get("title", ""), "title", 200).replace("\n", " ").replace("\r", " ")
        if not title:
            raise ValueError("Please enter a course title")
        kind = payload.get("kind", "course")
        if kind not in ("course", "competition", "self-study", "research"):
            raise ValueError("Invalid course kind")
        books = payload.get("books", [])
        if not isinstance(books, list) or len(books) > 100:
            raise ValueError("Books must be a list of at most 100 entries")
        books = [_text(book, "book", 500) for book in books if isinstance(book, str)]
        course_id = uuid.uuid4().hex
        timestamp = now_iso()
        metadata = {
            "type": "mathnb-course",
            "schema_version": 1,
            "id": course_id,
            "title": title,
            "kind": kind,
            "status": "planning",
            "created_at": timestamp,
            "updated_at": timestamp,
            "target_date": _text(payload.get("target_date", ""), "target date", 40),
            "weekly_hours": _text(str(payload.get("weekly_hours", "")), "weekly hours", 30),
            "days_per_week": _text(str(payload.get("days_per_week", "")), "days per week", 30),
            "current_level": _text(payload.get("current_level", ""), "current level", 2000),
            "goal": _text(payload.get("goal", ""), "goal", 5000),
            "books": books,
            "days": [],
        }
        overview = _text(payload.get("overview", ""), "overview")
        with self._transaction():
            directory = self._course_dir(course_id)
            directory.mkdir(parents=True, exist_ok=False)
            self._atomic_write(directory / "course.md", _frontmatter(metadata, overview or f"# {title}\n\n## Learning goal\n\n{metadata['goal']}"))
            (directory / "daily").mkdir()
            return self._read_course(directory)

    def update_course(self, payload: dict):
        if not isinstance(payload, dict):
            raise TypeError("Course payload must be an object")
        course_id = payload.get("id")
        with self._transaction():
            directory = self._course_dir(course_id)
            course_path = directory / "course.md"
            if not course_path.is_file():
                raise FileNotFoundError("Course not found")
            metadata, old_body = _parse_markdown(course_path)
            allowed = {
                "title": (200, str), "target_date": (40, str),
                "weekly_hours": (30, str), "days_per_week": (30, str),
                "current_level": (2000, str), "goal": (5000, str),
                "overview": (MAX_TEXT, str),
            }
            for key, (limit, expected) in allowed.items():
                if key in payload:
                    value = _text(payload[key], key, limit)
                    if key == "title":
                        value = value.replace("\n", " ").replace("\r", " ")
                    if key == "title" and not value:
                        raise ValueError("Course title cannot be empty")
                    if key == "overview":
                        old_body = value
                    else:
                        metadata[key] = value
            if "books" in payload:
                books = payload["books"]
                if not isinstance(books, list) or len(books) > 100:
                    raise ValueError("Books must be a list of at most 100 entries")
                metadata["books"] = [_text(x, "book", 500) for x in books if isinstance(x, str)]
            if "status" in payload:
                if payload["status"] not in ("planning", "active", "paused", "completed", "archived"):
                    raise ValueError("Invalid course status")
                metadata["status"] = payload["status"]
            if "days" in payload:
                daily_dir = directory / "daily"
                daily_dir.mkdir(parents=True, exist_ok=True)
                if daily_dir.is_symlink() or daily_dir.resolve().parent != directory.resolve():
                    raise ValueError("Invalid daily directory")
                days = payload["days"]
                if not isinstance(days, list) or len(days) > 500:
                    raise ValueError("Days must be a list of at most 500 entries")
                normalized = [self._normalize_day(day, i) for i, day in enumerate(days)]
                if len({d["id"] for d in normalized}) != len(normalized):
                    raise ValueError("Daily unit ids must be unique")
                previous = {d["id"]: d for d in self._read_course(directory)["days"]}
                if len({d["number"] for d in normalized}) != len(normalized):
                    raise ValueError("Daily unit numbers must be unique")
                for day in normalized:
                    if not day["notes"] and day["id"] in previous:
                        day["notes"] = previous[day["id"]]["notes"]
                    day_path = directory / "daily" / f"day-{day['number']:03d}-{day['id']}.md"
                    day_meta = {k: v for k, v in day.items() if k != "notes"}
                    self._atomic_write(day_path, _frontmatter(day_meta, day["notes"] or f"# Day {day['number']} — {day['title']}"))
                metadata["days"] = [{k: d[k] for k in ("id", "number", "title", "status")} for d in normalized]
            metadata["updated_at"] = now_iso()
            self._atomic_write(course_path, _frontmatter(metadata, old_body))
            return self._read_course(directory)

    def import_syllabus(self, course_id: str, source_text: str):
        """Preserve the original exam specification and return a reviewable outline."""
        source_text = _text(source_text, "syllabus", 200_000)
        parsed = parse_syllabus(source_text)
        with self._transaction():
            directory = self._course_dir(course_id)
            course_path = directory / "course.md"
            if not course_path.is_file():
                raise FileNotFoundError("Course not found")
            metadata, body = _parse_markdown(course_path)
            sources_dir = directory / "sources"
            sources_dir.mkdir(parents=True, exist_ok=True)
            if sources_dir.is_symlink() or sources_dir.resolve().parent != directory.resolve():
                raise ValueError("Invalid course sources directory")
            source_id = uuid.uuid4().hex
            source_path = sources_dir / f"exam-spec-{source_id}.md"
            source_metadata = {
                "type": "mathnb-syllabus-source",
                "schema_version": 1,
                "id": source_id,
                "kind": "exam-specification",
                "created_at": now_iso(),
                "section_count": parsed["section_count"],
                "topic_count": parsed["topic_count"],
            }
            self._atomic_write(source_path, _frontmatter(source_metadata, source_text))
            sources = metadata.setdefault("syllabus_sources", [])
            sources.append({
                "id": source_id,
                "kind": "exam-specification",
                "path": f"sources/{source_path.name}",
                "created_at": source_metadata["created_at"],
                "section_count": parsed["section_count"],
                "topic_count": parsed["topic_count"],
            })
            metadata["updated_at"] = now_iso()
            self._atomic_write(course_path, _frontmatter(metadata, body))
            return {
                **parsed,
                "source": f"sources/{source_path.name}",
                "source_id": source_id,
            }

    def import_syllabus_pdf(self, course_id: str, pdf_bytes: bytes):
        """Extract selectable PDF text and preserve the original PDF and text."""
        if not isinstance(pdf_bytes, bytes):
            raise TypeError("PDF upload must be binary")
        if not pdf_bytes.startswith(b"%PDF-"):
            raise ValueError("The uploaded file is not a valid PDF")
        if len(pdf_bytes) > 32 * 1024 * 1024:
            raise ValueError("PDF exceeds the 32 MiB upload limit")
        try:
            reader = PdfReader(BytesIO(pdf_bytes), strict=False)
            if reader.is_encrypted:
                raise ValueError("Encrypted PDFs are not supported; export an unlocked copy first")
            if len(reader.pages) > 1000:
                raise ValueError("PDF exceeds the 1000-page import limit")
            page_texts = [(page.extract_text() or "").strip() for page in reader.pages]
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("Unable to read this PDF. Try exporting it again.") from exc
        extracted = "\n\n".join(text for text in page_texts if text)
        if not extracted.strip():
            raise ValueError("No selectable text was found. Scanned PDFs need OCR before import.")
        if len(extracted) > 200_000:
            raise ValueError("Extracted text exceeds the 200,000-character import limit")
        result = self.import_syllabus(course_id, extracted)
        with self._transaction():
            directory = self._course_dir(course_id)
            pdf_path = directory / result["source"].replace(".md", ".pdf")
            if pdf_path.parent.is_symlink() or pdf_path.parent.resolve().parent != directory.resolve():
                raise ValueError("Invalid course sources directory")
            self._atomic_write_bytes(pdf_path, pdf_bytes)
            course_path = directory / "course.md"
            metadata, body = _parse_markdown(course_path)
            for item in metadata.get("syllabus_sources", []):
                if item.get("id") == result["source_id"]:
                    item["pdf_path"] = f"sources/{pdf_path.name}"
                    item["page_count"] = len(page_texts)
                    item["extracted_characters"] = len(extracted)
                    break
            metadata["updated_at"] = now_iso()
            self._atomic_write(course_path, _frontmatter(metadata, body))
        return {
            **result,
            "pdf_source": f"sources/{pdf_path.name}",
            "page_count": len(page_texts),
            "extracted_characters": len(extracted),
        }

    def archive_course(self, course_id: str):
        return self.update_course({"id": course_id, "status": "archived"})
