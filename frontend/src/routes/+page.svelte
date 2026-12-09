<script lang="ts">
	import { tick } from 'svelte';
	import { translations } from '$lib/i18n';
	import type { LangCode } from '$lib/i18n';

	interface Citation {
		document: string;
		page?: number;
	}

	interface Message {
		id: string;
		role: 'user' | 'assistant';
		text: string;
		citations: Citation[];
		feedback?: 'up' | 'down';
		showDocChecker?: boolean;
	}

	const DOC_CHECK_PATTERNS = [
		/check.*doc/i, /doc.*check/i,
		/verify.*doc/i, /doc.*verif/i,
		/review.*doc/i, /doc.*review/i,
		/check.*paper/i, /paper.*check/i,
		/check.*file/i, /upload.*doc/i,
		/missing.*doc/i, /doc.*missing/i,
		/what.*doc/i, /which.*doc/i,
		/documents? (i |do i |should i )?need/i,
		/comprobar.*documento/i, /vérif.*document/i,
		/दस्तावेज़/i,
	];

	function wantsDocCheck(text: string): boolean {
		return DOC_CHECK_PATTERNS.some((p) => p.test(text));
	}

	const LANGUAGES = [
		{ code: 'en' as LangCode, label: 'English' },
		{ code: 'es' as LangCode, label: 'Español' },
		{ code: 'fr' as LangCode, label: 'Français' },
		{ code: 'hi' as LangCode, label: 'हिन्दी' }
	];

	let language = $state<LangCode>('en');
	const t = $derived(translations[language]);
	let messages = $state<Message[]>([]);
	let input = $state('');
	let loading = $state(false);
	let msgEnd = $state<HTMLElement | null>(null);

	function uid() {
		return Math.random().toString(36).slice(2);
	}

	async function send(question?: string) {
		const q = (question ?? input).trim();
		if (!q || loading) return;
		input = '';

		messages.push({ id: uid(), role: 'user', text: q, citations: [] });
		loading = true;
		await tick();
		msgEnd?.scrollIntoView({ behavior: 'smooth' });

		try {
			const res = await fetch('/api/chat', {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ question: q, language })
			});
			if (!res.ok) throw new Error(await res.text());
			const { answer, citations } = await res.json();
			messages.push({
				id: uid(),
				role: 'assistant',
				text: answer,
				citations: citations ?? [],
				showDocChecker: wantsDocCheck(q)
			});
		} catch (e: unknown) {
			const msg = e instanceof Error ? e.message : String(e);
			messages.push({ id: uid(), role: 'assistant', text: `Sorry, something went wrong: ${msg}`, citations: [] });
		} finally {
			loading = false;
			await tick();
			msgEnd?.scrollIntoView({ behavior: 'smooth' });
		}
	}

	function setFeedback(id: string, type: 'up' | 'down') {
		const msg = messages.find((m) => m.id === id);
		if (msg) msg.feedback = msg.feedback === type ? undefined : type;
	}

	function handleKey(e: KeyboardEvent) {
		if (e.key === 'Enter' && !e.shiftKey) {
			e.preventDefault();
			send();
		}
	}
</script>

<svelte:head>
	<title>Schengen Visa AI</title>
</svelte:head>

