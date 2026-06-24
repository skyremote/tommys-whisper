/* Tommy's Whisper dashboard — vanilla JS, no build step.
   Talks to the Python backend through window.pywebview.api. When opened in a
   plain browser (no pywebview), a mock API kicks in so the design previews. */

'use strict';

let STATE = null;
let CURRENT_VIEW = 'home';

/* ---------- backend bridge ---------- */
function hasBackend() {
  return typeof window.pywebview !== 'undefined' && window.pywebview.api;
}

async function call(method, ...args) {
  if (hasBackend() && typeof window.pywebview.api[method] === 'function') {
    return window.pywebview.api[method](...args);
  }
  return MOCK[method] ? MOCK[method](...args) : null;
}

/* ---------- boot ---------- */
window.addEventListener('pywebviewready', boot);
window.addEventListener('DOMContentLoaded', () => {
  paintIcons();
  wireChrome();
  // If backend already present, boot now; else give it a tick, then fall back.
  if (hasBackend()) boot();
  else setTimeout(() => { if (!STATE) boot(); }, 350);
});

async function boot() {
  STATE = await call('get_state');
  if (!STATE) return;
  applyTheme(STATE.config.theme || 'light');
  syncTopbar();
  switchView(CURRENT_VIEW);
  pollStatus();
}

/* ---------- chrome (sidebar, topbar, theme) ---------- */
function wireChrome() {
  document.getElementById('nav').addEventListener('click', (e) => {
    const item = e.target.closest('.nav-item');
    if (item) switchView(item.dataset.view);
  });
  document.getElementById('themeToggle').addEventListener('click', async () => {
    const next = (STATE?.config.theme === 'dark') ? 'light' : 'dark';
    applyTheme(next);
    STATE.config.theme = next;
    await call('set_theme', next);
  });
  document.getElementById('recordBtn').addEventListener('click', () => call('toggle_recording'));
  document.getElementById('profileSelect').addEventListener('change', async (e) => {
    await call('set_active_profile', e.target.value);
    STATE = await call('get_state');
    if (CURRENT_VIEW === 'personalization') renderPersonalization();
  });
  document.getElementById('modeSeg').addEventListener('click', async (e) => {
    const btn = e.target.closest('button[data-mode]');
    if (!btn) return;
    await call('set_mode', btn.dataset.mode);
    STATE.config.hotkey.mode = btn.dataset.mode;
    syncTopbar();
  });
}

function applyTheme(theme) {
  document.documentElement.setAttribute('data-theme', theme);
  const dark = theme === 'dark';
  document.getElementById('themeLabel').textContent = dark ? 'Light' : 'Dark';
  document.querySelector('.theme-ico').innerHTML = dark ? ICONS.sun : ICONS.moon;
}

function syncTopbar() {
  const sel = document.getElementById('profileSelect');
  const profiles = Object.keys(STATE.config.profiles || {});
  sel.innerHTML = profiles.map((p) => `<option ${p === STATE.config.active_profile ? 'selected' : ''}>${esc(p)}</option>`).join('');
  const mode = STATE.config.hotkey?.mode || 'toggle';
  document.querySelectorAll('#modeSeg button').forEach((b) => b.classList.toggle('active', b.dataset.mode === mode));
  const u = STATE.config.profiles ? 'TW' : 'TW';
  document.getElementById('avatar').textContent = u;
}

function switchView(view) {
  CURRENT_VIEW = view;
  document.querySelectorAll('.nav-item').forEach((n) => n.classList.toggle('active', n.dataset.view === view));
  document.querySelectorAll('.view').forEach((v) => v.classList.add('hidden'));
  document.getElementById('view-' + view).classList.remove('hidden');
  ({
    home: renderHome,
    personalization: renderPersonalization,
    dictionary: renderDictionary,
    snippets: renderSnippets,
    settings: renderSettings,
  }[view] || renderHome)();
}

