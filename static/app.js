/* ── Topics ──────────────────────────────────────────────── */
const TOPICS = [
  { icon: '📋', label: 'Required Documents',    q: 'What documents do I need to apply for a Schengen visa?' },
  { icon: '📅', label: '90 / 180 Day Rule',      q: 'How does the 90-day in 180-day rule work for Schengen visas?' },
  { icon: '💰', label: 'Financial Requirements', q: 'How much money do I need to prove for a Schengen visa?' },
  { icon: '🏥', label: 'Travel Insurance',       q: 'What travel insurance is required for a Schengen visa?' },
  { icon: '🏛️', label: 'Which Embassy to Apply', q: 'Which embassy or consulate should I apply to for a Schengen visa?' },
  { icon: '💳', label: 'Visa Fees & Waivers',    q: 'How much does a Schengen visa cost and who is exempt from the fee?' },
  { icon: '⏱️', label: 'Processing Time',        q: 'How long does Schengen visa processing take?' },
];

const SUGGESTIONS = [
  'What is the minimum travel insurance coverage?',
  'Can I extend my Schengen visa?',
  'Which country should I apply to?',
];

/* ── State ───────────────────────────────────────────────── */
let activeTopic = -1;
let thinkingId = 0;

/* ── DOM refs ────────────────────────────────────────────── */
const messagesEl    = () => document.getElementById('messages');
const inputEl       = () => document.getElementById('question-input');
const topicsEl      = () => document.getElementById('topics');
const suggestionsEl = () => document.getElementById('suggestions');
const docListEl     = () => document.getElementById('doc-list');

/* ── Init ────────────────────────────────────────────────── */
document.addEventListener('DOMContentLoaded', async () => {
  renderTopics();
  renderSuggestions();
  addWelcomeMessage();
  await loadDocuments();

  inputEl().addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(); }
  });

  // Handle initial question from URL
  const params = new URLSearchParams(window.location.search);
  const initQ = params.get('q');
  if (initQ) {
    inputEl().value = initQ;
    // Small delay so welcome message renders first
    setTimeout(sendMessage, 200);
  }
});

/* ── Topics sidebar ─────────────────────────────────────── */
function renderTopics() {
  topicsEl().innerHTML = TOPICS.map((t, i) => `
    <button class="topic-btn${activeTopic === i ? ' active' : ''}" onclick="selectTopic(${i})" aria-label="Ask about ${t.label}">
      <span class="topic-icon" aria-hidden="true">${t.icon}</span>
      <span class="topic-label">${esc(t.label)}</span>
    </button>
  `).join('');
}

function selectTopic(i) {
  activeTopic = i;
  renderTopics();
  inputEl().value = TOPICS[i].q;
  inputEl().focus();
}

/* ── Suggestions bar ─────────────────────────────────────── */
function renderSuggestions() {
  suggestionsEl().innerHTML = SUGGESTIONS.map(s => `
    <button class="sug-chip" onclick="useSuggestion('${esc(s)}')">${esc(s)}</button>
  `).join('');
}

function useSuggestion(text) {
  inputEl().value = text;
  inputEl().focus();
}

/* ── Chat ────────────────────────────────────────────────── */
function clearChat() {
  messagesEl().innerHTML = '';
  activeTopic = -1;
  renderTopics();
  addWelcomeMessage();
  history.replaceState({}, '', '/chat');
}

function addWelcomeMessage() {
  const html = `
    <p>Hello! I'm the <strong>Schengen Visa AI Assistant</strong>. Ask me anything about applying for a Schengen visa — I'll answer using official EU documentation and your uploaded documents.</p>
    <p style="margin:0">Try asking about <strong>required documents</strong>, the <strong>90/180-day rule</strong>, <strong>travel insurance minimums</strong>, or <strong>which embassy to apply at</strong>.</p>
  `;
  appendAiMessage(html, false);
}

async function sendMessage() {
  const question = inputEl().value.trim();
  if (!question) return;

  inputEl().value = '';
  activeTopic = -1;
  renderTopics();

  appendUserMessage(question);

  const tid = startThinking();

  try {
    const res = await fetch('/api/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question }),
    });

    const data = await res.json();
    stopThinking(tid);

    if (res.ok) {
      appendAiMessage(md(data.answer), true);
    } else {
      appendError(data.detail || 'An error occurred. Please try again.');
    }
  } catch {
    stopThinking(tid);
    appendError('Connection error. Is the server running?');
  }
}

