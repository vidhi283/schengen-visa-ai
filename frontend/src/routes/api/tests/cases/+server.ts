import { json, error } from '@sveltejs/kit';
import { env } from '$env/dynamic/private';
import type { RequestHandler } from './$types';

export const GET: RequestHandler = async () => {
	const API_URL = env.API_URL ?? 'http://localhost:8000';
	try {
		const upstream = await fetch(`${API_URL}/api/tests/cases`);
		if (!upstream.ok) throw error(upstream.status, await upstream.text());
		return json(await upstream.json());
	} catch (e) {
		if (e && typeof e === 'object' && 'status' in e) throw e;
		const msg = e instanceof Error ? e.message : String(e);
		throw error(502, `Could not reach backend (${API_URL}): ${msg}`);
	}
};