/* ---------- status polling ---------- */
async function pollStatus() {
  try {
    const s = await call('get_status');
    if (s && s.status) reflectStatus(s.status);
  } catch (_) {}
  setTimeout(pollStatus, 700);
}

function reflectStatus(status) {
  const dot = document.getElementById('statusDot');
  const txt = document.getElementById('statusText');
  const btn = document.getElementById('recordBtn');
  const label = document.getElementById('recordLabel');
  dot.className = 'dot' + (status === 'recording' ? ' recording' : status === 'working' ? ' working' : '');
  txt.textContent = status === 'recording' ? 'Listening…' : status === 'working' ? 'Transcribing…' : 'Ready';
  btn.classList.toggle('recording', status === 'recording');
  label.textContent = status === 'recording' ? 'Stop' : 'Dictate';
  if (status === 'idle' && CURRENT_VIEW === 'home' && STATE) refreshHome();
}

/* ---------- HOME ---------- */
function renderHome() {
  const st = STATE.stats || {};
  const cards = [
    { ico: 'clock', label: 'Time saved', value: st.time_saved_label || '0m', sub: st.total_clips ? `${st.total_words} words dictated` : 'Start dictating to see this grow' },
    { ico: 'bolt', label: 'Dictation speed', value: (st.wpm || 0) + ' wpm', sub: st.wpm_multiple ? `${st.wpm_multiple}x faster than typing` : '—' },
    { ico: 'flame', label: 'Day streak', value: (st.streak_days || 0) + (st.streak_days === 1 ? ' day' : ' days'), sub: st.streak_days ? 'Keep it going!' : 'Great start!' },
  ];
  const el = document.getElementById('view-home');
  el.innerHTML = `
    <div class="cards">
      ${cards.map((c) => `
        <div class="card">
          <div class="card-label">${ICONS[c.ico]} ${c.label}</div>
          <div class="card-value">${esc(c.value)}</div>
          <div class="card-sub">${esc(c.sub)}</div>
        </div>`).join('')}
    </div>
    <div class="panel">
      <div class="panel-head"><div class="panel-title">Recent transcriptions</div></div>
      <div id="txList"></div>
    </div>`;
  renderTxList();
}

function refreshHome() {
  call('get_state').then((s) => { if (s) { STATE = s; if (CURRENT_VIEW === 'home') renderHome(); } });
}

function renderTxList() {
  const list = document.getElementById('txList');
  const items = STATE.history || [];
  if (!items.length) {
    list.innerHTML = `<div class="empty">No transcriptions yet. Press your hotkey (<span class="kbd">${esc(STATE.config.hotkey?.key || 'F9')}</span>) and start talking.</div>`;
    return;
  }
  let html = '';
  let lastDay = null;
  for (const it of items) {
    if (it.day !== lastDay) {
      lastDay = it.day;
      html += `<div class="day-label">${esc(it.day)}<span>${esc(it.date || '')}</span></div>`;
    }
    html += `
      <div class="tx" data-id="${esc(it.id)}">
        <div class="tx-ico">${ICONS.code}</div>
        <div class="tx-body">
          <div class="tx-text">${esc(it.preview || '—')}</div>
          <div class="tx-meta">${esc(it.profile)} · ${esc(it.engine)} · ${esc(it.model)}</div>
        </div>
        <div class="tx-actions">
          <button class="icon-btn" data-act="copy" title="Copy">${ICONS.copy}</button>
          <button class="icon-btn" data-act="redo" title="Re-transcribe">${ICONS.redo}</button>
          <button class="icon-btn" data-act="del" title="Delete">${ICONS.trash}</button>
        </div>
        <div class="tx-time">${esc(it.time)}</div>
      </div>`;
  }
  list.innerHTML = html;
  list.querySelectorAll('.tx').forEach((row) => {
    row.querySelectorAll('[data-act]').forEach((b) => {
      b.addEventListener('click', (e) => { e.stopPropagation(); onTxAction(row.dataset.id, b.dataset.act); });
    });
  });
}

