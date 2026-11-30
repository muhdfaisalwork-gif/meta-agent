function escapeHtml(str) {
    return String(str ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function showBanner(msg) {
    const b = document.getElementById('status-banner');
    const t = document.getElementById('status-banner-text');
    if (b && t) {
        t.textContent = msg;
        b.classList.remove('hidden');
    }
}

function switchTab(tabId) {
    document.querySelectorAll('.tab-pane').forEach(el => el.classList.add('hidden'));
    const target = document.getElementById(`tab-${tabId}`);
    if (target) target.classList.remove('hidden');

    document.querySelectorAll('.sidebar-btn').forEach(btn => {
        btn.classList.remove('bg-dark-700', 'border', 'border-dark-600', 'text-slate-100');
        btn.classList.add('text-slate-400');
    });
    const activeBtn = document.getElementById(`tab-btn-${tabId}`);
    if (activeBtn) {
        activeBtn.classList.add('bg-dark-700', 'border', 'border-dark-600', 'text-slate-100');
        activeBtn.classList.remove('text-slate-400');
    }

    if (tabId === 'overview') loadPlatformsMatrix();
    if (tabId === 'skills') loadMarketingSkills();
    if (tabId === 'approvals') loadA2ACard();
    if (tabId === 'sheet') loadSheetRows();
    if (tabId === 'comments') loadCommentsLog();
    if (tabId === 'brain') loadBrainData();
    if (tabId === 'seo') {
        loadSeoAudit();
        loadLaunchPack();
    }
}

async function loadPlatformsMatrix() {
    const grid = document.getElementById('overview-platforms-grid');
    if (!grid) return;
    try {
        const res = await fetch('/api/v2/platforms');
        const data = await res.json();
        const platforms = data.platforms || [];
        if (platforms.length === 0) {
            grid.innerHTML = `<div class="bg-dark-800 border border-dark-700 p-4 rounded-xl text-xs text-slate-400">No platforms configured.</div>`;
            return;
        }
        grid.innerHTML = platforms.map(p => {
            const statusCls = p.connected
                ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                : 'bg-amber-500/15 text-amber-300 border-amber-500/30';
            const statusText = p.connected ? 'CONNECTED' : 'LOCAL MODE';
            const caps = (p.capabilities || []).map(c =>
                `<span class="text-[10px] font-mono bg-dark-900 border border-dark-700 text-slate-300 px-2 py-0.5 rounded">${escapeHtml(c)}</span>`
            ).join('');
            return `
                <div class="bg-dark-800 border border-dark-700 rounded-xl p-4 flex flex-col justify-between space-y-3">
                    <div class="space-y-2">
                        <div class="flex items-center justify-between">
                            <div class="flex items-center gap-2">
                                <span class="text-xs font-mono font-bold bg-dark-700 border border-dark-600 text-slate-200 px-2 py-0.5 rounded">${escapeHtml(p.short_code)}</span>
                                <h3 class="text-sm font-semibold text-slate-100">${escapeHtml(p.name)}</h3>
                            </div>
                            <span class="px-2 py-0.5 rounded text-[10px] font-mono border ${statusCls}">${statusText}</span>
                        </div>
                        <div class="text-[11px] font-mono text-slate-400">auth=${escapeHtml(p.auth_method)} | skill=${escapeHtml(p.skill_slug || '')} | cap=${escapeHtml(p.daily_cap)}/day</div>
                        <div class="flex flex-wrap gap-1.5 pt-1">${caps}</div>
                    </div>
                    <div class="grid grid-cols-4 gap-1.5 pt-2 border-t border-dark-700">
                        <button onclick="openPlatformAction('${escapeHtml(p.name)}', 'publisher')" class="bg-blue-600 hover:bg-blue-500 text-white py-1.5 rounded-lg text-[11px] font-medium transition">Publish</button>
                        <button onclick="openPlatformAction('${escapeHtml(p.name)}', 'comments')" class="bg-dark-700 hover:bg-dark-600 border border-dark-600 text-slate-200 py-1.5 rounded-lg text-[11px] transition">Reply</button>
                        <button onclick="openSkillFromHub('${escapeHtml(p.skill_slug || '')}')" class="bg-dark-700 hover:bg-dark-600 border border-dark-600 text-slate-200 py-1.5 rounded-lg text-[11px] transition">Skill</button>
                        <button onclick="openPlatformAction('${escapeHtml(p.name)}', 'login')" class="bg-dark-700 hover:bg-dark-600 border border-dark-600 text-slate-200 py-1.5 rounded-lg text-[11px] transition">Auth</button>
                    </div>
                </div>
            `;
        }).join('');
    } catch (e) {
        grid.innerHTML = `<div class="bg-dark-800 border border-dark-700 p-4 rounded-xl text-xs text-rose-400">${escapeHtml(e.message)}</div>`;
    }
}

function openPlatformAction(platformName, tabId) {
    if (tabId === 'publisher') {
        const sel = document.getElementById('pub-platform');
        if (sel) sel.value = platformName;
    } else if (tabId === 'comments') {
        const sel = document.getElementById('com-platform');
        if (sel) sel.value = platformName;
    }
    switchTab(tabId);
}

async function openSkillFromHub(slug) {
    switchTab('skills');
    if (slug) {
        await inspectMarketingSkill(slug);
    }
}

async function recordInboundAndReply(recordFirst) {
    const outEl = document.getElementById('inbox-output');
    const payload = {
        platform: document.getElementById('inbox-platform')?.value || 'instagram',
        country_iso: document.getElementById('inbox-country')?.value.trim() || 'US',
        thread_key: document.getElementById('inbox-thread-key')?.value.trim() || 'ig_thread:demo_1',
        draft_text: document.getElementById('inbox-draft-text')?.value || '',
        record_inbound_first: Boolean(recordFirst),
        idempotency_key: `ui:${Date.now()}`
    };
    try {
        const res = await fetch('/api/v2/inbox/reply', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const data = await res.json();
        outEl.textContent = JSON.stringify(data, null, 2);
        showBanner(`Unified Inbox (${res.status}): ${data.status || data.error}`);
    } catch (e) {
        outEl.textContent = e.message;
    }
}

async function runBuyerIntentScore() {
    const outEl = document.getElementById('rev-buyer-output');
    const payload = {
        author_title: document.getElementById('rev-buyer-title')?.value || '',
        text: document.getElementById('rev-buyer-text')?.value || ''
    };
    const res = await fetch('/api/v2/revenue/score-buyer', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    });
    outEl.textContent = JSON.stringify(await res.json(), null, 2);
}

async function runSponsorPitchDraft() {
    const outEl = document.getElementById('rev-pitch-output');
    const payload = {
        brand_name: document.getElementById('rev-brand')?.value || 'AcmeCloud',
        competitor_channel_name: document.getElementById('rev-competitor')?.value || 'InfraWeekly',
        trailing_30d_engaged_views: parseInt(document.getElementById('rev-views')?.value || '42000', 10)
    };
    const res = await fetch('/api/v2/revenue/sponsor-pitch', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    });
    const data = await res.json();
    outEl.textContent = data.pitch || JSON.stringify(data, null, 2);
}

async function runColdEmailCheck() {
    const outEl = document.getElementById('rev-hygiene-output');
    const bodyText = document.getElementById('rev-pitch-output')?.textContent || '';
    const payload = {
        sender_domain: document.getElementById('rev-sender-domain')?.value || 'get-metanexus.com',
        primary_domain: 'metanexus.ai',
        recipient_email: document.getElementById('rev-recipient')?.value || 'alex@acme.io',
        body_text: bodyText,
        recent_bounce_rate_pct: 0.4,
        recent_spam_complaint_pct: 0.01
    };
    const res = await fetch('/api/v2/revenue/cold-email-check', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    });
    outEl.textContent = JSON.stringify(await res.json(), null, 2);
}

