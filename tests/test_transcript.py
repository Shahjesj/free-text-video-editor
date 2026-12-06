"""Tests for the transcript model and the editing math (no model,
no ffmpeg needed for these — pure logic)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from text_video_editor.transcript import (  # noqa: E402
    Transcript, Word, kept_duration, kept_intervals, removed_duration,
)


def make_transcript(n=10, step=1.0) -> Transcript:
    words = [
        Word(id=i, text=f"word{i}", start=i * step, end=i * step + 0.6)
        for i in range(n)
    ]
    return Transcript(media_name="test.wav", duration=n * step, words=words)


def test_filler_detection():
    assert Word(0, "um", 0, 0.3).is_filler
    assert Word(0, "Uh,", 0, 0.3).is_filler
    assert Word(0, "hmm", 0, 0.3).is_filler
    assert not Word(0, "hello", 0, 0.3).is_filler
    assert not Word(0, "umbrella", 0, 0.3).is_filler


def test_delete_fillers_returns_count():
    t = Transcript("t.wav", 10.0, words=[
        Word(0, "Hello", 0, 0.5), Word(1, "um", 0.6, 0.9),
        Word(2, "there", 1.0, 1.5), Word(3, "uh", 1.6, 1.9),
    ])
    assert t.delete_fillers() == 2
    assert t.text == "Hello there"


def test_kept_intervals_exclude_deleted():
    t = make_transcript(5)
    t.delete_ids([2])
    intervals = kept_intervals(t)
    # word 2 (2.0-2.6s) is gone; everything else survives as two spans
    # (before and after the cut), pauses included
    assert all(not (s <= 2.3 <= e) for s, e in intervals)
    assert len(intervals) == 2


def test_delete_range():
    t = make_transcript(10)
    assert t.delete_range(3, 5) == 3
    assert t.deleted_text == "word3 word4 word5"
    assert t.text.split() == ["word0", "word1", "word2",
                              "word6", "word7", "word8", "word9"]


def test_no_deletions_keeps_everything():
    t = make_transcript(3, step=0.7)  # words with pauses between them
    intervals = kept_intervals(t)
    assert len(intervals) == 1  # one span: pauses are kept, not cut
    assert intervals[0][0] == 0.0
    assert abs(intervals[0][1] - 2.1) < 0.01


def test_padding_clamped_to_duration():
    t = make_transcript(1)
    intervals = kept_intervals(t)
    assert intervals[0][0] == 0.0
    assert intervals[0][1] <= 1.0


def test_kept_and_removed_duration_add_up():
    t = make_transcript(10)
    t.delete_ids([4, 5])
    total = kept_duration(t) + removed_duration(t)
    assert abs(total - t.duration) < 0.01


def test_delete_all_gives_no_intervals():
    t = make_transcript(3)
    t.delete_ids([0, 1, 2])
    assert kept_intervals(t) == []
    assert kept_duration(t) == 0.0


def test_json_round_trip():
    t = make_transcript(4)
    t.delete_ids([1])
    t2 = Transcript.from_json(t.to_json())
    assert t2.media_name == t.media_name
    assert len(t2.words) == 4
    assert t2.words[1].deleted is True
    assert t2.text == t.text


def test_text_excludes_deleted():
    t = make_transcript(3)
    t.delete_ids([0])
    assert t.text == "word1 word2"
