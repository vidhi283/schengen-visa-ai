// API_URL is set server-side only. Client-side calls go through SvelteKit server routes.

export interface ChatRequest {
  question: string;
}

export interface Citation {
  document: string;
  page?: number;
  passage_id?: string;
}

export interface ChatResponse {
  answer: string;
  citations: Citation[];
}

export interface Document {
  filename: string;
  size?: number;
  pages?: number;
}

// Client-side helpers — call SvelteKit /api/* routes, not the FastAPI backend directly.

export async function askQuestion(question: string): Promise<ChatResponse> {
  const res = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question })
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function getDocuments(): Promise<Document[]> {
  const res = await fetch('/api/documents');
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

