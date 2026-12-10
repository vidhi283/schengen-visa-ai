<script lang="ts">
	import { marked } from 'marked';

	let files = $state<File[]>([]);
	let loading = $state(false);
	let loadingSlow = $state(false);
	let result = $state('');
	let zipB64 = $state('');
	let errorMsg = $state('');
	let dragOver = $state(false);

	let inputRef: HTMLInputElement;

	function handleFiles(newFiles: FileList | null) {
		if (!newFiles) return;
		const pdfs = Array.from(newFiles).filter((f) => f.type === 'application/pdf' || f.name.toLowerCase().endsWith('.pdf'));
		files = [...files, ...pdfs].filter(
			(f, i, arr) => arr.findIndex((x) => x.name === f.name) === i
		);
	}

	function removeFile(name: string) {
		files = files.filter((f) => f.name !== name);
	}

	function downloadZip() {
		if (!zipB64) return;
		const binary = atob(zipB64);
		const bytes = new Uint8Array(binary.length);
		for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
		const blob = new Blob([bytes], { type: 'application/zip' });
		const url = URL.createObjectURL(blob);
		const a = document.createElement('a');
		a.href = url;
		a.download = 'visa_documents_organised.zip';
		a.click();
		URL.revokeObjectURL(url);
	}

	async function checkDocuments() {
		if (files.length === 0) return;
		loading = true;
		loadingSlow = false;
		result = '';
		zipB64 = '';
		errorMsg = '';

		const fd = new FormData();
		for (const f of files) fd.append('files', f);

		// Show "taking longer than usual" after 15s
		const slowTimer = setTimeout(() => { loadingSlow = true; }, 15_000);

		// Abort after 120s to avoid hanging forever
		const controller = new AbortController();
		const hardTimeout = setTimeout(() => controller.abort(), 120_000);

		try {
			const res = await fetch('/api/review', {
				method: 'POST',
				body: fd,
				signal: controller.signal
			});
			if (!res.ok) {
				const text = await res.text();
				let detail = text;
				try { detail = JSON.parse(text).detail ?? text; } catch { /* keep raw */ }
				errorMsg = detail;
			} else {
				const data = await res.json();
				result = data.review ?? '';
				zipB64 = data.zip_b64 ?? '';
			}
		} catch (e) {
			if (e instanceof DOMException && e.name === 'AbortError') {
				errorMsg = 'Request timed out. Try uploading fewer or smaller documents.';
			} else {
				errorMsg = e instanceof Error ? e.message : 'Unknown error';
			}
		} finally {
			clearTimeout(slowTimer);
			clearTimeout(hardTimeout);
			loading = false;
			loadingSlow = false;
		}
	}

	function formatBytes(n: number) {
		if (n < 1024) return `${n} B`;
		if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
		return `${(n / 1024 / 1024).toFixed(1)} MB`;
	}
</script>

<svelte:head>
	<title>Document Checker — Schengen Visa AI</title>
	<link rel="preconnect" href="https://fonts.googleapis.com" />
	<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin="anonymous" />
	<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Plus+Jakarta+Sans:wght@600;700&display=swap" rel="stylesheet" />
</svelte:head>