async function onTxAction(id, act) {
  if (act === 'copy') { await call('copy_history', id); toast('Copied to clipboard'); }
  else if (act === 'del') { await call('delete_history', id); refreshHome(); }
  else if (act === 'redo') {
    const model = prompt('Re-transcribe with which local model?\n' + (STATE.model_choices || []).join(', '), STATE.config.profiles[STATE.config.active_profile]?.stt_model || 'large-v3-turbo');
    if (!model) return;
    toast('Re-transcribing…');
    const res = await call('retranscribe', id, model, 'local');
    if (res) { toast('Done — copied'); refreshHome(); }
  }
}

/* ---------- PERSONALIZATION (profiles) ---------- */
let EDITING_PROFILE = null;
function renderPersonalization() {
  const el = document.getElementById('view-personalization');
  const profiles = STATE.config.profiles || {};
  if (!EDITING_PROFILE || !profiles[EDITING_PROFILE]) EDITING_PROFILE = STATE.config.active_profile;
  const p = profiles[EDITING_PROFILE] || {};
  el.innerHTML = `
    <h2 class="section-h">Personalization</h2>
    <p class="section-sub">Profiles bundle a transcription model with custom instructions that rewrite what you say. Switch profiles from the top bar.</p>
    <div class="form-grid">
      <div class="field">
        <label>Profile</label>
        <div class="row">
          <select id="profEdit">${Object.keys(profiles).map((n) => `<option ${n === EDITING_PROFILE ? 'selected' : ''}>${esc(n)}</option>`).join('')}</select>
          <div class="btn-row"><button class="btn ghost" id="newProf">${ICONS.plus} New</button><button class="btn danger" id="delProf">Delete</button></div>
        </div>
      </div>
      <div class="field">
        <label>Profile name</label>
        <input type="text" id="pName" value="${esc(EDITING_PROFILE)}" />
      </div>
      <div class="row">
        <div class="field">
          <label>Transcription engine</label>
          <select id="pEngine">
            <option value="local" ${p.stt_engine === 'local' ? 'selected' : ''}>Local (offline, GPU)</option>
            <option value="openai" ${p.stt_engine === 'openai' ? 'selected' : ''}>OpenAI (cloud)</option>
          </select>
        </div>
        <div class="field">
          <label>Local model</label>
          <select id="pModel">${(STATE.model_choices || []).map((m) => `<option ${m === p.stt_model ? 'selected' : ''}>${esc(m)}</option>`).join('')}</select>
        </div>
      </div>
      <div class="field">
        <label>Formatter (rewrites the transcript)</label>
        <select id="pFormatter">
          <option value="none" ${p.formatter === 'none' ? 'selected' : ''}>None — paste raw (tidy only)</option>
          <option value="openai" ${p.formatter === 'openai' ? 'selected' : ''}>OpenAI</option>
          <option value="anthropic" ${p.formatter === 'anthropic' ? 'selected' : ''}>Anthropic (Claude)</option>
        </select>
        <span class="hint">Anthropic / OpenAI need a key in Settings. Claude formats only — it cannot transcribe.</span>
      </div>
      <div class="field">
        <label>Custom instructions</label>
        <textarea id="pInstr" placeholder="e.g. Rewrite as a concise, well-punctuated email. Output only the body.">${esc(p.instructions || '')}</textarea>
      </div>
      <div class="switch-row">
        <div><label>Auto-paste into the focused field</label><div class="hint">Off = copy to clipboard only</div></div>
        <label class="switch"><input type="checkbox" id="pPaste" ${p.paste !== false ? 'checked' : ''}><span class="slider"></span></label>
      </div>
      <div class="btn-row"><button class="btn" id="saveProf">Save profile</button></div>
    </div>`;
  document.getElementById('profEdit').addEventListener('change', (e) => { EDITING_PROFILE = e.target.value; renderPersonalization(); });
  document.getElementById('newProf').addEventListener('click', async () => {
    const name = prompt('New profile name'); if (!name) return;
    await call('save_profile', name, { stt_engine: 'local', stt_model: 'large-v3-turbo', formatter: 'none', instructions: '', paste: true });
    STATE = await call('get_state'); EDITING_PROFILE = name; renderPersonalization(); syncTopbar();
  });
  document.getElementById('delProf').addEventListener('click', async () => {
    if (Object.keys(STATE.config.profiles).length <= 1) { toast('Keep at least one profile'); return; }
    if (!confirm('Delete profile "' + EDITING_PROFILE + '"?')) return;
    await call('delete_profile', EDITING_PROFILE);
    STATE = await call('get_state'); EDITING_PROFILE = null; renderPersonalization(); syncTopbar();
  });
  document.getElementById('saveProf').addEventListener('click', saveProfile);
}