async function loadMarketingSkills() {
    const source = document.getElementById('skills-source-filter')?.value || '';
    const query = document.getElementById('skills-search-input')?.value.trim() || '';
    const params = new URLSearchParams();
    if (source) params.set('source', source);
    if (query) params.set('query', query);

    const listBox = document.getElementById('skills-list-box');
    const badge = document.getElementById('skills-manifest-badge');
    try {
        const res = await fetch(`/api/v2/skills?${params.toString()}`);
        const data = await res.json();
        if (!res.ok) {
            listBox.innerHTML = `<div class="p-3 text-rose-400">${escapeHtml(data.detail || 'Verification failed')}</div>`;
            if (badge) badge.textContent = 'Manifest Error';
            return;
        }
        const skills = data.skills || [];
        if (badge) badge.textContent = `${skills.length} skills verified`;
        if (skills.length === 0) {
            listBox.innerHTML = `<div class="p-4 text-slate-500">No skills match the current filter.</div>`;
            return;
        }
        listBox.innerHTML = '';
        skills.forEach(s => {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'w-full text-left bg-dark-900 hover:bg-dark-700 border border-dark-700 rounded-lg p-3 transition block';
            btn.onclick = () => inspectMarketingSkill(s.slug);

            const top = document.createElement('div');
            top.className = 'flex items-center justify-between gap-2 mb-1';
            const titleEl = document.createElement('span');
            titleEl.className = 'font-mono font-semibold text-slate-100';
            titleEl.textContent = s.slug;
            const catEl = document.createElement('span');
            catEl.className = 'text-[10px] font-mono bg-dark-800 border border-dark-600 text-slate-300 px-2 py-0.5 rounded';
            catEl.textContent = `${s.source} · ${s.category}`;
            top.appendChild(titleEl);
            top.appendChild(catEl);

            const descEl = document.createElement('p');
            descEl.className = 'text-[11px] text-slate-400 line-clamp-2';
            descEl.textContent = s.description || 'No description';

            btn.appendChild(top);
            btn.appendChild(descEl);
            listBox.appendChild(btn);
        });
    } catch (e) {
        if (listBox) listBox.innerHTML = `<div class="p-3 text-rose-400">${escapeHtml(e.message)}</div>`;
    }
}