/* ── Message renderers ───────────────────────────────────── */
function appendUserMessage(text) {
  const div = document.createElement('div');
  div.className = 'msg msg-user';
  div.innerHTML = `
    <div class="bubble-user">${esc(text)}</div>
    <div class="user-av" aria-hidden="true">
      <svg width="18" height="18" viewBox="0 0 18 18" fill="none"><circle cx="9" cy="6" r="3.5" stroke="#64748B" stroke-width="1.3"/><path d="M2.5 15.5c0-3.6 2.9-6.5 6.5-6.5s6.5 2.9 6.5 6.5" stroke="#64748B" stroke-width="1.3" stroke-linecap="round"/></svg>
    </div>
  `;
  messagesEl().appendChild(div);
  scroll();
}

function appendAiMessage(innerHtml, withSource) {
  const id = `msg-${Date.now()}`;
  const div = document.createElement('div');
  div.className = 'msg';
  div.innerHTML = `
    ${aiAvatar()}
    <div class="bubble-ai">
      ${innerHtml}
      ${withSource ? `<div class="source-badge">
        <svg width="14" height="14" viewBox="0 0 14 14" fill="none" aria-hidden="true"><circle cx="7" cy="7" r="6" stroke="#0056B3" stroke-width="1.2"/><path d="M7 5v3.5" stroke="#0056B3" stroke-width="1.2" stroke-linecap="round"/><circle cx="7" cy="10.5" r="0.5" fill="#0056B3"/></svg>
        Source: European Commission &#183; home-affairs.ec.europa.eu
      </div>` : ''}
      ${withSource ? `<div class="feedback-row" id="${id}-fb">
        <span class="feedback-label">Was this helpful?</span>
        <button class="feedback-btn" id="${id}-up" onclick="giveFeedback('${id}','up')" aria-label="Thumbs up">
          👍 <span class="fb-count" id="${id}-up-c">0</span>
        </button>
        <button class="feedback-btn" id="${id}-dn" onclick="giveFeedback('${id}','down')" aria-label="Thumbs down">
          👎 <span class="fb-count" id="${id}-dn-c">0</span>
        </button>
        <span class="feedback-thanks" id="${id}-ty">Thanks for your feedback!</span>
      </div>` : ''}
    </div>
  `;
  messagesEl().appendChild(div);
  scroll();
}

function appendError(msg) {
  const div = document.createElement('div');
  div.className = 'msg';
  div.innerHTML = `<div class="bubble-error">&#9888; ${esc(msg)}</div>`;
  messagesEl().appendChild(div);
  scroll();
}

function startThinking() {
  const id = `think-${++thinkingId}`;
  const div = document.createElement('div');
  div.id = id;
  div.className = 'msg';
  div.innerHTML = `
    ${aiAvatar()}
    <div class="bubble-ai" style="padding:16px 20px">
      <div class="dots"><span class="dot"></span><span class="dot"></span><span class="dot"></span></div>
    </div>
  `;
  messagesEl().appendChild(div);
  scroll();
  return id;
}

function stopThinking(id) {
  document.getElementById(id)?.remove();
}

function aiAvatar() {
  return `
    <div class="ai-av" aria-hidden="true">
      <svg width="20" height="20" viewBox="0 0 20 20">
        <circle cx="10" cy="2.8" r="1.2" fill="#FFB800"/>
        <circle cx="14.5" cy="5.5" r="1.2" fill="#FFB800"/>
        <circle cx="16.3" cy="10" r="1.2" fill="#FFB800"/>
        <circle cx="14.2" cy="14.6" r="1.2" fill="#FFB800"/>
        <circle cx="10" cy="17.2" r="1.2" fill="#FFB800"/>
        <circle cx="5.8" cy="14.6" r="1.2" fill="#FFB800"/>
        <circle cx="3.7" cy="10" r="1.2" fill="#FFB800"/>
        <circle cx="5.5" cy="5.5" r="1.2" fill="#FFB800"/>
      </svg>
    </div>
  `;
}

function scroll() {
  const el = messagesEl();
  el.scrollTop = el.scrollHeight;
}

