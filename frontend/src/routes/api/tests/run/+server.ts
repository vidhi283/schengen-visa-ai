import { env } from '$env/dynamic/private';
import type { RequestHandler } from './$types';

const API_URL = env.API_URL ?? 'http://localhost:8000';

// Proxy the FastAPI SSE stream through SvelteKit so the browser
// only ever talks to localhost:5173.
export const GET: RequestHandler = async ({ url, request }) => {
	const language = url.searchParams.get('language') ?? 'en';

	// When the browser closes the EventSource the request signal aborts,
	// which cancels the upstream fetch and lets FastAPI stop immediately.
	const upstream = await fetch(`${API_URL}/api/tests/run?language=${encodeURIComponent(language)}`, {
		headers: { Accept: 'text/event-stream' },
		signal: request.signal
	});

	if (!upstream.ok || !upstream.body) {
		return new Response('Could not reach test runner', { status: 502 });
	}

	return new Response(upstream.body, {
		headers: {
			'Content-Type': 'text/event-stream',
			'Cache-Control': 'no-cache',
			Connection: 'keep-alive',
			'X-Accel-Buffering': 'no'
		}
	});
};