async function verifySkillsManifest() {
    const badge = document.getElementById('skills-manifest-badge');
    try {
        const res = await fetch('/api/v2/skills/verify', { method: 'POST' });
        const data = await res.json();
        if (!res.ok) {
            if (badge) badge.textContent = 'Tamper Detected';
            showBanner(`Manifest verification failed: ${data.detail || 'Policy error'}`);
            return;
        }
        if (badge) badge.textContent = `SHA-256 OK (${data.file_count} files)`;
        showBanner(`Verified ${data.file_count} pinned skill markdown files with zero policy violations.`);
    } catch (e) {
        showBanner(`Verification error: ${e.message}`);
    }
}

async function inspectMarketingSkill(slug) {
    const titleEl = document.getElementById('skill-detail-title');
    const metaEl = document.getElementById('skill-detail-meta');
    const bodyEl = document.getElementById('skill-detail-content');
    const encodedPath = slug.split('/').map(encodeURIComponent).join('/');
    try {
        const res = await fetch(`/api/v2/skills/${encodedPath}?include_references=true&grounded=true`);
        const data = await res.json();
        if (!res.ok) {
            titleEl.textContent = `Error loading ${slug}`;
            bodyEl.textContent = data.detail || 'Failed to load skill';
            return;
        }
        titleEl.textContent = `${data.slug} (${data.name})`;
        metaEl.textContent = `source=${data.source} | category=${data.category} | sha256=${(data.sha256 || '').slice(0, 12)}... | refs=${(data.references || []).length}`;
        bodyEl.textContent = data.content || '';
    } catch (e) {
        bodyEl.textContent = e.message;
    }
}