/* ── Markdown renderer ───────────────────────────────────── */
function md(text) {
  // Bold
  text = text.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
  // Italic (but not * list markers)
  text = text.replace(/(?<!\*)\*(?!\s)(.*?)(?<!\s)\*(?!\*)/g, '<em>$1</em>');

  const lines  = text.split('\n');
  const result = [];
  let inUl     = false;
  let pBuf     = [];

  const flushP = () => {
    if (pBuf.length) { result.push(`<p>${pBuf.join(' ')}</p>`); pBuf = []; }
  };

  for (const raw of lines) {
    const t = raw.trim();
    if (t.startsWith('### ')) {
      flushP(); if (inUl) { result.push('</ul>'); inUl = false; }
      result.push(`<h3>${t.slice(4)}</h3>`);
    } else if (t.startsWith('## ')) {
      flushP(); if (inUl) { result.push('</ul>'); inUl = false; }
      result.push(`<h2>${t.slice(3)}</h2>`);
    } else if (t.startsWith('> ')) {
      flushP(); if (inUl) { result.push('</ul>'); inUl = false; }
      result.push(`<blockquote><p>${t.slice(2)}</p></blockquote>`);
    } else if (/^[-*]\s/.test(t)) {
      flushP();
      if (!inUl) { result.push('<ul>'); inUl = true; }
      result.push(`<li>${t.slice(2)}</li>`);
    } else if (t === '') {
      flushP(); if (inUl) { result.push('</ul>'); inUl = false; }
    } else {
      if (inUl) { result.push('</ul>'); inUl = false; }
      pBuf.push(t);
    }
  }
  flushP();
  if (inUl) result.push('</ul>');
  return result.join('\n');
}

async function loadDocuments() {
  try {
    const res  = await fetch('/api/documents');
    const data = await res.json();
    renderDocs(data.documents);
  } catch { /* ignore */ }
}

function renderDocs(docs) {
  const emptyEl = document.getElementById('doc-empty');
  if (!docs.length) {
    docListEl().innerHTML = '';
    if (emptyEl) emptyEl.style.display = '';
    return;
  }
  if (emptyEl) emptyEl.style.display = 'none';
  docListEl().innerHTML = docs.map(d => `
    <div class="doc-item">
      <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true" style="flex-shrink:0"><path d="M4 2h7l3 3v11H4V2z" stroke="#0056B3" stroke-width="1.3"/><path d="M11 2v3h3" stroke="#0056B3" stroke-width="1.3"/></svg>
      <div class="doc-info">
        <div class="doc-name" title="${esc(d.name)}">${esc(d.name)}</div>
        <div class="doc-meta">${d.pages} page${d.pages !== 1 ? 's' : ''} &#183; Indexed &#10003;</div>
      </div>
    </div>
  `).join('');
}

/* ── Feedback ────────────────────────────────────────────── */
const _feedback = {}; // id → 'up' | 'down'

function giveFeedback(id, type) {
  const prev = _feedback[id];
  const upBtn = document.getElementById(`${id}-up`);
  const dnBtn = document.getElementById(`${id}-dn`);
  const upCount = document.getElementById(`${id}-up-c`);
  const dnCount = document.getElementById(`${id}-dn-c`);
  const thanks  = document.getElementById(`${id}-ty`);

  // Toggle off if same button clicked again
  if (prev === type) {
    _feedback[id] = null;
    upBtn.classList.remove('selected-up');
    dnBtn.classList.remove('selected-down');
    if (type === 'up') upCount.textContent = Math.max(0, +upCount.textContent - 1);
    else dnCount.textContent = Math.max(0, +dnCount.textContent - 1);
    thanks.classList.remove('show');
    return;
  }

  // Undo previous vote
  if (prev === 'up') { upBtn.classList.remove('selected-up'); upCount.textContent = Math.max(0, +upCount.textContent - 1); }
  if (prev === 'down') { dnBtn.classList.remove('selected-down'); dnCount.textContent = Math.max(0, +dnCount.textContent - 1); }

  _feedback[id] = type;
  if (type === 'up') {
    upBtn.classList.add('selected-up');
    upCount.textContent = +upCount.textContent + 1;
  } else {
    dnBtn.classList.add('selected-down');
    dnCount.textContent = +dnCount.textContent + 1;
  }
  thanks.classList.add('show');
}

/* ── Helpers ─────────────────────────────────────────────── */
function esc(s) {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}
