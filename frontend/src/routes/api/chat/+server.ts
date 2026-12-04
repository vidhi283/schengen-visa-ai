import { json, error } from '@sveltejs/kit';
import { env } from '$env/dynamic/private';
import type { RequestHandler } from './$types';

const API_URL = env.API_URL ?? 'http://localhost:8000';

export const POST: RequestHandler = async ({ request }) => {
  const body = await request.json();
  const question: string = body.question ?? '';
  const language: string = body.language ?? 'en';

  if (!question.trim()) {
    throw error(400, 'question is required');
  }

  const upstream = await fetch(`${API_URL}/api/ask`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, language })
  });

  if (!upstream.ok) {
    const text = await upstream.text();
    throw error(upstream.status, text);
  }

  const data = await upstream.json();

  // Normalise FastAPI shape → design-doc shape
  return json({
    answer: data.answer ?? data.response ?? '',
    citations: data.citations ?? []
  });
};