async function runYoutubeLint() {
    const outEl = document.getElementById('yt-lint-output');
    const payload = {
        title_text: document.getElementById('yt-title').value,
        thumb_text: document.getElementById('yt-thumb').value,
        video_duration_sec: parseInt(document.getElementById('yt-duration').value || '600', 10),
        hook_text: document.getElementById('yt-hook').value,
        chapters_text: document.getElementById('yt-chapters').value
    };
    try {
        const res = await fetch('/api/v2/lint/youtube', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const data = await res.json();
        outEl.textContent = JSON.stringify(data, null, 2);
        showBanner(`YouTube Linter finished: passed=${Boolean(data.passed)}`);
    } catch (e) {
        outEl.textContent = e.message;
    }
}

async function runV2Scrubber() {
    const outEl = document.getElementById('scrub-output');
    const rawReceipts = document.getElementById('scrub-receipts').value
        .split(',')
        .map(s => s.trim())
        .filter(Boolean);
    const payload = {
        platform: document.getElementById('scrub-platform').value,
        text: document.getElementById('scrub-input').value,
        valid_receipts: rawReceipts
    };
    try {
        const res = await fetch('/api/v2/scrubber/check', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const data = await res.json();
        outEl.textContent = JSON.stringify(data, null, 2);
        showBanner(`Text Gate check: passed=${Boolean(data.passed)}`);
    } catch (e) {
        outEl.textContent = e.message;
    }
}

async function runInboundTriage() {
    const outEl = document.getElementById('triage-output');
    const payload = {
        platform: document.getElementById('triage-platform').value,
        raw_text: document.getElementById('triage-input').value
    };
    try {
        const res = await fetch('/api/v2/triage', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const data = await res.json();
        outEl.textContent = JSON.stringify(data, null, 2);
    } catch (e) {
        outEl.textContent = e.message;
    }
}

async function issueApprovalToken() {
    const outEl = document.getElementById('approval-output');
    const key = document.getElementById('approval-key').value.trim();
    const toolName = document.getElementById('approval-tool').value;
    const platform = document.getElementById('approval-platform').value.trim() || 'x';
    let parsedArgs = {};
    try {
        parsedArgs = JSON.parse(document.getElementById('approval-args').value || '{}');
    } catch (e) {
        outEl.textContent = `Invalid JSON arguments: ${e.message}`;
        return;
    }
    try {
        const res = await fetch('/api/v2/policy/issue-approval', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-Nexus-Approver-Key': key
            },
            body: JSON.stringify({ tool_name: toolName, platform, arguments: parsedArgs, ttl_secs: 300 })
        });
        const data = await res.json();
        outEl.textContent = JSON.stringify(data, null, 2);
    } catch (e) {
        outEl.textContent = e.message;
    }
}

async function loadA2ACard() {
    const el = document.getElementById('a2a-card-output');
    try {
        const res = await fetch('/.well-known/agent.json');
        const data = await res.json();
        el.textContent = JSON.stringify(data, null, 2);
    } catch (e) {
        el.textContent = e.message;
    }
}

async function loadSeoAudit() {
    try {
        const res = await fetch('/api/seo/audit');
        const data = await res.json();
        document.getElementById('seo-score-val').textContent = `${data.score}/100`;
        document.getElementById('seo-grade-badge').textContent = `Grade ${data.grade}`;
        document.getElementById('seo-gh-cmd').textContent = data.gh_cli_command || '';
        const box = document.getElementById('seo-checklist-box');
        box.innerHTML = (data.checklist || []).map(item => `
            <div class="flex items-center justify-between bg-dark-900 border border-dark-700 px-3.5 py-2 rounded-lg">
                <div>
                    <strong class="text-slate-200">${escapeHtml(item.item)}</strong>
                    <span class="text-slate-400 ml-2">${escapeHtml(item.note)}</span>
                </div>
                <span class="px-2 py-0.5 rounded text-[11px] font-mono ${item.status === 'pass' ? 'bg-emerald-500/15 text-emerald-300' : 'bg-amber-500/15 text-amber-300'}">${escapeHtml((item.status || '').toUpperCase())}</span>
            </div>
        `).join('');
    } catch (e) {
        console.error(e);
    }
}

async function installCommunityFiles() {
    const res = await fetch('/api/seo/install-community-files', { method: 'POST' });
    const data = await res.json();
    showBanner(data.message);
    loadSeoAudit();
}

async function applyOptimizedReadme() {
    const res = await fetch('/api/seo/optimize-readme', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ apply: true })
    });
    const data = await res.json();
    showBanner(`Optimized README.md written to disk (${data.byte_count} bytes).`);
    loadSeoAudit();
}

