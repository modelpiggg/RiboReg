export type VisitorSession = {
  workspace_id: string;
  csrf_token: string;
  created_at: string;
  expires_at: string;
  retention_days: number;
  storage_used_bytes: number;
  storage_limit_bytes: number;
  max_file_bytes: number;
  recreated?: boolean;
};

let session: VisitorSession | null = null;
let opening: Promise<VisitorSession> | null = null;

export async function getVisitorSession(force = false): Promise<VisitorSession> {
  if (session && !force) return session;
  if (!opening) {
    opening = fetch('/api/v1/visitor/session', { credentials: 'same-origin', headers: { Accept: 'application/json' } })
      .then(async (response) => {
        if (!response.ok) throw new Error('无法初始化访客工作空间，请刷新页面重试。');
        const next = await response.json() as VisitorSession;
        session = next;
        return next;
      }).finally(() => { opening = null; });
  }
  return opening;
}

export async function apiFetch(input: RequestInfo | URL, init: RequestInit = {}): Promise<Response> {
  const current = await getVisitorSession();
  const method = (init.method ?? 'GET').toUpperCase();
  const headers = new Headers(init.headers);
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) headers.set('X-CSRF-Token', current.csrf_token);
  if (!headers.has('Accept')) headers.set('Accept', 'application/json');
  return fetch(input, { ...init, headers, credentials: 'same-origin' });
}
