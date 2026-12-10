<script lang="ts">
	import { untrack } from 'svelte';
	import type { PageData } from './$types';

	interface TestCase {
		id: string;
		prompt: string;
		prompts?: Record<string, string>;
		suite?: string;
		expect?: boolean;
	}

	interface TestResult {
		id: string;
		status: 'idle' | 'running' | 'pass' | 'fail';
		prompt?: string;
		response?: string;
		keyword_check?: boolean | null;
		unsafe_content?: boolean;
		missing_keywords?: string[];
		activity: string[];
	}

	const SUITE_TABS = [
		{ id: 'faq',    label: 'FAQ',             icon: '💬', tag: 'AI calls',    tagBg: '#EFF6FF', tagColor: '#1D4ED8' },
		{ id: 'retry',  label: 'Retry Logic',      icon: '🔄', tag: 'unit · fast', tagBg: '#F0FDF4', tagColor: '#15803D' },
		{ id: 'intent', label: 'Intent Detection', icon: '🎯', tag: 'unit · fast', tagBg: '#F0FDF4', tagColor: '#15803D' },
		{ id: 'review', label: 'Doc Review',       icon: '📋', tag: 'API calls',   tagBg: '#FAF5FF', tagColor: '#7C3AED' },
	] as const;

	const LANG_TABS = [
		{ code: 'en', label: 'English',   flag: '🇬🇧' },
		{ code: 'es', label: 'Español',   flag: '🇪🇸' },
		{ code: 'fr', label: 'Français',  flag: '🇫🇷' },
		{ code: 'hi', label: 'हिन्दी',   flag: '🇮🇳' }
	];

	const SUITE_DESC: Record<string, string> = {
		faq:    'Sends real questions to the AI and checks the response with keyword matching.',
		retry:  'Mocks the Anthropic client to verify retry behaviour — no API calls, runs in under a second.',
		intent: 'Runs regex patterns against sample phrases to verify intent detection — no server needed.',
		review: 'Calls the real document review pipeline with checklist.pdf — makes Anthropic API calls, may take 2–3 min.',
	};

	let { data }: { data: PageData } = $props();

	const allCases = untrack(() => ({
		faq:    (data.faqCases    ?? []) as TestCase[],
		retry:  (data.retryCases  ?? []) as TestCase[],
		intent: (data.intentCases ?? []) as TestCase[],
		review: (data.reviewCases ?? []) as TestCase[],
	}));

	let selectedSuite = $state('faq');
	let selectedLang  = $state('en');

	const cases = $derived(allCases[selectedSuite as keyof typeof allCases] ?? []);

	function emptyResults(): Record<string, TestResult> {
		return Object.fromEntries(
			cases.map((c) => [c.id, { id: c.id, prompt: c.prompt, status: 'idle', activity: [] }])
		);
	}

	let results  = $state<Record<string, TestResult>>(emptyResults());
	let running  = $state(false);
	let done     = $state(false);
	let expanded = $state<Record<string, boolean>>({});
	let startTime  = $state<number | null>(null);
	let elapsedMs  = $state<number | null>(null);
	let ticker: ReturnType<typeof setInterval> | null = null;
	let currentEs: EventSource | null = null;

	// Reset results only when the suite switches (not when running flips to false)
	$effect(() => {
		void cases; // only trigger is cases changing (suite switch is disabled while running)
		untrack(() => {
			results  = emptyResults();
			done     = false;
			expanded = {};
			elapsedMs = null;
		});
	});

	function switchSuite(id: string) {
		if (running) return;
		selectedSuite = id;
	}

	function switchLang(code: string) {
		if (running) return;
		selectedLang = code;
		results  = emptyResults();
		done     = false;
		expanded = {};
		elapsedMs = null;
	}

	const passed = $derived(Object.values(results).filter((r) => r.status === 'pass').length);
	const failed = $derived(Object.values(results).filter((r) => r.status === 'fail').length);
	const ran    = $derived(Object.values(results).filter((r) => r.status === 'pass' || r.status === 'fail').length);
	const total  = $derived(cases.length);

	function formatTime(ms: number): string {
		if (ms < 1000) return `${ms}ms`;
		return `${(ms / 1000).toFixed(1)}s`;
	}

	function toggle(id: string) { expanded[id] = !expanded[id]; }

	function stopRun() {
		if (currentEs) { currentEs.close(); currentEs = null; }
		if (ticker) { clearInterval(ticker); ticker = null; }
		elapsedMs = startTime !== null ? Date.now() - startTime : elapsedMs;
		for (const r of Object.values(results)) {
			if (r.status === 'running') { r.status = 'idle'; r.activity = []; }
		}
		expanded = {};
		running = false;
	}

	function getSseUrl(): string {
		if (selectedSuite === 'faq')    return `/api/tests/run?language=${selectedLang}`;
		if (selectedSuite === 'review') return '/api/tests/run-review';
		return `/api/tests/run-unit?suite=${selectedSuite}`;
	}

	function getRunningActivity(): string[] {
		if (selectedSuite === 'faq')    return ['Sending question to AI…'];
		if (selectedSuite === 'retry')  return ['Running mocked retry test…'];
		if (selectedSuite === 'intent') return ['Checking regex patterns…'];
		return ['Calling review API with checklist.pdf…'];
	}

	function buildActivity(data: Record<string, unknown>): string[] {
		const steps: string[] = [];
		const response = data.response as string | undefined;
		if (response) steps.push(response.length > 120 ? response.slice(0, 120) + '…' : response);
		if (data.keyword_check === true)  steps.push('✅ Keyword check passed');
		if (data.keyword_check === false) {
			const missing = (data.missing_keywords as string[] | undefined) ?? [];
			steps.push(`❌ Keyword check failed — missing: ${missing.join(', ')}`);
		}
		if (data.unsafe_content === true) steps.push('❌ Unsafe content detected');
		return steps;
	}

	async function runAll() {
		if (running) return;
		running  = true;
		done     = false;
		elapsedMs = null;
		results  = emptyResults();
		expanded = {};
		startTime = Date.now();
		ticker = setInterval(() => { elapsedMs = Date.now() - startTime!; }, 100);

		const es = new EventSource(getSseUrl());
		currentEs = es;

		es.onmessage = (e) => {
			try {
				const data = JSON.parse(e.data);
				if (data.status === 'running') {
					const r = results[data.id];
					if (r) { r.status = 'running'; r.activity = getRunningActivity(); expanded[data.id] = true; }
				} else if (data.status === 'pass' || data.status === 'fail') {
					const r = results[data.id];
					if (r) {
						r.status = data.status;
						r.response = data.response;
						r.keyword_check = data.keyword_check;
						r.unsafe_content = data.unsafe_content;
						r.missing_keywords = data.missing_keywords ?? [];
						r.activity = buildActivity(data);
						if (data.status === 'pass') setTimeout(() => { expanded[data.id] = false; }, 800);
					}
				} else if (data.status === 'done') {
					es.close(); currentEs = null;
					if (ticker) { clearInterval(ticker); ticker = null; }
					elapsedMs = Date.now() - (startTime ?? Date.now());
					running = false; done = true;
				}
			} catch { /* ignore parse errors */ }
		};

		es.onerror = () => {
			es.close(); currentEs = null;
			if (ticker) { clearInterval(ticker); ticker = null; }
			elapsedMs = Date.now() - (startTime ?? Date.now());
			running = false;
		};
	}

	function copyResults() {
		const lines = cases.map((c) => {
			const r = results[c.id];
			const icon = r?.status === 'pass' ? '✅' : r?.status === 'fail' ? '❌' : '⏳';
			return `${icon} ${c.id}`;
		});
		const summary = `Test Results [${selectedSuite}] — ${passed}/${total} passed\n\n${lines.join('\n')}`;
		navigator.clipboard.writeText(summary);
	}