async function loadLaunchPack() {
    const channel = document.getElementById('seo-launch-channel').value;
    const res = await fetch('/api/seo/launch-pack', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ channel })
    });
    const data = await res.json();
    document.getElementById('seo-launch-output').textContent = (data.packs && data.packs[channel]) || '';
}

async function loadSystemStatus() {
    try {
        const res = await fetch('/api/status');
        const data = await res.json();

        const platMap = data.auth?.platforms || {};
        const headerSpecs = [
            ['youtube', 'yt-auth-dot', 'yt-auth-label', 'Live', 'Local'],
            ['instagram', 'ig-auth-dot', 'ig-auth-label', 'Connected', 'Local Mode'],
            ['facebook', 'fb-auth-dot', 'fb-auth-label', 'Connected', 'Local Mode'],
            ['threads', 'th-auth-dot', 'th-auth-label', 'Live', 'Local'],
            ['whatsapp', 'wa-auth-dot', 'wa-auth-label', 'Live', 'Local'],
            ['x', 'x-auth-dot', 'x-auth-label', 'Live', 'Local'],
            ['tiktok', 'tt-auth-dot', 'tt-auth-label', 'Live', 'Local'],
            ['linkedin', 'li-auth-dot', 'li-auth-label', 'Live', 'Local'],
            ['reddit', 'rd-auth-dot', 'rd-auth-label', 'Live', 'Local'],
        ];
        headerSpecs.forEach(([key, dotId, lblId, okTxt, localTxt]) => {
            const ok = key === 'instagram'
                ? Boolean(data.auth?.instagram_authenticated)
                : (key === 'facebook' ? Boolean(data.auth?.facebook_authenticated) : Boolean(platMap[key]?.authenticated));
            const dot = document.getElementById(dotId);
            const lbl = document.getElementById(lblId);
            if (dot) dot.className = `w-2 h-2 rounded-full ${ok ? 'bg-emerald-400' : 'bg-amber-400'}`;
            if (lbl) lbl.textContent = ok ? okTxt : localTxt;
        });

        document.getElementById('active-llm-badge').textContent = `${data.llm?.active_provider}/${data.llm?.current_model}`;

        const g = data.guardrails || {};
        document.getElementById('stat-reels-cap').textContent = `${g.reels_published_today || 0} / ${g.max_reels_per_day || 5}`;
        document.getElementById('stat-comments-cap').textContent = `${g.comments_posted_today || 0} / ${g.max_comments_per_session || 20}`;

        const ms = data.master_sheet || {};
        document.getElementById('card-total-videos').textContent = ms.total_videos || 0;
        document.getElementById('card-downloaded-videos').textContent = ms.downloaded || 0;
        document.getElementById('card-ready-videos').textContent = ms.ready_to_post || 0;
        document.getElementById('card-published-videos').textContent = ms.published || 0;
    } catch (e) {
        console.error('Status check failed:', e);
    }
}

async function loadMusicLibrary() {
    try {
        const res = await fetch('/api/music');
        const data = await res.json();
        const selects = document.querySelectorAll('.music-select');
        selects.forEach(sel => {
            sel.innerHTML = '';
            (data.tracks || []).forEach(t => {
                const opt = document.createElement('option');
                opt.value = t.name;
                opt.textContent = `${t.name} (${t.size_kb} KB)`;
                sel.appendChild(opt);
            });
        });
    } catch (e) {
        console.error(e);
    }
}

