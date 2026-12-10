import { error } from '@sveltejs/kit';
import { env } from '$env/dynamic/private';
import type { RequestHandler } from './$types';

export const GET: RequestHandler = async ({ url, request }) => {
	const API_URL = env.API_URL ?? 'http://localhost:8000';
	const suite = url.searchParams.get('suite') ?? 'retry';

	let upstream: Response;
	try {
		upstream = await fetch(`${API_URL}/api/tests/run-unit?suite=${encodeURIComponent(suite)}`, {
			headers: { Accept: 'text/event-stream' },
			signal: request.signal
		});
	} catch (e) {
		const msg = e instanceof Error ? e.message : String(e);
		throw error(502, `Could not reach backend (${API_URL}): ${msg}`);
	}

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
