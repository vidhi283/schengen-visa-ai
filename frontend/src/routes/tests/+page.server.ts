import { env } from '$env/dynamic/private';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async () => {
	const API_URL = env.API_URL ?? 'http://localhost:8000';

	async function fetchSuite(suite: string) {
		try {
			const res = await fetch(`${API_URL}/api/tests/cases?suite=${suite}`);
			if (!res.ok) return [];
			return await res.json();
		} catch {
			return [];
		}
	}

	const [faqCases, retryCases, intentCases, reviewCases] = await Promise.all([
		fetchSuite('faq'),
		fetchSuite('retry'),
		fetchSuite('intent'),
		fetchSuite('review'),
	]);

	return { faqCases, retryCases, intentCases, reviewCases };
};
