import { env } from '$env/dynamic/private';
import type { PageServerLoad } from './$types';

const API_URL = env.API_URL ?? 'http://localhost:8000';

export const load: PageServerLoad = async () => {
	try {
		const res = await fetch(`${API_URL}/api/tests/cases`);
		if (!res.ok) return { cases: [] };
		return { cases: await res.json() };
	} catch {
		return { cases: [] };
	}
};