async function saveProfile() {
  const newName = document.getElementById('pName').value.trim() || EDITING_PROFILE;
  const profile = {
    stt_engine: document.getElementById('pEngine').value,
    stt_model: document.getElementById('pModel').value,
    formatter: document.getElementById('pFormatter').value,
    instructions: document.getElementById('pInstr').value,
    paste: document.getElementById('pPaste').checked,
  };
  if (newName !== EDITING_PROFILE) await call('delete_profile', EDITING_PROFILE);
  await call('save_profile', newName, profile);
  STATE = await call('get_state'); EDITING_PROFILE = newName;
  toast('Profile saved'); syncTopbar(); renderPersonalization();
}

/* ---------- DICTIONARY & SNIPPETS (pair editors) ---------- */
function renderPairs(viewId, title, sub, listKey, aKey, bKey, aLabel, bLabel, saveMethod) {
  const el = document.getElementById('view-' + viewId);
  const rows = (STATE.config[listKey] || []).slice();
  el.innerHTML = `
    <h2 class="section-h">${esc(title)}</h2>
    <p class="section-sub">${esc(sub)}</p>
    <div class="pairs" id="pairs"></div>
    <div class="btn-row">
      <button class="btn ghost" id="addRow">${ICONS.plus} Add</button>
      <button class="btn" id="savePairs">Save</button>
    </div>`;
  const wrap = el.querySelector('#pairs');
  function draw() {
    wrap.innerHTML = rows.map((r, i) => `
      <div class="pair" data-i="${i}">
        <input type="text" data-k="${aKey}" placeholder="${esc(aLabel)}" value="${esc(r[aKey] || '')}" />
        <input type="text" data-k="${bKey}" placeholder="${esc(bLabel)}" value="${esc(r[bKey] || '')}" />
        <button class="icon-btn" data-del="${i}">${ICONS.trash}</button>
      </div>`).join('') || `<div class="empty">Nothing yet — add your first entry.</div>`;
    wrap.querySelectorAll('[data-del]').forEach((b) => b.addEventListener('click', () => { rows.splice(+b.dataset.del, 1); draw(); }));
    wrap.querySelectorAll('input').forEach((inp) => inp.addEventListener('input', (e) => {
      const i = +e.target.closest('.pair').dataset.i; rows[i][e.target.dataset.k] = e.target.value;
    }));
  }
  draw();
  el.querySelector('#addRow').addEventListener('click', () => { rows.push({ [aKey]: '', [bKey]: '' }); draw(); });
  el.querySelector('#savePairs').addEventListener('click', async () => {
    const clean = rows.filter((r) => (r[aKey] || '').trim());
    await call(saveMethod, clean);
    STATE.config[listKey] = clean; toast('Saved');
  });
}

