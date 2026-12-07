import { env } from '$env/dynamic/private';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async () => {
	const API_URL = env.API_URL ?? 'http://localhost:8000';
	try {
		const res = await fetch(`${API_URL}/api/tests/cases`);
		if (!res.ok) return { cases: [] };
		return { cases: await res.json() };
	} catch {
		return { cases: [] };
	}
};