<div class="layout">
	<!-- Sidebar -->
	<aside class="sidebar">
		<div class="logo">
			<div class="eu-stars">★</div>
			<span>Schengen Visa<strong> AI</strong></span>
		</div>

		<div class="lang-select-wrap">
			<select bind:value={language} class="lang-select" aria-label="Response language">
				{#each LANGUAGES as l}
					<option value={l.code}>{l.label}</option>
				{/each}
			</select>
		</div>

		<nav class="topics">
			<p class="sidebar-label">{t.topics_label}</p>
			{#each t.topics as topic}
				<button class="chip" onclick={() => send(topic.q)}>{topic.label}</button>
			{/each}
		</nav>

		<a href="/review" class="doc-check-link">
			<span class="doc-check-icon">📋</span>
			<span>Check My Documents</span>
		</a>

		<div class="privacy-note">
			🔒 <strong>Your documents are never stored.</strong> Files are read in memory on our server, used only to generate your checklist review, and immediately discarded. No passport details, financial data, or personal information is saved anywhere.
		</div>

	</aside>

	<!-- Main chat -->
	<main class="chat-area">
		<header class="chat-header">
			<div>
				<h1>{t.header_title}</h1>
				<p>{t.header_subtitle}</p>
			</div>
			<div class="status-dot"><span class="dot"></span>{t.ai_active}</div>
		</header>

		<div class="messages">
			{#if messages.length === 0}
				<div class="welcome">
					<div class="welcome-icon">🛂</div>
					<h2>{t.welcome_heading}</h2>
					<p>{t.welcome_subtext}</p>
				</div>
			{/if}

			{#each messages as m (m.id)}
				<div class="msg {m.role}">
					<div class="bubble">{m.text}</div>
					{#if m.role === 'assistant'}
						{#if m.citations.length > 0}
							<div class="citations">
								{#each m.citations as c}
									<span class="cite">📄 {c.document}{c.page ? ` p.${c.page}` : ''}</span>
								{/each}
							</div>
						{/if}
						<div class="feedback-row">
							<button
								class="fb-btn {m.feedback === 'up' ? 'active-up' : ''}"
								onclick={() => setFeedback(m.id, 'up')}
								aria-label="Helpful"
							>👍</button>
							<button
								class="fb-btn {m.feedback === 'down' ? 'active-down' : ''}"
								onclick={() => setFeedback(m.id, 'down')}
								aria-label="Not helpful"
							>👎</button>
							{#if m.feedback}
								<span class="fb-thanks">{t.feedback_thanks}</span>
							{/if}
						</div>
						{#if m.showDocChecker}
							<a href="/review" class="doc-checker-card">
								<span class="doc-checker-icon">📋</span>
								<div class="doc-checker-text">
									<strong>Check your documents</strong>
									<span>Upload your PDFs — we'll verify them against the official checklist and flag any gaps.</span>
								</div>
								<span class="doc-checker-arrow">→</span>
							</a>
						{/if}
					{/if}
				</div>
			{/each}

			{#if loading}
				<div class="msg assistant">
					<div class="bubble typing"><span></span><span></span><span></span></div>
				</div>
			{/if}

			<div bind:this={msgEnd}></div>
		</div>

		<div class="input-area">
			<div class="suggestions">
				{#each t.suggestions as s}
					<button class="sugg-chip" onclick={() => send(s)}>{s}</button>
				{/each}
			</div>
			<div class="input-row">
				<textarea
					bind:value={input}
					onkeydown={handleKey}
					placeholder={t.input_placeholder}
					rows="1"
					disabled={loading}
				></textarea>
				<button class="send-btn" onclick={() => send()} disabled={loading || !input.trim()}>
					➤
				</button>
			</div>
			<p class="disclaimer">{t.disclaimer}</p>
		</div>
	</main>
</div>

<!-- Test runner FAB -->
<a
	href="/tests"
	class="test-fab"
	aria-label="Run tests"
>
	🧪
	<span class="fab-label">Run Tests</span>
</a>

<style>
	.layout {
		display: flex;
		height: 100vh;
		overflow: hidden;
	}

	/* Sidebar */
	.sidebar {
		width: 260px;
		min-width: 260px;
		background: var(--blue-900);
		color: #fff;
		display: flex;
		flex-direction: column;
		padding: 20px 16px;
		gap: 20px;
		overflow-y: auto;
	}
	.logo {
		display: flex;
		align-items: center;
		gap: 10px;
		font-size: 1.1rem;
		padding-bottom: 8px;
		border-bottom: 1px solid rgba(255, 255, 255, 0.15);
	}
	.eu-stars {
		font-size: 1.4rem;
		color: var(--gold);
	}
	.sidebar-label {
		font-size: 0.7rem;
		letter-spacing: 0.08em;
		text-transform: uppercase;
		opacity: 0.5;
		margin: 0 0 6px;
	}
	.chip {
		display: block;
		width: 100%;
		text-align: left;
		background: rgba(255, 255, 255, 0.08);
		border: 1px solid rgba(255, 255, 255, 0.12);
		color: #fff;
		border-radius: 8px;
		padding: 7px 10px;
		font-size: 0.82rem;
		margin-bottom: 5px;
		cursor: pointer;
		transition: background 0.15s;
	}
	.chip:hover {
		background: rgba(255, 255, 255, 0.18);
	}
	.doc-check-link {
		display: flex;
		align-items: center;
		gap: 8px;
		margin-top: 16px;
		padding: 10px 12px;
		background: rgba(255, 184, 0, 0.12);
		border: 1px solid rgba(255, 184, 0, 0.35);
		border-radius: 8px;
		color: #FFB800;
		text-decoration: none;
		font-size: 0.85rem;
		font-weight: 600;
		transition: background 0.15s;
	}
	.doc-check-link:hover { background: rgba(255, 184, 0, 0.22); }
	.doc-check-icon { font-size: 16px; }
	.privacy-note {
		margin-top: 12px;
		padding: 10px 12px;
		background: rgba(255, 255, 255, 0.06);
		border: 1px solid rgba(255, 255, 255, 0.12);
		border-radius: 8px;
		font-size: 0.72rem;
		line-height: 1.55;
		color: rgba(255, 255, 255, 0.65);
	}
	.privacy-note strong { color: rgba(255, 255, 255, 0.85); }
	.lang-select-wrap {
		position: relative;
	}
	.lang-select {
		width: 100%;
		background: rgba(255, 255, 255, 0.08);
		border: 1px solid rgba(255, 255, 255, 0.2);
		color: #fff;
		border-radius: 8px;
		padding: 7px 10px;
		font-size: 0.82rem;
		font-family: inherit;
		cursor: pointer;
		appearance: none;
		background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='8' viewBox='0 0 12 8'%3E%3Cpath d='M1 1l5 5 5-5' stroke='%23FFB800' stroke-width='1.5' fill='none' stroke-linecap='round'/%3E%3C/svg%3E");
		background-repeat: no-repeat;
		background-position: right 10px center;
		padding-right: 28px;
	}
	.lang-select:focus {
		outline: none;
		border-color: var(--gold);
	}
	.lang-select option {
		background: var(--blue-900);
		color: #fff;
	}

	.topics {
		display: flex;
		flex-direction: column;
	}
	/* Chat */
	.chat-area {
		flex: 1;
		display: flex;
		flex-direction: column;
		overflow: hidden;
		background: var(--bg-chat);
	}
	.chat-header {
		background: var(--surface);
		border-bottom: 1px solid var(--border);
		padding: 14px 24px;
		display: flex;
		align-items: center;
		justify-content: space-between;
	}
	.chat-header h1 {
		margin: 0;
		font-size: 1.1rem;
		font-family: 'Plus Jakarta Sans', sans-serif;
	}
	.chat-header p {
		margin: 2px 0 0;
		font-size: 0.78rem;
		color: var(--muted);
	}
	.status-dot {
		display: flex;
		align-items: center;
		gap: 6px;
		font-size: 0.78rem;
		color: #059669;
	}
	.dot {
		width: 8px;
		height: 8px;
		background: #059669;
		border-radius: 50%;
	}

	.messages {
		flex: 1;
		overflow-y: auto;
		padding: 20px 24px;
		display: flex;
		flex-direction: column;
		gap: 16px;
	}

	.welcome {
		text-align: center;
		margin: auto;
		max-width: 420px;
	}
	.welcome-icon {
		font-size: 3rem;
		margin-bottom: 12px;
	}
	.welcome h2 {
		font-family: 'Plus Jakarta Sans', sans-serif;
		color: var(--blue-900);
		margin: 0 0 8px;
	}
	.welcome p {
		color: var(--muted);
		font-size: 0.88rem;
	}

	.msg {
		display: flex;
		flex-direction: column;
		max-width: 72%;
	}
	.msg.user {
		align-self: flex-end;
		align-items: flex-end;
	}
	.msg.assistant {
		align-self: flex-start;
	}
	.bubble {
		padding: 12px 16px;
		border-radius: 16px;
		font-size: 0.9rem;
		line-height: 1.55;
		white-space: pre-wrap;
	}
	.msg.user .bubble {
		background: var(--blue-900);
		color: #fff;
		border-bottom-right-radius: 4px;
	}
	.msg.assistant .bubble {
		background: var(--surface);
		border: 1px solid var(--border);
		border-bottom-left-radius: 4px;
	}

	.citations {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
		margin-top: 6px;
	}
	.cite {
		font-size: 0.72rem;
		background: var(--blue-100);
		color: var(--blue-900);
		border-radius: 4px;
		padding: 2px 7px;
	}

	.feedback-row {
		display: flex;
		align-items: center;
		gap: 6px;
		margin-top: 6px;
	}
	.fb-btn {
		background: none;
		border: 1px solid var(--border);
		border-radius: 6px;
		padding: 2px 8px;
		font-size: 0.82rem;
		cursor: pointer;
		transition: background 0.15s;
	}
	.fb-btn:hover {
		background: var(--border);
	}
	.fb-btn.active-up {
		background: #d1fae5;
		border-color: #059669;
	}
	.fb-btn.active-down {
		background: #fee2e2;
		border-color: #dc2626;
	}
	.fb-thanks {
		font-size: 0.75rem;
		color: var(--muted);
	}

	/* Document checker prompt card */
	.doc-checker-card {
		display: flex;
		align-items: center;
		gap: 12px;
		margin-top: 10px;
		padding: 12px 14px;
		background: #F0F5FF;
		border: 1px solid #BDD0FF;
		border-radius: 10px;
		text-decoration: none;
		color: inherit;
		transition: background 0.15s;
	}
	.doc-checker-card:hover { background: #E2ECFF; }
	.doc-checker-icon { font-size: 22px; flex-shrink: 0; }
	.doc-checker-text {
		flex: 1;
		display: flex;
		flex-direction: column;
		gap: 2px;
	}
	.doc-checker-text strong { font-size: 0.85rem; color: #003F8A; }
	.doc-checker-text span { font-size: 0.78rem; color: #4A6FA8; line-height: 1.4; }
	.doc-checker-arrow { color: #003F8A; font-size: 1rem; flex-shrink: 0; }

	/* Typing */
	.typing {
		display: flex;
		align-items: center;
		gap: 5px;
		padding: 14px 18px !important;
	}
	.typing span {
		width: 7px;
		height: 7px;
		background: var(--muted);
		border-radius: 50%;
		animation: bounce 0.9s infinite;
	}
	.typing span:nth-child(2) {
		animation-delay: 0.15s;
	}
	.typing span:nth-child(3) {
		animation-delay: 0.3s;
	}
	@keyframes bounce {
		0%,
		80%,
		100% {
			transform: scale(0.8);
			opacity: 0.4;
		}
		40% {
			transform: scale(1.1);
			opacity: 1;
		}
	}

	/* Input */
	.input-area {
		background: var(--surface);
		border-top: 1px solid var(--border);
		padding: 12px 24px 16px;
	}
	.suggestions {
		display: flex;
		gap: 8px;
		margin-bottom: 10px;
		flex-wrap: wrap;
	}
	.sugg-chip {
		background: var(--blue-100);
		color: var(--blue-900);
		border: none;
		border-radius: 20px;
		padding: 5px 12px;
		font-size: 0.78rem;
		cursor: pointer;
		transition: background 0.15s;
	}
	.sugg-chip:hover {
		background: #c7deff;
	}
	.input-row {
		display: flex;
		gap: 8px;
	}
	textarea {
		flex: 1;
		border: 1.5px solid var(--border);
		border-radius: 10px;
		padding: 10px 14px;
		font-size: 0.9rem;
		resize: none;
		outline: none;
		font-family: inherit;
		line-height: 1.4;
		transition: border-color 0.15s;
	}
	textarea:focus {
		border-color: var(--blue-700);
	}
	.send-btn {
		background: var(--blue-900);
		color: #fff;
		border: none;
		border-radius: 10px;
		width: 44px;
		font-size: 1.1rem;
		cursor: pointer;
		transition: background 0.15s;
	}
	.send-btn:hover:not(:disabled) {
		background: var(--blue-700);
	}
	.send-btn:disabled {
		opacity: 0.4;
		cursor: default;
	}
	.disclaimer {
		font-size: 0.7rem;
		color: var(--muted);
		margin: 8px 0 0;
		text-align: center;
	}

	/* Test runner FAB */
	.test-fab {
		position: fixed;
		bottom: 130px;
		right: 24px;
		z-index: 999;
		display: flex;
		align-items: center;
		gap: 8px;
		background: var(--blue-900);
		color: #fff;
		border: 2px solid var(--gold);
		border-radius: 999px;
		padding: 10px 14px;
		font-size: 1.1rem;
		text-decoration: none;
		box-shadow: 0 4px 14px rgba(0, 63, 138, 0.35);
		transition: background 0.15s, box-shadow 0.15s;
		overflow: hidden;
		max-width: 48px;
	}
	.test-fab:hover {
		background: var(--blue-700);
		box-shadow: 0 6px 20px rgba(0, 63, 138, 0.45);
		max-width: 160px;
		text-decoration: none;
	}
	.fab-label {
		font-size: 0.8rem;
		font-weight: 600;
		white-space: nowrap;
		opacity: 0;
		max-width: 0;
		overflow: hidden;
		transition: opacity 0.2s, max-width 0.2s;
	}
	.test-fab:hover .fab-label {
		opacity: 1;
		max-width: 120px;
	}
</style>
