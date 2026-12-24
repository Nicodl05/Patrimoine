/** Same-origin JSON calls. The session is a cookie; writes carry the CSRF token. */
export class ApiError extends Error {
  /** 0 when the server could not be reached. */
  readonly status: number;

  /** Request location of the faulty value, such as "body.members.0.password". */
  readonly field: string;

  constructor(status: number, title: string, field = '') {
    super(title);
    this.status = status;
    this.field = field;
  }
}

export type Method = 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE';

export async function request<T>(
  method: Method,
  path: string,
  body?: unknown,
  csrf?: string,
): Promise<T> {
  const headers: Record<string, string> = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (csrf) headers['X-CSRF-Token'] = csrf;

  let response: Response;
  let payload: unknown;
  try {
    response = await fetch(path, {
      method,
      headers,
      body: body === undefined ? null : JSON.stringify(body),
    });
    payload = response.status === 204 ? undefined : await response.json();
  } catch {
    throw new ApiError(0, '');
  }
  if (!response.ok) {
    const { title, fields } = (payload ?? {}) as { title?: unknown; fields?: unknown };
    const first: unknown = Array.isArray(fields) ? fields[0] : undefined;
    throw new ApiError(
      response.status,
      typeof title === 'string' ? title : '',
      typeof first === 'string' ? first : '',
    );
  }
  return payload as T;
}
