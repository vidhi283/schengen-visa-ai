import { json, error } from '@sveltejs/kit';
import { env } from '$env/dynamic/private';
import type { RequestHandler } from './$types';

const API_URL = env.API_URL ?? 'http://localhost:8000';

export const GET: RequestHandler = async () => {
	const upstream = await fetch(`${API_URL}/api/tests/cases`);
	if (!upstream.ok) throw error(upstream.status, await upstream.text());
	return json(await upstream.json());
};
