# Marketing Skills Attribution & Provenance

All skills under core/skills/marketing/ are imported as **Markdown-only** (SKILL.md and 
eferences/*.md only; zero executable .py, .js, .ts, .sh, .mjs, or .cjs scripts) and pinned via LF-normalized SHA-256 digests in manifest.sha256.json.

## Upstream Sources (MIT Licensed)

1. **coreyhaines31/marketingskills** (MIT)
   - Repository: https://github.com/coreyhaines31/marketingskills
   - Pinned Commit: 2bf95edb4ebd37198ab7fd18b99ba95c2145ec64
   - Curated Skills (18): product-marketing, social, copywriting, copy-editing, ad-creative, ads, cold-email, emails, content-strategy, influencer-marketing, prospecting, launch, offers, lead-magnets, marketing-psychology, marketing-loops, marketing-council, video

2. **kostja94/marketing-skills** (MIT)
   - Repository: https://github.com/kostja94/marketing-skills
   - Pinned Commit: ac823a127782355339f21aef6c87f1ccff751c84
   - Curated Skills (12): youtube, tiktok, x, linkedin, reddit, github, meta-ads, tiktok-ads, youtube-ads, linkedin-ads, creator-program, employee-generated-content

## Security & Verification Policy

- Fail-closed verification via python_workers/skills_registry.py (MarketingSkillRegistry.verify_manifest()).
- Any modified, unpinned, non-Markdown, hidden-Unicode, or prompt-injection-tainted skill file raises PolicyError.
- Generated copy using any skill remains grounded by oice.md precedence and verified Story Bank receipts (MEMGUARD).
