/** Member colours offered by the app: mid tones readable as a dot on both themes. */
export const MEMBER_COLORS = [
  '#2563eb',
  '#db2777',
  '#16a34a',
  '#ea580c',
  '#7c3aed',
  '#0891b2',
  '#dc2626',
  '#a16207',
] as const;

export type MemberColor = (typeof MEMBER_COLORS)[number];