async function loadSheetRows() {
    try {
        const res = await fetch('/api/sheet');
        const data = await res.json();
        const tbody = document.getElementById('sheet-table-body');
        const rows = data.rows || [];
        if (rows.length === 0) {
            tbody.innerHTML = `<tr><td colspan="8" class="py-8 text-center text-slate-400">No saved videos in sheet yet. Click "Run Pipeline" or open "Saved &amp; yt-dlp".</td></tr>`;
            return;
        }
        tbody.innerHTML = rows.map(r => {
            const badgeColor = r.repost_status === 'Published'
                ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                : (r.repost_status === 'Ready to Post' ? 'bg-blue-500/15 text-blue-300 border-blue-500/30' : 'bg-amber-500/15 text-amber-300 border-amber-500/30');
            const mp4File = (r.ready_mp4_path || r.local_mp4_path || '').split(/[\\/]/).pop();
            return `
                <tr class="hover:bg-dark-700/40 transition">
                    <td class="py-3 px-4 font-mono font-bold text-slate-300">#${escapeHtml(r.id)}</td>
                    <td class="py-3 px-4 font-semibold">${escapeHtml(r.platform)}</td>
                    <td class="py-3 px-4 max-w-xs truncate" title="${escapeHtml(r.video_name_hook || '')}">${escapeHtml(r.video_name_hook)}</td>
                    <td class="py-3 px-4 font-mono text-slate-400">${escapeHtml(r.creator_handle)}</td>
                    <td class="py-3 px-4 text-slate-300">${escapeHtml(r.music_used)}</td>
                    <td class="py-3 px-4 font-mono text-slate-400 text-[11px]">${escapeHtml(mp4File || 'N/A')}</td>
                    <td class="py-3 px-4"><span class="px-2 py-0.5 rounded text-[11px] border ${badgeColor}">${escapeHtml(r.repost_status)}</span></td>
                    <td class="py-3 px-4 space-x-1.5">
                        <button onclick="quickMixRow(${Number(r.id)})" class="bg-dark-700 hover:bg-dark-600 border border-dark-600 text-slate-200 px-2.5 py-1 rounded text-[11px] transition">Mix MP3</button>
                        <button onclick="quickPublishRow(${Number(r.id)}, '${escapeHtml(r.platform)}')" class="bg-blue-600/20 hover:bg-blue-600 text-blue-200 hover:text-white px-2.5 py-1 rounded text-[11px] transition">Publish</button>
                    </td>
                </tr>
            `;
        }).join('');
        loadSystemStatus();
    } catch (e) {
        console.error(e);
    }
}

async function quickMixRow(videoId) {
    showBanner(`Mixing Video #${videoId} with local MP3 (20% original / 85% music) via FFmpeg...`);
    const res = await fetch('/api/mixer', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenario: 'a', video_id: videoId })
    });
    const data = await res.json();
    showBanner(`Mixed Video #${videoId} -> ${data.output_path || data.message}`);
    loadSheetRows();
}

async function quickPublishRow(videoId, platform) {
    showBanner(`Publishing Video #${videoId} to ${platform}...`);
    const res = await fetch('/api/publish', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ platform, video_id: videoId })
    });
    const data = await res.json();
    showBanner(`${platform} Publish Complete. Posted URL: ${data.posted_url || data.message}`);
    loadSheetRows();
}

async function extractSingleUrl() {
    const url = document.getElementById('extract-url-input').value.trim() || 'https://www.instagram.com/reel/C8CustomMetaReel/';
    const platform = document.getElementById('extract-platform-select').value;
    showBanner(`Extracting ${url} via yt-dlp and updating saved_videos_log.xlsx...`);
    const res = await fetch('/api/extract', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url, platform })
    });
    const data = await res.json();
    showBanner(`Extracted and added Row #${data.record?.id || ''} to saved_videos_log.xlsx.`);
    switchTab('sheet');
}

async function scrapeSavedCollection(platform) {
    showBanner(`Running Saved Extractor for ${platform}...`);
    const res = await fetch('/api/extract', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ platform, max_items: 3 })
    });
    const data = await res.json();
    showBanner(`Processed ${data.processed_count || 0} saved videos into saved_videos_log.xlsx.`);
    switchTab('sheet');
}

async function runScenarioA() {
    const videoId = parseInt(document.getElementById('mix-a-video-id').value || '1', 10);
    const mp3Name = document.getElementById('mix-a-mp3').value;
    showBanner(`Running Scenario A (20% Video Audio + 85% ${mp3Name})...`);
    const res = await fetch('/api/mixer', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenario: 'a', video_id: videoId, mp3_name: mp3Name })
    });
    const data = await res.json();
    showBanner(`Scenario A Complete: ${data.output_path || data.message}`);
    loadSheetRows();
}

