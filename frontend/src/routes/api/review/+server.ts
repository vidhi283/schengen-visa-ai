import { error, json } from '@sveltejs/kit';
import { env } from '$env/dynamic/private';
import type { RequestHandler } from './$types';

export const POST: RequestHandler = async ({ request }) => {
	const API_URL = env.API_URL ?? 'http://localhost:8000';

	// Forward multipart form data to FastAPI as-is
	let upstream: Response;
	try {
		upstream = await fetch(`${API_URL}/api/review`, {
			method: 'POST',
			body: await request.formData()
		});
	} catch (e) {
		const msg = e instanceof Error ? e.message : String(e);
		throw error(502, `Could not reach backend: ${msg}`);
	}

	if (!upstream.ok) {
		const text = await upstream.text();
		throw error(upstream.status, text);
	}

	return json(await upstream.json());
};