function renderDictionary() {
  renderPairs('dictionary', 'Dictionary', 'Fix words the model keeps getting wrong — names, brands, jargon. Applied to every transcript.', 'dictionary', 'from', 'to', 'Heard (e.g. navaigate)', 'Replace with (e.g. NavAIgate)', 'save_dictionary');
}
function renderSnippets() {
  renderPairs('snippets', 'Snippets', 'Say a trigger phrase, get the full text pasted. Handy for emails, addresses, boilerplate.', 'snippets', 'trigger', 'expand', 'Trigger (e.g. my email)', 'Expands to…', 'save_snippets');
}

/* ---------- SETTINGS ---------- */
function renderSettings() {
  const c = STATE.config;
  const el = document.getElementById('view-settings');
  el.innerHTML = `
    <h2 class="section-h">Settings</h2>
    <p class="section-sub">Hotkey, model and keys. Everything works offline; keys are optional and stored locally.</p>
    <div class="form-grid">
      <div class="row">
        <div class="field"><label>Hotkey</label>
          <select id="sKey">${(STATE.hotkey_keys || []).map((k) => `<option ${k === c.hotkey.key ? 'selected' : ''}>${esc(k)}</option>`).join('')}</select>
          <span class="hint">Pick a key you don't use while typing.</span>
        </div>
        <div class="field"><label>Hotkey mode</label>
          <select id="sMode"><option value="toggle" ${c.hotkey.mode === 'toggle' ? 'selected' : ''}>Toggle (tap to start/stop)</option><option value="push" ${c.hotkey.mode === 'push' ? 'selected' : ''}>Push-to-talk (hold)</option></select>
        </div>
      </div>
      <div class="row">
        <div class="field"><label>Default local model</label>
          <select id="sModel">${(STATE.model_choices || []).map((m) => `<option ${m === defaultModel(c) ? 'selected' : ''}>${esc(m)}</option>`).join('')}</select>
        </div>
        <div class="field"><label>Compute device</label>
          <select id="sDevice"><option value="auto" ${c.device === 'auto' ? 'selected' : ''}>Auto (GPU if available)</option><option value="cuda" ${c.device === 'cuda' ? 'selected' : ''}>CUDA (force GPU)</option><option value="cpu" ${c.device === 'cpu' ? 'selected' : ''}>CPU</option></select>
        </div>
      </div>
      <div class="row">
        <div class="field"><label>Language</label><input type="text" id="sLang" value="${esc(c.language || 'auto')}" /><span class="hint">"auto" or a code like "en", "de".</span></div>
        <div class="field"><label>Typing speed (wpm) for "time saved"</label><input type="number" id="sWpm" value="${esc(c.typing_wpm || 40)}" /></div>
      </div>
      <div class="switch-row"><div><label>Start on login</label></div><label class="switch"><input type="checkbox" id="sAuto" ${c.autostart ? 'checked' : ''}><span class="slider"></span></label></div>
      <div class="switch-row"><div><label>Sound cues</label></div><label class="switch"><input type="checkbox" id="sSounds" ${c.play_sounds ? 'checked' : ''}><span class="slider"></span></label></div>
      <div class="btn-row"><button class="btn" id="saveSettings">Save settings</button></div>

      <div class="field" style="margin-top:18px"><label>OpenAI API key (optional)</label>
        <div class="row"><input type="password" id="kOpenai" placeholder="${STATE.keys.openai ? '•••••• saved' : 'sk-…'}" /><button class="btn ghost" id="saveOpenai">Save key</button></div>
        <span class="hint">Enables cloud transcription and OpenAI formatting.</span>
      </div>
      <div class="field"><label>Anthropic API key (optional)</label>
        <div class="row"><input type="password" id="kAnthropic" placeholder="${STATE.keys.anthropic ? '•••••• saved' : 'sk-ant-…'}" /><button class="btn ghost" id="saveAnthropic">Save key</button></div>
        <span class="hint">Enables Claude formatting profiles (Claude cannot transcribe audio).</span>
      </div>
      <div class="card-sub" style="margin-top:10px">Tommy's Whisper ${esc(STATE.version || '')}</div>
    </div>`;
  el.querySelector('#saveSettings').addEventListener('click', async () => {
    const patch = {
      hotkey: { key: el.querySelector('#sKey').value, mode: el.querySelector('#sMode').value },
      device: el.querySelector('#sDevice').value,
      language: el.querySelector('#sLang').value.trim() || 'auto',
      typing_wpm: parseInt(el.querySelector('#sWpm').value, 10) || 40,
      autostart: el.querySelector('#sAuto').checked,
      play_sounds: el.querySelector('#sSounds').checked,
      default_model: el.querySelector('#sModel').value,
    };
    await call('save_settings', patch);
    STATE = await call('get_state'); toast('Settings saved'); syncTopbar();
  });
  el.querySelector('#saveOpenai').addEventListener('click', async () => {
    const v = el.querySelector('#kOpenai').value.trim(); if (!v) return;
    await call('set_api_key', 'openai', v); STATE = await call('get_state'); toast('OpenAI key saved'); renderSettings();
  });
  el.querySelector('#saveAnthropic').addEventListener('click', async () => {
    const v = el.querySelector('#kAnthropic').value.trim(); if (!v) return;
    await call('set_api_key', 'anthropic', v); STATE = await call('get_state'); toast('Anthropic key saved'); renderSettings();
  });
}