async function runScenarioB() {
    const hookText = document.getElementById('mix-b-hook').value;
    const mp3Name = document.getElementById('mix-b-mp3').value;
    showBanner(`Rendering 15s 1080x1920 9:16 Reel from visual card + ${mp3Name}...`);
    const res = await fetch('/api/mixer', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenario: 'b', hook_text: hookText, mp3_name: mp3Name, duration_sec: 15 })
    });
    const data = await res.json();
    showBanner(`Scenario B 15s Reel Created: ${data.output_path || data.message}`);
    loadSystemStatus();
}

async function runScenarioC() {
    const videoId = parseInt(document.getElementById('mix-c-video-id').value || '1', 10);
    const song = document.getElementById('mix-c-song').value;
    const res = await fetch('/api/mixer', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenario: 'c', video_id: videoId, native_song: song })
    });
    const data = await res.json();
    showBanner(`Flagged Row #${videoId} with ${data.music_used}.`);
    loadSheetRows();
}

async function draftMetaCaption() {
    const topic = document.getElementById('pub-topic').value;
    const platform = document.getElementById('pub-platform').value;
    showBanner(`Drafting humanized ${platform} caption...`);
    const res = await fetch('/api/caption/draft', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ topic_or_title: topic, platform })
    });
    const data = await res.json();
    document.getElementById('pub-caption-box').value = data.caption || '';
    showBanner(`Caption generated via ${data.provider}/${data.model_used} (AI Tells: ${data.audit?.ai_tell_count || 0}).`);
}

async function publishSelectedPlatform() {
    const platform = document.getElementById('pub-platform')?.value || 'Instagram';
    await publishReel(platform);
}

async function publishReel(platform) {
    const videoId = parseInt(document.getElementById('pub-video-id').value || '1', 10);
    const caption = document.getElementById('pub-caption-box').value;
    const title = document.getElementById('pub-title')?.value || '';
    const dryRun = Boolean(document.getElementById('pub-dry-run')?.checked);
    const isSponsored = Boolean(document.getElementById('pub-is-sponsored')?.checked);
    const aiDisclosure = Boolean(document.getElementById('pub-ai-disclosure')?.checked);
    const targetExtra = document.getElementById('pub-target-extra')?.value.trim() || '';
    const sel = document.getElementById('pub-platform');
    if (sel) sel.value = platform;
    showBanner(`Running ${platform} Publisher for Row #${videoId} (dry_run=${dryRun})...`);
    const res = await fetch('/api/publish', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            platform,
            video_id: videoId,
            caption,
            title,
            dry_run: dryRun,
            is_sponsored: isSponsored,
            uses_synthetic_ai_media: aiDisclosure,
            ai_synthetic_disclosure_toggle: aiDisclosure,
            subreddit: targetExtra || 'SideProject',
            recipient_id: targetExtra
        })
    });
    const data = await res.json();
    document.getElementById('pub-execution-log').textContent = JSON.stringify(data, null, 2);
    showBanner(data.message || `${platform} publish complete.`);
    loadSystemStatus();
}

async function runCommentEngine(mode) {
    const platform = document.getElementById('com-platform').value;
    const author = document.getElementById('com-author').value;
    const commentText = document.getElementById('com-incoming').value;
    const hashtag = document.getElementById('com-hashtag').value;
    showBanner(`Running Comment Engine (${mode}) on ${platform}...`);
    await fetch('/api/comments/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            platform,
            mode,
            author_name: author,
            comment_text: commentText,
            hashtag_or_topic: hashtag
        })
    });
    showBanner('Comment action completed with 50-90ms keystroke pacing.');
    loadCommentsLog();
    loadSystemStatus();
}

async function loadCommentsLog() {
    const res = await fetch('/api/comments/log');
    const data = await res.json();
    const container = document.getElementById('comments-log-list');
    const list = data.comments || [];
    if (list.length === 0) {
        container.innerHTML = `<div class="text-slate-500">No comments logged yet.</div>`;
        return;
    }
    container.innerHTML = list.map(c => `
        <div class="bg-dark-900 border border-dark-700 p-3.5 rounded-lg flex flex-col gap-1">
            <div class="flex items-center justify-between">
                <span class="font-semibold text-slate-200">[${escapeHtml(c.platform)} // ${escapeHtml(c.mode)}] ${escapeHtml(c.author_name || '')}</span>
                <span class="text-[11px] text-slate-500 font-mono">${escapeHtml(c.created_at)}</span>
            </div>
            ${c.comment_text ? `<div class="text-slate-400">Incoming: "${escapeHtml(c.comment_text)}"</div>` : ''}
            <div class="text-emerald-300 font-medium">Agent Typed: "${escapeHtml(c.reply_text)}"</div>
        </div>
    `).join('');
}

