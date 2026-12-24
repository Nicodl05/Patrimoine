import { ApiError, request } from './api';
import type { Me, Member } from './types';

interface Session {
  status: 'loading' | 'anonymous' | 'ready' | 'unreachable';
  member: Member | null;
  csrf: string;
  demo: boolean;
  setupRequired: boolean;
  /** A backup was just restored: the login screen says so. */
  restored: boolean;
}

export const session = $state<Session>({
  status: 'loading',
  member: null,
  csrf: '',
  demo: false,
  setupRequired: false,
  restored: false,
});

function signedIn(me: Me): void {
  session.member = me.member;
  session.csrf = me.csrf_token;
  session.status = 'ready';
  session.restored = false;
}

export function signedOut(): void {
  session.member = null;
  session.csrf = '';
  session.status = 'anonymous';
}

export async function startSession(): Promise<void> {
  session.status = 'loading';
  try {
    const setup = await request<{ required: boolean; demo: boolean }>('GET', '/api/setup');
    session.demo = setup.demo;
    session.setupRequired = setup.required;
    if (setup.required) {
      signedOut();
      return;
    }
    signedIn(await request<Me>('GET', '/api/auth/me'));
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) signedOut();
    else session.status = 'unreachable';
  }
}

export async function login(name: string, password: string): Promise<void> {
  signedIn(await request<Me>('POST', '/api/auth/login', { name, password }));
}

/** First launch: create both members, then sign the first one in. */
export async function createHousehold(
  members: { name: string; color: string; password: string }[],
): Promise<void> {
  await request('POST', '/api/setup', { members });
  session.setupRequired = false;
  const first = members[0];
  // Should signing in fail, the login screen takes over.
  if (first) await login(first.name, first.password).catch(() => undefined);
}

export async function changePassword(current: string, next: string): Promise<void> {
  const body = { current_password: current, new_password: next };
  signedIn(await request<Me>('PUT', '/api/members/me/password', body, session.csrf));
}

export async function logout(): Promise<void> {
  await request('POST', '/api/auth/logout', undefined, session.csrf);
  signedOut();
}