function defaultModel(c) {
  return c.default_model || c.profiles?.[c.active_profile]?.stt_model || 'large-v3-turbo';
}

/* ---------- helpers ---------- */
function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, (m) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
}
let toastTimer = null;
function toast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg; t.classList.add('show');
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove('show'), 1800);
}

/* ---------- mock API (browser preview only) ---------- */
const MOCK = {
  get_state: () => ({
    version: 'v0.1.0 (preview)', status: 'idle',
    config: {
      theme: 'light', active_profile: 'Raw',
      hotkey: { key: 'f9', mode: 'toggle' }, device: 'auto', language: 'auto',
      autostart: true, play_sounds: true, typing_wpm: 40,
      dictionary: [{ from: 'navaigate', to: 'NavAIgate' }], snippets: [{ trigger: 'my email', expand: 'tommy@example.com' }],
      profiles: {
        Raw: { stt_engine: 'local', stt_model: 'large-v3-turbo', formatter: 'none', instructions: '', paste: true },
        Email: { stt_engine: 'local', stt_model: 'large-v3-turbo', formatter: 'anthropic', instructions: 'Rewrite as a clean email.', paste: true },
      },
    },
    stats: { time_saved_label: '2h 8m', wpm: 143, wpm_multiple: 3.6, streak_days: 1, total_words: 1840, total_clips: 12 },
    history: [
      { id: '1', preview: 'And obviously, just keep in mind everything we make…', profile: 'Raw', engine: 'local', model: 'large-v3-turbo', time: '12:03', day: 'Today', date: 'Jun 24, 2026' },
      { id: '2', preview: "Once you're done, just upload it to GitHub please…", profile: 'Raw', engine: 'local', model: 'large-v3-turbo', time: '11:56', day: 'Today', date: '' },
      { id: '3', preview: 'And I want both push and toggle to be switchable.', profile: 'Raw', engine: 'local', model: 'large-v3-turbo', time: '11:56', day: 'Today', date: '' },
    ],
    model_choices: ['large-v3-turbo', 'distil-large-v3', 'small.en', 'medium', 'large-v3', 'base', 'tiny'],
    hotkey_keys: ['f9', 'f8', 'f10', 'ctrl_r', 'alt_r', 'scroll_lock', 'pause'],
    keys: { openai: false, anthropic: false },
  }),
  get_status: () => ({ status: 'idle' }),
  set_theme: () => null, toggle_recording: () => null, set_active_profile: () => null,
  set_mode: () => null, save_profile: () => null, delete_profile: () => null,
  save_dictionary: () => null, save_snippets: () => null, save_settings: () => null,
  set_api_key: () => null, retranscribe: () => null, delete_history: () => null, copy_history: () => null,
};