async function loadBrainData() {
    const res = await fetch('/api/brain');
    const data = await res.json();
    const grid = document.getElementById('brain-receipts-grid');
    grid.innerHTML = (data.story_bank || []).map(s => `
        <div class="bg-dark-800 border border-dark-700 p-4 rounded-xl space-y-1.5">
            <div class="flex items-center justify-between">
                <span class="text-xs bg-dark-700 border border-dark-600 text-slate-200 px-2 py-0.5 rounded font-mono">${escapeHtml(s.category)}</span>
                <span class="text-xs text-slate-400 font-mono">${escapeHtml(s.year_or_date)}</span>
            </div>
            <h4 class="font-bold text-sm text-white">${escapeHtml(s.title)}</h4>
            <p class="text-xs text-slate-300">${escapeHtml(s.detail)}</p>
            <div class="text-xs text-slate-400 font-mono pt-1">Receipt [RECEIPT:${escapeHtml(s.id)}]: ${escapeHtml(s.metrics_receipts)}</div>
        </div>
    `).join('');
}

async function launchInteractiveBrowser() {
    const platIds = [
        ['youtube', 'login-plat-youtube'],
        ['instagram', 'login-plat-instagram'],
        ['facebook', 'login-plat-facebook'],
        ['threads', 'login-plat-threads'],
        ['whatsapp', 'login-plat-whatsapp'],
        ['x', 'login-plat-x'],
        ['tiktok', 'login-plat-tiktok'],
        ['linkedin', 'login-plat-linkedin'],
        ['reddit', 'login-plat-reddit'],
    ];
    const platforms = platIds
        .filter(([, elId]) => document.getElementById(elId)?.checked)
        .map(([key]) => key);
    const res = await fetch('/api/auth/launch-browser', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ platforms })
    });
    const data = await res.json();
    showBanner(data.message);
}

async function savePlatformCookies() {
    const payload = {
        ig_sessionid: document.getElementById('cookie-ig-sessionid')?.value.trim() || null,
        fb_c_user: document.getElementById('cookie-fb-cuser')?.value.trim() || null,
        fb_xs: document.getElementById('cookie-fb-xs')?.value.trim() || null,
        threads_sessionid: document.getElementById('cookie-th-sessionid')?.value.trim() || null,
        whatsapp_session: document.getElementById('cookie-wa-session')?.value.trim() || null,
        x_auth_token: document.getElementById('cookie-x-authtoken')?.value.trim() || null,
        tiktok_sessionid: document.getElementById('cookie-tt-sessionid')?.value.trim() || null,
        linkedin_li_at: document.getElementById('cookie-li-at')?.value.trim() || null,
        youtube_sapisid: document.getElementById('cookie-yt-sapisid')?.value.trim() || null,
        reddit_session: document.getElementById('cookie-rd-session')?.value.trim() || null,
    };
    const res = await fetch('/api/auth/cookies', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    });
    const data = await res.json();
    showBanner(data.message);
    loadSystemStatus();
    loadPlatformsMatrix();
}

async function runFullAutoCycle() {
    showBanner('Running full local pipeline (Extract -> FFmpeg Mix -> Publish & Reply)...');
    const res = await fetch('/api/auto-cycle', { method: 'POST' });
    const data = await res.json();
    showBanner(`Pipeline complete. Extracted: ${data.step_1_saved_extraction?.processed_count}, Mixed: ${data.step_2_media_music_mixer?.mixed_count}.`);
    loadSheetRows();
}

document.addEventListener('DOMContentLoaded', () => {
    lucide.createIcons();
    loadPlatformsMatrix();
    loadSystemStatus();
    loadMusicLibrary();
    loadSheetRows();
});