</script>

<svelte:head><title>Test Runner — Visa AI</title></svelte:head>

<div class="page">
	<header class="top-bar">
		<a href="/" class="back">← Chat</a>
		<span class="title">Test Runner</span>
		<span class="badge">{total} cases</span>
	</header>

	<div class="content">
		<!-- Suite tabs -->
		<div class="suite-tabs">
			{#each SUITE_TABS as tab}
				<button
					class="suite-tab"
					class:active={selectedSuite === tab.id}
					onclick={() => switchSuite(tab.id)}
					disabled={running}
				>
					<span class="suite-icon">{tab.icon}</span>
					<span class="suite-label">{tab.label}</span>
					<span class="suite-tag" style="background:{tab.tagBg};color:{tab.tagColor}">{tab.tag}</span>
				</button>
			{/each}
		</div>

		<!-- Suite description -->
		<p class="suite-desc">{SUITE_DESC[selectedSuite]}</p>

		<!-- Language tabs (FAQ only) -->
		{#if selectedSuite === 'faq'}
			<div class="lang-tabs">
				{#each LANG_TABS as tab}
					<button
						class="lang-tab"
						class:active={selectedLang === tab.code}
						onclick={() => switchLang(tab.code)}
						disabled={running}
					>
						<span class="tab-flag">{tab.flag}</span>
						{tab.label}
					</button>
				{/each}
			</div>
		{/if}

		<!-- Controls -->
		<div class="controls">
			<button class="run-btn" onclick={runAll} disabled={running}>
				▶ Run All Tests
			</button>
			{#if running}
				<button class="stop-btn" onclick={stopRun}>⏹ Stop</button>
			{/if}
			{#if done}
				<button class="copy-btn" onclick={copyResults}>Copy Results</button>
			{/if}
		</div>

		<!-- Stats bar -->
		{#if running || done}
			<div class="stats-bar">
				<div class="stat">
					<span class="stat-value passed-val">{passed}</span>
					<span class="stat-label">Passed</span>
				</div>
				<div class="stat-divider"></div>
				<div class="stat">
					<span class="stat-value failed-val">{failed}</span>
					<span class="stat-label">Failed</span>
				</div>
				<div class="stat-divider"></div>
				<div class="stat">
					<span class="stat-value">{ran}/{total}</span>
					<span class="stat-label">Run</span>
				</div>
				<div class="stat-divider"></div>
				<div class="stat">
					<span class="stat-value time-val">{elapsedMs !== null ? formatTime(elapsedMs) : '—'}</span>
					<span class="stat-label">Time</span>
				</div>
			</div>
		{/if}

		<!-- Progress bar -->
		{#if running || done}
			<div class="progress-bar">
				<div
					class="progress-fill"
					style="width: {total ? ((passed + failed) / total) * 100 : 0}%"
					class:all-pass={done && failed === 0}
				></div>
			</div>
		{/if}

		<!-- Test cards -->
		<div class="cards">
			{#each cases as c (c.id)}
				{@const r = results[c.id]}
				<div class="card" class:pass={r?.status === 'pass'} class:fail={r?.status === 'fail'} class:running={r?.status === 'running'}>
					<button class="card-header" onclick={() => toggle(c.id)}>
						<span class="status-icon">
							{#if r?.status === 'pass'}✅
							{:else if r?.status === 'fail'}❌
							{:else if r?.status === 'running'}<span class="spinner"></span>
							{:else}○{/if}
						</span>
						<span class="case-id">{c.id}</span>
						<span class="case-prompt">{c.prompts?.[selectedLang] ?? c.prompt}</span>
						{#if selectedSuite === 'intent' && c.expect !== undefined}
							<span class="expect-badge" class:expect-yes={c.expect} class:expect-no={!c.expect}>
								{c.expect ? 'trigger' : 'no trigger'}
							</span>
						{/if}
						<span class="chevron">{expanded[c.id] ? '▾' : '▸'}</span>
					</button>

					{#if expanded[c.id] && r}
						<div class="card-body">
							{#if r.activity.length > 0}
								<div class="activity">
									{#each r.activity as step}
										<div class="step">{step}</div>
									{/each}
								</div>
							{/if}
							{#if r.response && selectedSuite === 'faq'}
								<div class="response-preview">
									<strong>Response:</strong>
									<p>{r.response.slice(0, 300)}{r.response.length > 300 ? '…' : ''}</p>
								</div>
							{/if}
						</div>
					{/if}
				</div>
			{/each}
		</div>
	</div>
</div>

<style>
	.page {
		min-height: 100vh;
		background: var(--bg);
		display: flex;
		flex-direction: column;
	}

	.top-bar {
		background: var(--blue-900);
		color: #fff;
		padding: 14px 24px;
		display: flex;
		align-items: center;
		gap: 14px;
	}
	.back { color: var(--gold); font-size: 0.88rem; text-decoration: none; }
	.back:hover { text-decoration: underline; }
	.title { font-family: 'Plus Jakarta Sans', sans-serif; font-size: 1rem; flex: 1; }
	.badge {
		background: rgba(255,255,255,.12);
		border: 1px solid rgba(255,255,255,.2);
		border-radius: 20px;
		padding: 2px 12px;
		font-size: 0.78rem;
	}

	.content {
		padding: 24px;
		max-width: 760px;
		margin: 0 auto;
		width: 100%;
	}

	/* Suite tabs */
	.suite-tabs {
		display: flex;
		gap: 8px;
		margin-bottom: 12px;
		flex-wrap: wrap;
	}
	.suite-tab {
		display: flex;
		align-items: center;
		gap: 6px;
		padding: 8px 14px;
		border-radius: 10px;
		border: 1.5px solid var(--border);
		background: var(--surface);
		cursor: pointer;
		font-family: inherit;
		font-size: 0.85rem;
		font-weight: 500;
		color: var(--text);
		transition: all 0.15s;
	}
	.suite-tab:hover:not(:disabled) { border-color: var(--blue-700); }
	.suite-tab.active {
		background: var(--blue-900);
		border-color: var(--blue-900);
		color: #fff;
	}
	.suite-tab.active .suite-tag { background: rgba(255,255,255,0.15) !important; color: rgba(255,255,255,0.9) !important; }
	.suite-tab:disabled { opacity: 0.5; cursor: default; }
	.suite-icon { font-size: 1rem; }
	.suite-label { white-space: nowrap; }
	.suite-tag {
		font-size: 0.68rem;
		font-weight: 600;
		padding: 2px 7px;
		border-radius: 20px;
		white-space: nowrap;
	}

	/* Suite description */
	.suite-desc {
		font-size: 0.82rem;
		color: var(--muted);
		margin: 0 0 16px;
		line-height: 1.5;
	}

	/* Language tabs */
	.lang-tabs {
		display: flex;
		gap: 6px;
		margin-bottom: 20px;
		flex-wrap: wrap;
	}
	.lang-tab {
		display: flex;
		align-items: center;
		gap: 6px;
		padding: 7px 16px;
		border-radius: 20px;
		border: 1.5px solid var(--border);
		background: var(--surface);
		color: var(--muted);
		font-size: 0.85rem;
		font-family: inherit;
		cursor: pointer;
		transition: all 0.15s;
		font-weight: 500;
	}
	.lang-tab:hover:not(:disabled) { border-color: var(--blue-700); color: var(--blue-700); }
	.lang-tab.active { background: var(--blue-900); border-color: var(--blue-900); color: #fff; }
	.lang-tab:disabled { opacity: 0.5; cursor: default; }
	.tab-flag { font-size: 1rem; }

	.controls {
		display: flex;
		align-items: center;
		gap: 14px;
		margin-bottom: 16px;
		flex-wrap: wrap;
	}
	.run-btn {
		background: var(--blue-900);
		color: #fff;
		border: none;
		border-radius: 8px;
		padding: 10px 22px;
		font-size: 0.9rem;
		font-weight: 600;
		cursor: pointer;
		transition: background 0.15s;
	}
	.run-btn:hover:not(:disabled) { background: var(--blue-700); }
	.run-btn:disabled { opacity: 0.5; cursor: default; }

	.stop-btn {
		background: #dc2626;
		color: #fff;
		border: none;
		border-radius: 8px;
		padding: 10px 22px;
		font-size: 0.9rem;
		font-weight: 600;
		cursor: pointer;
	}
	.stop-btn:hover { background: #b91c1c; }

	.copy-btn {
		margin-left: auto;
		background: none;
		border: 1px solid var(--border);
		border-radius: 6px;
		padding: 6px 14px;
		font-size: 0.8rem;
		cursor: pointer;
		color: var(--muted);
	}
	.copy-btn:hover { background: var(--border); }

	/* Stats bar */
	.stats-bar {
		display: flex;
		align-items: center;
		background: var(--surface);
		border: 1px solid var(--border);
		border-radius: 10px;
		padding: 14px 24px;
		margin-bottom: 16px;
		gap: 0;
	}
	.stat { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 2px; }
	.stat-value {
		font-size: 1.5rem;
		font-weight: 700;
		font-family: 'Plus Jakarta Sans', sans-serif;
		color: var(--text);
		line-height: 1;
	}
	.stat-label { font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); margin-top: 2px; }
	.passed-val { color: #059669; }
	.failed-val { color: #dc2626; }
	.time-val   { color: var(--blue-700); }
	.stat-divider { width: 1px; height: 36px; background: var(--border); margin: 0 8px; }

	.progress-bar { height: 6px; background: var(--border); border-radius: 999px; margin-bottom: 20px; overflow: hidden; }
	.progress-fill { height: 100%; background: var(--blue-700); border-radius: 999px; transition: width 0.3s ease; }
	.progress-fill.all-pass { background: #059669; }

	.cards { display: flex; flex-direction: column; gap: 8px; }

	.card {
		background: var(--surface);
		border: 1px solid var(--border);
		border-radius: 10px;
		overflow: hidden;
		transition: border-color 0.15s;
	}
	.card.pass    { border-color: #6ee7b7; }
	.card.fail    { border-color: #fca5a5; }
	.card.running { border-color: var(--blue-700); }

	.card-header {
		width: 100%;
		display: flex;
		align-items: center;
		gap: 10px;
		padding: 11px 14px;
		background: none;
		border: none;
		cursor: pointer;
		text-align: left;
		transition: background 0.1s;
	}
	.card-header:hover { background: var(--bg); }

	.status-icon { font-size: 1rem; min-width: 20px; }
	.case-id {
		font-size: 0.75rem;
		font-weight: 600;
		color: var(--muted);
		white-space: nowrap;
		min-width: 160px;
	}
	.case-prompt { flex: 1; font-size: 0.85rem; color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.chevron { font-size: 0.75rem; color: var(--muted); }

	/* Intent expect badge */
	.expect-badge {
		font-size: 0.68rem;
		font-weight: 600;
		padding: 2px 8px;
		border-radius: 20px;
		white-space: nowrap;
		flex-shrink: 0;
	}
	.expect-yes { background: #DCFCE7; color: #15803D; }
	.expect-no  { background: #FEF9C3; color: #A16207; }

	.card-body {
		border-top: 1px solid var(--border);
		padding: 12px 14px;
		display: flex;
		flex-direction: column;
		gap: 10px;
	}

	.activity { display: flex; flex-direction: column; gap: 4px; }
	.step { font-size: 0.8rem; color: var(--muted); padding-left: 12px; border-left: 2px solid var(--border); }

	.response-preview p { margin: 4px 0 0; font-size: 0.82rem; color: var(--text); line-height: 1.5; }
	.response-preview strong { font-size: 0.75rem; color: var(--muted); }

	.spinner {
		display: inline-block;
		width: 14px; height: 14px;
		border: 2px solid var(--border);
		border-top-color: var(--blue-700);
		border-radius: 50%;
		animation: spin 0.7s linear infinite;
	}
	@keyframes spin { to { transform: rotate(360deg); } }
</style>