<div class="page">
	<!-- Header -->
	<header class="header">
		<div class="header-inner">
			<a href="/" class="logo">
				<span class="logo-stars">★★★</span>
				<span class="logo-text">SchengenAI</span>
			</a>
			<a href="/" class="back-link">← Back to Q&amp;A</a>
		</div>
	</header>

	<main class="main">
		<div class="hero">
			<h1 class="hero-title">Document Checker</h1>
			<p class="hero-sub">Upload your visa application documents and we'll check them against the official Schengen checklist — catching missing items, date gaps, and coverage errors.</p>
		</div>

		<div class="privacy-notice">
			🔒 <strong>Your documents are never stored.</strong> Files are read in memory on our server, used only to generate your checklist review, and immediately discarded. No passport details, financial data, or personal information is saved anywhere.
		</div>

		<div class="card upload-card">
			<h2 class="card-title">Upload Your Documents</h2>
			<p class="card-hint">PDFs only · Multiple files supported</p>

			<!-- Drop zone -->
			<!-- svelte-ignore a11y_no_static_element_interactions -->
			<div
				class="dropzone"
				class:drag-over={dragOver}
				onclick={() => inputRef.click()}
				onkeydown={(e) => e.key === 'Enter' && inputRef.click()}
				ondragover={(e) => { e.preventDefault(); dragOver = true; }}
				ondragleave={() => { dragOver = false; }}
				ondrop={(e) => { e.preventDefault(); dragOver = false; handleFiles(e.dataTransfer?.files ?? null); }}
				role="button"
				tabindex="0"
			>
				<span class="dropzone-icon">📄</span>
				<p class="dropzone-label">Drag & drop PDFs here, or <span class="dropzone-link">click to browse</span></p>
				<p class="dropzone-hint">passport, hotel bookings, flight tickets, insurance, bank statements…</p>
				<input
					bind:this={inputRef}
					type="file"
					accept=".pdf,application/pdf"
					multiple
					class="hidden-input"
					onchange={(e) => handleFiles((e.target as HTMLInputElement).files)}
				/>
			</div>

			<!-- File list -->
			{#if files.length > 0}
				<ul class="file-list">
					{#each files as f (f.name)}
						<li class="file-item">
							<span class="file-icon">📋</span>
							<span class="file-name">{f.name}</span>
							<span class="file-size">{formatBytes(f.size)}</span>
							<button class="file-remove" onclick={() => removeFile(f.name)} aria-label="Remove {f.name}">✕</button>
						</li>
					{/each}
				</ul>

				<button
					class="check-btn"
					onclick={checkDocuments}
					disabled={loading}
				>
					{#if loading}
						<span class="spinner"></span>
						{loadingSlow ? 'Still working — large documents take up to 60s…' : 'Checking documents…'}
					{:else}
						🔍 Check My Documents
					{/if}
				</button>
			{/if}
		</div>

		<!-- Error -->
		{#if errorMsg}
			<div class="alert alert-error">
				<strong>Error:</strong> {errorMsg}
			</div>
		{/if}

		<!-- Results -->
		{#if result}
			<div class="card result-card">
				<div class="result-header">
					<h2 class="card-title">Review Results</h2>
					<div class="result-actions">
					{#if zipB64}
						<button class="download-btn" onclick={downloadZip}>
							⬇️ Download Organised ZIP
						</button>
					{/if}
					<button class="reset-btn" onclick={() => { result = ''; zipB64 = ''; files = []; errorMsg = ''; }}>Start Over</button>
				</div>
				</div>
				<div class="result-body">
					{@html marked(result)}
				</div>
			</div>
		{/if}
	</main>

	<footer class="footer">
		<p>⚠️ For guidance only. Always verify requirements with the official embassy or consulate before applying. Your uploaded documents are never stored or logged.</p>
	</footer>
</div>

<style>
	:global(*, *::before, *::after) { box-sizing: border-box; }
	:global(body) {
		margin: 0;
		font-family: 'Inter', system-ui, sans-serif;
		background: #FAFBFD;
		color: #0D1B2A;
	}

	.page { min-height: 100vh; display: flex; flex-direction: column; }

	/* Header */
	.header {
		background: #003F8A;
		padding: 0 24px;
		height: 56px;
		display: flex;
		align-items: center;
		position: sticky;
		top: 0;
		z-index: 100;
	}
	.header-inner {
		max-width: 800px;
		width: 100%;
		margin: 0 auto;
		display: flex;
		align-items: center;
		justify-content: space-between;
	}
	.logo { display: flex; align-items: center; gap: 8px; text-decoration: none; }
	.logo-stars { color: #FFB800; font-size: 14px; letter-spacing: 2px; }
	.logo-text { color: #fff; font-family: 'Plus Jakarta Sans', sans-serif; font-weight: 700; font-size: 16px; }
	.back-link { color: rgba(255,255,255,0.8); text-decoration: none; font-size: 14px; }
	.back-link:hover { color: #fff; }

	/* Main */
	.main { max-width: 800px; width: 100%; margin: 0 auto; padding: 32px 24px; flex: 1; }

	.hero { text-align: center; margin-bottom: 32px; }
	.hero-title {
		font-family: 'Plus Jakarta Sans', sans-serif;
		font-size: 32px;
		font-weight: 700;
		color: #003F8A;
		margin: 0 0 12px;
	}
	.hero-sub { color: #64748B; font-size: 16px; max-width: 560px; margin: 0 auto; line-height: 1.6; }

	/* Cards */
	.card {
		background: #fff;
		border: 1px solid #E2E8F0;
		border-radius: 12px;
		padding: 28px;
		margin-bottom: 24px;
	}
	.card-title {
		font-family: 'Plus Jakarta Sans', sans-serif;
		font-size: 18px;
		font-weight: 700;
		color: #003F8A;
		margin: 0 0 4px;
	}
	.card-hint { color: #94A3B8; font-size: 13px; margin: 0 0 20px; }

	/* Dropzone */
	.dropzone {
		border: 2px dashed #CBD5E1;
		border-radius: 10px;
		padding: 40px 24px;
		text-align: center;
		cursor: pointer;
		transition: border-color 0.15s, background 0.15s;
		user-select: none;
	}
	.dropzone:hover, .dropzone:focus { border-color: #003F8A; background: #F0F5FF; outline: none; }
	.dropzone.drag-over { border-color: #003F8A; background: #E8F0FF; }
	.dropzone-icon { font-size: 32px; display: block; margin-bottom: 12px; }
	.dropzone-label { margin: 0 0 6px; font-size: 15px; color: #0D1B2A; }
	.dropzone-link { color: #003F8A; font-weight: 600; }
	.dropzone-hint { margin: 0; font-size: 13px; color: #94A3B8; }
	.hidden-input { display: none; }

	/* File list */
	.file-list { list-style: none; margin: 20px 0 0; padding: 0; display: flex; flex-direction: column; gap: 8px; }
	.file-item {
		display: flex;
		align-items: center;
		gap: 10px;
		padding: 10px 14px;
		background: #F8FAFC;
		border: 1px solid #E2E8F0;
		border-radius: 8px;
	}
	.file-icon { font-size: 16px; flex-shrink: 0; }
	.file-name { flex: 1; font-size: 14px; font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.file-size { color: #94A3B8; font-size: 12px; flex-shrink: 0; }
	.file-remove {
		background: none;
		border: none;
		cursor: pointer;
		color: #94A3B8;
		font-size: 14px;
		padding: 2px 6px;
		border-radius: 4px;
		flex-shrink: 0;
	}
	.file-remove:hover { color: #EF4444; background: #FEF2F2; }

	/* Check button */
	.check-btn {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 8px;
		margin-top: 20px;
		width: 100%;
		padding: 14px;
		background: #003F8A;
		color: #fff;
		border: none;
		border-radius: 8px;
		font-size: 15px;
		font-weight: 600;
		cursor: pointer;
		transition: background 0.15s;
	}
	.check-btn:hover:not(:disabled) { background: #0056B3; }
	.check-btn:disabled { opacity: 0.6; cursor: not-allowed; }

	.spinner {
		width: 16px; height: 16px;
		border: 2px solid rgba(255,255,255,0.3);
		border-top-color: #fff;
		border-radius: 50%;
		animation: spin 0.7s linear infinite;
		flex-shrink: 0;
	}
	@keyframes spin { to { transform: rotate(360deg); } }

	/* Alert */
	.alert { padding: 14px 18px; border-radius: 8px; margin-bottom: 24px; font-size: 14px; }
	.alert-error { background: #FEF2F2; border: 1px solid #FECACA; color: #B91C1C; }

	/* Results */
	.result-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 20px; flex-wrap: wrap; gap: 12px; }
	.result-actions { display: flex; align-items: center; gap: 10px; }
	.download-btn {
		display: flex;
		align-items: center;
		gap: 6px;
		background: #003F8A;
		color: #fff;
		border: none;
		border-radius: 6px;
		padding: 8px 16px;
		font-size: 13px;
		font-weight: 600;
		cursor: pointer;
		transition: background 0.15s;
	}
	.download-btn:hover { background: #0056B3; }
	.reset-btn {
		background: none;
		border: 1px solid #CBD5E1;
		border-radius: 6px;
		padding: 6px 12px;
		font-size: 13px;
		color: #64748B;
		cursor: pointer;
	}
	.reset-btn:hover { background: #F1F5F9; color: #0D1B2A; }

	/* Markdown result body */
	.result-body :global(h2) {
		font-family: 'Plus Jakarta Sans', sans-serif;
		font-size: 18px;
		font-weight: 700;
		color: #003F8A;
		margin: 24px 0 12px;
		padding-bottom: 8px;
		border-bottom: 1px solid #E2E8F0;
	}
	.result-body :global(h2:first-child) { margin-top: 0; }
	.result-body :global(h3) {
		font-size: 15px;
		font-weight: 600;
		color: #0D1B2A;
		margin: 18px 0 8px;
	}
	.result-body :global(ul), .result-body :global(ol) {
		margin: 8px 0;
		padding-left: 20px;
		line-height: 1.7;
	}
	.result-body :global(li) { margin-bottom: 6px; font-size: 14px; }
	.result-body :global(strong) { font-weight: 600; }
	.result-body :global(p) { font-size: 14px; line-height: 1.7; margin: 8px 0; }

	/* Privacy notice */
	.privacy-notice {
		background: #F0FDF4;
		border: 1px solid #BBF7D0;
		border-radius: 10px;
		padding: 14px 18px;
		margin-bottom: 20px;
		font-size: 13.5px;
		color: #166534;
		line-height: 1.6;
	}

	/* Footer */
	.footer {
		background: #F1F5F9;
		border-top: 1px solid #E2E8F0;
		padding: 16px 24px;
		text-align: center;
		font-size: 13px;
		color: #64748B;
	}
	.footer p { margin: 0; }
</style>
