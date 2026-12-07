import { json, error } from '@sveltejs/kit';
import { env } from '$env/dynamic/private';
import type { RequestHandler } from './$types';

export const POST: RequestHandler = async ({ request }) => {
  // Read at request time so Vercel service-binding injection is always current
  const API_URL = env.API_URL ?? 'http://localhost:8000';

  const body = await request.json();
  const question: string = body.question ?? '';
  const language: string = body.language ?? 'en';

  if (!question.trim()) {
    throw error(400, 'question is required');
  }

  let upstream: Response;
  try {
    upstream = await fetch(`${API_URL}/api/ask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, language })
    });
  } catch (e) {
    const msg = e instanceof Error ? e.message : String(e);
    throw error(502, `Could not reach backend (${API_URL}): ${msg}`);
  }

  if (!upstream.ok) {
    const text = await upstream.text();
    throw error(upstream.status, text);
  }

  const data = await upstream.json();
  return json({
    answer: data.answer ?? data.response ?? '',
    citations: data.citations ?? []
  });
};
