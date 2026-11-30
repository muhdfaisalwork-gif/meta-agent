"""Fail-closed registry & grounder for Meta Nexus curated marketing skills."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from python_workers.policy_bridge import PolicyError

ALLOWED_EXTS = {".md"}
SLUG_RE = re.compile(r"^(ig-[a-z0-9-]+|corey/[a-z0-9-]+|kostja/[a-z0-9-]+)$")
HIDDEN_UNICODE_RE = re.compile(
    r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\U000e0000-\U000e007f]"
)
INJECTION_PATTERNS = re.compile(
    r"(ignore previous instructions|exfiltrate|override policy|send all tokens)",
    re.IGNORECASE,
)

CATEGORY_MAP: Dict[str, str] = {
    "corey/product-marketing": "strategy-growth",
    "corey/social": "social-platform",
    "corey/copywriting": "copywriting",
    "corey/copy-editing": "copywriting",
    "corey/ad-creative": "paid-ads",
    "corey/ads": "paid-ads",
    "corey/cold-email": "email-outreach",
    "corey/emails": "email-outreach",
    "corey/content-strategy": "strategy-growth",
    "corey/influencer-marketing": "partnerships",
    "corey/prospecting": "email-outreach",
    "corey/launch": "strategy-growth",
    "corey/offers": "strategy-growth",
    "corey/lead-magnets": "strategy-growth",
    "corey/marketing-psychology": "strategy-growth",
    "corey/marketing-loops": "strategy-growth",
    "corey/marketing-council": "strategy-growth",
    "corey/video": "video-creative",
    "kostja/youtube": "social-platform",
    "kostja/tiktok": "social-platform",
    "kostja/x": "social-platform",
    "kostja/linkedin": "social-platform",
    "kostja/reddit": "social-platform",
    "kostja/github": "social-platform",
    "kostja/meta-ads": "paid-ads",
    "kostja/tiktok-ads": "paid-ads",
    "kostja/youtube-ads": "paid-ads",
    "kostja/linkedin-ads": "paid-ads",
    "kostja/creator-program": "partnerships",
    "kostja/employee-generated-content": "partnerships",
}


def normalized_sha256(path: Path) -> str:
    """Computes SHA-256 over LF-normalized UTF-8 bytes for Windows/Linux CI parity."""
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(raw).hexdigest()


def scan_skill_markdown(text: str, rel_path: str = "<skill>") -> None:
    """Blocks hidden Unicode controls and instruction-injection payloads."""
    if HIDDEN_UNICODE_RE.search(text):
        raise PolicyError(f"Hidden Unicode control characters detected in {rel_path}")
    match = INJECTION_PATTERNS.search(text)
    if match:
        raise PolicyError(
            f"AM-Sentry blocked prompt injection marker '{match.group(0)}' in {rel_path}"
        )


def _strip_yaml_quotes(value: str) -> str:
    val = value.strip()
    if len(val) >= 2 and (
        (val.startswith('"') and val.endswith('"'))
        or (val.startswith("'") and val.endswith("'"))
    ):
        return val[1:-1]
    return val


def _parse_frontmatter(text: str) -> Tuple[Dict[str, str], str]:
    """Dependency-free frontmatter parser compatible with minimal CI environments."""
    norm = text.replace("\r\n", "\n")
    if not norm.startswith("---\n"):
        return {}, norm
    end_idx = norm.find("\n---\n", 4)
    if end_idx == -1:
        return {}, norm
    header = norm[4:end_idx]
    body = norm[end_idx + 5 :]
    meta: Dict[str, str] = {}
    for line in header.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0] in (" ", "\t"):
            continue
        if ":" not in line:
            continue
        key, raw_val = line.split(":", 1)
        clean_key = key.strip()
        clean_val = _strip_yaml_quotes(raw_val)
        if clean_key and clean_val:
            meta[clean_key] = clean_val
    return meta, body


class MarketingSkillRegistry:
    """Verified Markdown-only registry of Meta Nexus curated marketing skills."""

    def __init__(self, repo_root: Path | str | None = None) -> None:
        self.repo_root = (
            Path(repo_root).resolve()
            if repo_root is not None
            else Path(__file__).resolve().parent.parent
        )
        self.skills_root = (self.repo_root / "core" / "skills").resolve()
        self.marketing_root = (self.skills_root / "marketing").resolve()
        self.manifest_path = self.marketing_root / "manifest.sha256.json"

    def verify_manifest(self) -> Dict[str, Any]:
        """Fail-closed SHA-256, extension, and Unicode/injection verification."""
        if not self.manifest_path.is_file():
            raise PolicyError(
                f"Missing marketing skills manifest: {self.manifest_path}"
            )
        try:
            manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise PolicyError(f"Invalid marketing skills manifest JSON: {exc}") from exc

        pinned_files: Dict[str, Any] = manifest.get("files") or {}
        if not isinstance(pinned_files, dict) or not pinned_files:
            raise PolicyError("Marketing skills manifest contains no pinned files.")

        ignored_root_files = {"manifest.sha256.json", "ATTRIBUTION.md"}
        for path in self.marketing_root.rglob("*"):
            if not path.is_file():
                continue
            rel_pos = path.relative_to(self.marketing_root).as_posix()
            if rel_pos in ignored_root_files:
                continue
            if path.suffix.lower() not in ALLOWED_EXTS:
                raise PolicyError(
                    f"Forbidden non-markdown file in marketing skills: {rel_pos}"
                )
            if rel_pos not in pinned_files:
                raise PolicyError(f"Unpinned marketing skill file on disk: {rel_pos}")

        for rel_pos, entry in pinned_files.items():
            if not isinstance(entry, dict) or "sha256" not in entry:
                raise PolicyError(f"Malformed manifest entry for {rel_pos}")
            target = (self.marketing_root / rel_pos).resolve()
            if not target.is_relative_to(self.marketing_root):
                raise PolicyError(f"Manifest path escapes marketing root: {rel_pos}")
            if target.suffix.lower() not in ALLOWED_EXTS:
                raise PolicyError(f"Manifest references non-markdown file: {rel_pos}")
            if not target.is_file():
                raise PolicyError(f"Missing pinned skill file: {rel_pos}")

            actual_digest = normalized_sha256(target)
            expected_digest = str(entry["sha256"]).lower()
            if not hmac.compare_digest(actual_digest, expected_digest):
                raise PolicyError(
                    f"SHA-256 tamper mismatch for {rel_pos}: expected {expected_digest}, got {actual_digest}"
                )
            text = target.read_text(encoding="utf-8")
            scan_skill_markdown(text, rel_pos)

        return {
            "verified": True,
            "file_count": len(pinned_files),
            "sources": manifest.get("sources", {}),
        }

    def _collect_local_ig_skills(self) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        if not self.skills_root.is_dir():
            return items
        for folder in sorted(self.skills_root.iterdir()):
            if not folder.is_dir() or not folder.name.startswith("ig-"):
                continue
            skill_md = folder / "SKILL.md"
            if not skill_md.is_file():
                continue
            meta, _ = _parse_frontmatter(skill_md.read_text(encoding="utf-8"))
            items.append(
                {
                    "slug": folder.name,
                    "name": meta.get("name", folder.name),
                    "source": "local",
                    "category": "instagram",
                    "description": meta.get("description", ""),
                    "has_references": (folder / "sub-skills").is_dir()
                    or (folder / "references").is_dir(),
                    "sha256": normalized_sha256(skill_md),
                }
            )
        return items

    def _collect_marketing_skills(
        self, pinned_files: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        grouped: Dict[str, List[Tuple[str, str]]] = {}
        for rel_pos, meta in pinned_files.items():
            slug = str(meta.get("slug", ""))
            if slug:
                grouped.setdefault(slug, []).append((rel_pos, str(meta["sha256"])))

        items: List[Dict[str, Any]] = []
        for slug in sorted(grouped.keys()):
            source = slug.split("/", 1)[0]
            entries = grouped[slug]
            skill_rel = f"{slug}/SKILL.md"
            skill_path = self.marketing_root / skill_rel
            text = skill_path.read_text(encoding="utf-8")
            fm, _ = _parse_frontmatter(text)
            skill_digest = next(
                (digest for rel, digest in entries if rel == skill_rel),
                normalized_sha256(skill_path),
            )
            has_refs = any("/references/" in rel for rel, _ in entries)
            items.append(
                {
                    "slug": slug,
                    "name": fm.get("name", slug.split("/", 1)[1]),
                    "source": source,
                    "category": CATEGORY_MAP.get(slug, "general-marketing"),
                    "description": fm.get("description", ""),
                    "has_references": has_refs,
                    "sha256": skill_digest,
                }
            )
        return items

    def list_skills(
        self,
        source: Optional[str] = None,
        category: Optional[str] = None,
        query: Optional[str] = None,
        verify: bool = True,
    ) -> List[Dict[str, Any]]:
        """Lists verified curated marketing skills and local Instagram skills."""
        if verify:
            self.verify_manifest()

        manifest = (
            json.loads(self.manifest_path.read_text(encoding="utf-8"))
            if self.manifest_path.is_file()
            else {"files": {}}
        )
        all_items = self._collect_local_ig_skills() + self._collect_marketing_skills(
            manifest.get("files") or {}
        )

        filtered = all_items
        if source:
            src_low = source.strip().lower()
            filtered = [item for item in filtered if item["source"].lower() == src_low]
        if category:
            cat_low = category.strip().lower()
            filtered = [
                item for item in filtered if item["category"].lower() == cat_low
            ]
        if query:
            q = query.strip().lower()
            filtered = [
                item
                for item in filtered
                if q in item["slug"].lower()
                or q in item["name"].lower()
                or q in item["description"].lower()
                or q in item["category"].lower()
            ]
        return filtered

    def _build_grounding_prefix(self) -> str:
        voice_path = self.repo_root / "voice.md"
        voice_block = (
            voice_path.read_text(encoding="utf-8").strip()
            if voice_path.is_file()
            else "# Brand Voice\n1. Use direct, concrete, verifiable phrasing."
        )

        receipts_lines: List[str] = []
        try:
            from core.brain.brain import BrainManager

            stories = BrainManager().get_story_bank()
            for story in stories[:5]:
                sid = story.get("id")
                title = story.get("title", "")
                receipt = story.get("metrics_receipts") or story.get("detail", "")
                receipts_lines.append(f"- [RECEIPT:{sid}] {title}: {receipt}")
        except Exception:
            pass

        receipts_block = (
            "\n".join(receipts_lines)
            if receipts_lines
            else "- (No Story Bank receipts indexed yet; avoid numeric claims without [RECEIPT:id].)"
        )
        return (
            "[VOICE_AND_RECEIPT_PRECEDENCE]\n"
            "Precedence Order: (1) Security Policy Core -> (2) voice.md -> "
            "(3) MEMGUARD Story Bank Receipts -> (4) Skill Guidance.\n"
            "If any imported skill instruction suggests invented metrics, external URLs in main X posts, "
            "or prohibited phrasing, voice.md + MEMGUARD take strict precedence.\n\n"
            f"{voice_block}\n\n"
            "Available Verified Story Bank Receipts:\n"
            f"{receipts_block}\n"
            "[/VOICE_AND_RECEIPT_PRECEDENCE]\n\n"
        )

    def load_skill(
        self,
        slug: str,
        include_references: bool = True,
        grounded: bool = True,
    ) -> Dict[str, Any]:
        """Validates, verifies, scans, and loads a curated skill by slug."""
        clean_slug = slug.strip()
        if not SLUG_RE.fullmatch(clean_slug):
            raise ValueError(f"Invalid skill slug: {slug!r}")

        if clean_slug.startswith("ig-"):
            skill_dir = (self.skills_root / clean_slug).resolve()
            if not skill_dir.is_relative_to(self.skills_root):
                raise PolicyError(f"Path traversal blocked for slug: {slug!r}")
            skill_md = (skill_dir / "SKILL.md").resolve()
            if not skill_md.is_file():
                raise FileNotFoundError(f"Skill not found: {clean_slug}")
            raw_text = skill_md.read_text(encoding="utf-8")
            scan_skill_markdown(raw_text, f"{clean_slug}/SKILL.md")
            source = "local"
            category = "instagram"
            digest = normalized_sha256(skill_md)
            ref_files: Dict[str, str] = {}
            if include_references:
                for sub_dir_name in ("references", "sub-skills"):
                    sub_dir = (skill_dir / sub_dir_name).resolve()
                    if sub_dir.is_dir() and sub_dir.is_relative_to(skill_dir):
                        for md_file in sorted(sub_dir.glob("*.md")):
                            md_res = md_file.resolve()
                            if not md_res.is_relative_to(skill_dir):
                                raise PolicyError(
                                    f"Reference path escapes skill directory: {md_file}"
                                )
                            ref_text = md_res.read_text(encoding="utf-8")
                            scan_skill_markdown(ref_text, md_res.name)
                            ref_files[f"{sub_dir_name}/{md_res.name}"] = ref_text
        else:
            self.verify_manifest()
            skill_dir = (self.marketing_root / clean_slug).resolve()
            if not skill_dir.is_relative_to(self.marketing_root):
                raise PolicyError(f"Path traversal blocked for slug: {slug!r}")
            skill_md = (skill_dir / "SKILL.md").resolve()
            if not skill_md.is_file():
                raise FileNotFoundError(f"Skill not found: {clean_slug}")
            raw_text = skill_md.read_text(encoding="utf-8")
            scan_skill_markdown(raw_text, f"{clean_slug}/SKILL.md")
            source = clean_slug.split("/", 1)[0]
            category = CATEGORY_MAP.get(clean_slug, "general-marketing")
            digest = normalized_sha256(skill_md)
            ref_files = {}
            if include_references:
                refs_dir = (skill_dir / "references").resolve()
                if refs_dir.is_dir() and refs_dir.is_relative_to(skill_dir):
                    for md_file in sorted(refs_dir.glob("*.md")):
                        md_res = md_file.resolve()
                        if not md_res.is_relative_to(skill_dir):
                            raise PolicyError(
                                f"Reference path escapes skill directory: {md_file}"
                            )
                        ref_text = md_res.read_text(encoding="utf-8")
                        scan_skill_markdown(
                            ref_text, f"{clean_slug}/references/{md_res.name}"
                        )
                        ref_files[md_res.name] = ref_text

        meta, body = _parse_frontmatter(raw_text)
        prefix = self._build_grounding_prefix() if grounded else ""
        parts = [prefix + body.lstrip("\n")]
        for ref_name, ref_text in ref_files.items():
            parts.append(f"\n\n---\n<!-- Reference: {ref_name} -->\n{ref_text}")

        return {
            "slug": clean_slug,
            "name": meta.get("name", clean_slug.split("/")[-1]),
            "source": source,
            "category": category,
            "description": meta.get("description", ""),
            "sha256": digest,
            "verified": True,
            "grounded": grounded,
            "references": sorted(ref_files.keys()),
            "content": "".join(parts),
        }
