"""Transcript model: words with timings, plus the editing math.

A transcript is a list of ``Word`` objects (one per spoken word, with
start/end times from Whisper). Editing is deleting words; the export
step keeps the *complement* of the deleted words as time intervals.
All of this is pure Python, so it is fully unit-testable without a
model or ffmpeg.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field

# Words Whisper hears that are almost always filler, not content.
FILLER_WORDS = {"um", "uh", "umm", "uhh", "uhm", "hmm", "mm", "er", "ah", "erm"}

# Seconds trimmed around each deleted word so the cut does not leave
# a click or a half-syllable behind.
CUT_PAD_SECONDS = 0.05
# Kept pieces shorter than this are dropped (they would be inaudible
# clicks between two cuts).
MIN_KEEP_SECONDS = 0.05


@dataclass
class Word:
    """One spoken word with its timing (seconds) in the media."""

    id: int
    text: str
    start: float
    end: float
    deleted: bool = False

    @property
    def is_filler(self) -> bool:
        cleaned = re.sub(r"[^a-z]", "", self.text.lower())
        return cleaned in FILLER_WORDS

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Word":
        return cls(**data)


@dataclass
class Transcript:
    """A full transcript: media metadata + timed words."""

    media_name: str
    duration: float
    language: str = "en"
    words: list[Word] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words if not w.deleted)

    @property
    def deleted_text(self) -> str:
        return " ".join(w.text for w in self.words if w.deleted)

    @property
    def filler_ids(self) -> list[int]:
        return [w.id for w in self.words if w.is_filler]

    def delete_ids(self, ids) -> None:
        wanted = set(ids)
        for w in self.words:
            if w.id in wanted:
                w.deleted = True

    def delete_fillers(self) -> int:
        ids = self.filler_ids
        self.delete_ids(ids)
        return len(ids)

    def delete_range(self, start_id: int, end_id: int) -> int:
        """Delete every word with id in [start_id, end_id]."""
        n = 0
        for w in self.words:
            if start_id <= w.id <= end_id:
                w.deleted = True
                n += 1
        return n

    def to_dict(self) -> dict:
        return {
            "media_name": self.media_name,
            "duration": self.duration,
            "language": self.language,
            "words": [w.to_dict() for w in self.words],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)

    @classmethod
    def from_dict(cls, data: dict) -> "Transcript":
        return cls(
            media_name=data["media_name"],
            duration=data["duration"],
            language=data.get("language", "en"),
            words=[Word.from_dict(w) for w in data["words"]],
        )

    @classmethod
    def from_json(cls, text: str) -> "Transcript":
        return cls.from_dict(json.loads(text))


def kept_intervals(transcript: Transcript) -> list[tuple[float, float]]:
    """Time intervals to keep, from the words that are not deleted.

    Like Descript: everything survives *except* the deleted words'
    spans (trimmed by a small pad). Natural pauses between sentences,
    leading/trailing silence and the gaps between words are all kept —
    only the deleted words are cut out.
    """
    # Group consecutive deleted words into one cut span each, so the
    # pauses *between* two deleted words are cut too, while pauses
    # before a kept word survive.
    deleted: list[tuple[float, float]] = []
    run: list[Word] = []
    for w in transcript.words:
        if w.deleted:
            run.append(w)
        elif run:
            deleted.append((
                max(0.0, run[0].start - CUT_PAD_SECONDS),
                min(transcript.duration, run[-1].end + CUT_PAD_SECONDS),
            ))
            run = []
    if run:
        deleted.append((
            max(0.0, run[0].start - CUT_PAD_SECONDS),
            min(transcript.duration, run[-1].end + CUT_PAD_SECONDS),
        ))
    if not deleted:
        return [(0.0, transcript.duration)] if transcript.duration > 0 else []
    deleted.sort()
    merged: list[list[float]] = [[deleted[0][0], deleted[0][1]]]
    for start, end in deleted[1:]:
        if start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    kept: list[tuple[float, float]] = []
    cursor = 0.0
    for start, end in merged:
        if start - cursor >= MIN_KEEP_SECONDS:
            kept.append((cursor, start))
        cursor = max(cursor, end)
    if transcript.duration - cursor >= MIN_KEEP_SECONDS:
        kept.append((cursor, transcript.duration))
    # Drop pieces that contain no kept word (e.g. trailing silence
    # after the last word was deleted) — deleting everything must
    # export nothing, not a sliver of silence.
    kept_words = [w for w in transcript.words if not w.deleted]
    return [
        (s, e) for s, e in kept
        if any(w.start < e and w.end > s for w in kept_words)
    ]


def kept_duration(transcript: Transcript) -> float:
    """Total seconds that will survive the export."""
    return sum(end - start for start, end in kept_intervals(transcript))


def removed_duration(transcript: Transcript) -> float:
    """Seconds that will be cut out."""
    return max(0.0, transcript.duration - kept_duration(transcript))
