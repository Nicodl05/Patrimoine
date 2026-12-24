/** Same-origin JSON calls. The session is a cookie; writes carry the CSRF token. */
export class ApiError extends Error {
  /** 0 when the server could not be reached. */
  readonly status: number;

  /** Request location of the faulty value, such as "body.members.0.password". */
  readonly field: string;

  /** Seconds to wait, from Retry-After on a throttled call; 0 when not given. */
  readonly retryAfter: number;

  /** Index of the refused operation of a batch. */
  readonly operation: number | null;

  constructor(
    status: number,
    title: string,
    field = '',
    retryAfter = 0,
    operation: number | null = null,
  ) {
    super(title);
    this.status = status;
    this.field = field;
    this.retryAfter = retryAfter;
    this.operation = operation;
  }
}

export type Method = 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE';

async function send(
  method: Method,
  path: string,
  body?: unknown,
  csrf?: string,
): Promise<Response> {
  const headers: Record<string, string> = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (csrf) headers['X-CSRF-Token'] = csrf;
  try {
    return await fetch(path, {
      method,
      headers,
      body: body === undefined ? null : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, '');
  }
}

/** The error a refused call carries. A proxy may answer without a JSON body. */
async function refusal(response: Response): Promise<ApiError> {
  const payload: unknown = await response.json().catch(() => null);
  const { title, fields, operation_index } = (payload ?? {}) as {
    title?: unknown;
    fields?: unknown;
    operation_index?: unknown;
  };
  const first: unknown = Array.isArray(fields) ? fields[0] : undefined;
  return new ApiError(
    response.status,
    typeof title === 'string' ? title : '',
    typeof first === 'string' ? first : '',
    Number(response.headers.get('Retry-After')) || 0,
    typeof operation_index === 'number' ? operation_index : null,
  );
}

export async function request<T>(
  method: Method,
  path: string,
  body?: unknown,
  csrf?: string,
): Promise<T> {
  const response = await send(method, path, body, csrf);
  if (!response.ok) throw await refusal(response);
  if (response.status === 204) return undefined as T;
  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiError(0, '');
  }
}

/** A POST answered by a file, named by Content-Disposition. */
export async function download(
  path: string,
  body: unknown,
  csrf: string,
): Promise<{ blob: Blob; filename: string }> {
  const response = await send('POST', path, body, csrf);
  if (!response.ok) throw await refusal(response);
  const disposition = response.headers.get('Content-Disposition') ?? '';
  const filename = /filename="?([^";]+)"?/i.exec(disposition)?.[1] ?? '';
  try {
    return { blob: await response.blob(), filename };
  } catch {
    throw new ApiError(0, '');
  }
}
