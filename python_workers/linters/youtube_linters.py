"""
Six deterministic YouTube diagnostic linters inspired by Jakeschincariol/youtube-agent-skill
(hookscore, title/thumb, chapters, deadair, retention, swipe outlier math).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Sequence, Tuple


@dataclass
class LintResult:
    passed: bool
    score: float
    violations: List[str]


def lint_hook(hook_text: str) -> LintResult:
    """Checks specificity, open-loop tension, and 10-45 word spoken 12-second window."""
    words = hook_text.strip().split()
    violations: List[str] = []
    score = 100.0

    if len(words) < 10 or len(words) > 45:
        violations.append(f"Hook word count ({len(words)}) outside 10-45 word spoken 12s window")
        score -= 25.0

    weak_openers = ("hey guys", "welcome back", "in this video", "today i want to talk about")
    lower = hook_text.lower().strip()
    for w in weak_openers:
        if lower.startswith(w):
            violations.append(f"Channel-killing throat-clearing opener: '{w}'")
            score -= 40.0

    if not re.search(r"(\d+|why|how|mistake|secret|never|stop|tested|cut|built)", lower):
        violations.append("Hook lacks concrete tension trigger or number")
        score -= 20.0

    return LintResult(
        passed=score >= 70.0 and not violations,
        score=max(0.0, score),
        violations=violations,
    )


def lint_title_and_thumb(title: str, thumb_text: str) -> LintResult:
    """Checks 55-char mobile title truncation and >50% title/thumbnail overlap."""
    violations: List[str] = []
    score = 100.0

    if not title.strip():
        violations.append("Title cannot be empty")
        score -= 50.0
    elif len(title) > 55:
        violations.append(f"Title length ({len(title)} chars) truncates on mobile (>55 chars)")
        score -= 25.0

    thumb_words = thumb_text.strip().split()
    if len(thumb_words) > 5:
        violations.append(f"Thumbnail overlay has {len(thumb_words)} words (max 5 words)")
        score -= 25.0

    title_set = set(re.findall(r"\w+", title.lower()))
    thumb_set = set(re.findall(r"\w+", thumb_text.lower()))
    if thumb_set:
        overlap = len(title_set & thumb_set) / len(thumb_set)
        if overlap > 0.5:
            violations.append("Thumbnail text repeats >50% of title words instead of complementing it")
            score -= 30.0

    return LintResult(passed=not violations, score=max(0.0, score), violations=violations)


def lint_chapters(chapters_block: str, video_duration_sec: int) -> LintResult:
    """Requires 00:00 start, valid clock fields, strictly ascending timestamps, >=3 chapters, >=10s gaps."""
    lines = [line.strip() for line in chapters_block.strip().splitlines() if line.strip()]
    violations: List[str] = []
    timestamps: List[int] = []

    ts_re = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?\s+(.+)$")
    for idx, line in enumerate(lines):
        m = ts_re.match(line)
        if not m:
            violations.append(f"Line {idx + 1} invalid timestamp format: '{line}'")
            continue
        p1, p2, p3 = int(m.group(1)), int(m.group(2)), m.group(3)
        if p3 is not None:
            mm, ss = p2, int(p3)
            if mm >= 60 or ss >= 60:
                violations.append(f"Line {idx + 1} invalid clock values in timestamp: '{line}'")
                continue
            secs = p1 * 3600 + mm * 60 + ss
        else:
            if p2 >= 60:
                violations.append(f"Line {idx + 1} invalid seconds value in timestamp: '{line}'")
                continue
            secs = p1 * 60 + p2
        timestamps.append(secs)

    if len(timestamps) < 3:
        violations.append(f"YouTube requires at least 3 chapters (found {len(timestamps)})")
    if timestamps and timestamps[0] != 0:
        violations.append("First chapter must start at 00:00")

    for i in range(1, len(timestamps)):
        gap = timestamps[i] - timestamps[i - 1]
        if gap <= 0:
            violations.append(f"Chapter {i + 1} timestamp is not strictly ascending")
        elif gap < 10:
            violations.append(f"Chapter {i + 1} is only {gap}s long (YouTube minimum is 10s)")

    if timestamps and timestamps[-1] >= video_duration_sec:
        violations.append("Last chapter timestamp exceeds total video duration")

    return LintResult(passed=not violations, score=100.0 if not violations else 0.0, violations=violations)


def detect_dead_air(
    word_timestamps: Sequence[Tuple[str, float, float]],
    max_gap_sec: float = 0.65,
) -> List[Tuple[float, float]]:
    """Returns (start, end) silence intervals to trim via FFmpeg, sorting timestamps safely first."""
    sorted_words = sorted(word_timestamps, key=lambda item: (item[1], item[2]))
    cuts: List[Tuple[float, float]] = []
    for i in range(1, len(sorted_words)):
        prev_end = sorted_words[i - 1][2]
        curr_start = sorted_words[i][1]
        if curr_start - prev_end > max_gap_sec:
            cuts.append((round(prev_end + 0.08, 3), round(curr_start - 0.08, 3)))
    return cuts


def analyze_retention_curve(
    retention_points: Sequence[Tuple[float, float]],
    video_duration_sec: float,
) -> LintResult:
    """
    Deterministic retention.py diagnostic:
    retention_points is a sequence of (timestamp_sec, retention_pct in 0..100).
    Flags hook drops >35% in the first 30 seconds and steep >15% cliff drops mid-video.
    """
    if not retention_points or video_duration_sec <= 0:
        return LintResult(passed=False, score=0.0, violations=["Empty retention curve or duration"])

    pts = sorted(retention_points, key=lambda p: p[0])
    violations: List[str] = []
    score = 100.0

    early_pts = [pct for sec, pct in pts if sec <= min(30.0, video_duration_sec * 0.25)]
    if early_pts and (100.0 - min(early_pts)) > 35.0:
        drop = round(100.0 - min(early_pts), 1)
        violations.append(f"Early intro hook lost {drop}% of viewers in first 30s (>35% ceiling)")
        score -= 35.0

    for i in range(1, len(pts)):
        dt = max(1.0, pts[i][0] - pts[i - 1][0])
        drop = pts[i - 1][1] - pts[i][1]
        if drop > 15.0 and dt <= 20.0:
            violations.append(
                f"Sharp mid-video retention cliff (-{drop:.1f}% over {dt:.0f}s at {pts[i][0]:.0f}s)"
            )
            score -= 25.0

    return LintResult(passed=not violations, score=max(0.0, score), violations=violations)


def compute_baseline_outlier_score(
    post_views: float,
    channel_median_views: float,
    channel_iqr_views: float,
) -> float:
    """Deterministic swipe.py / ScrapeCreators baseline-aware outlier multiplier."""
    safe_median = max(1.0, float(channel_median_views))
    safe_iqr = max(1.0, float(channel_iqr_views))
    multiplier = float(post_views) / safe_median
    robust_z = (float(post_views) - safe_median) / safe_iqr
    return round(0.6 * multiplier + 0.4 * max(0.0, robust_z), 2)
