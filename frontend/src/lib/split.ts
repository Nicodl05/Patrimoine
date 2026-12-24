/* What is typed to split a common line. Nothing is computed: the server does. */
import { parseAmount } from './amount';
import { amountInput, formatShare, parseShare } from './format';
import { fr } from './i18n/fr';
import type { Line, LinePatch, Member } from './types';

export type TypedSplit = 'percent' | 'fixed';

/** One text per member, in their order, starting from what the line has. */
export function splitValues(mode: TypedSplit, members: Member[], line?: Line): string[] {
  return members.map((member) => {
    if (mode === 'percent') {
      const share = line?.percent_shares?.find((item) => item.member_id === member.id);
      return formatShare(share?.share_bp ?? 5000);
    }
    // The server's current monthly parts, when the line has no typed amounts yet.
    const share = (line?.fixed_shares ?? line?.shares)?.find(
      (item) => item.member_id === member.id,
    );
    return share?.amount_cents ? amountInput(share.amount_cents) : '';
  });
}

/** The change to send, or the message saying what is unreadable. */
export function splitPatch(
  mode: TypedSplit,
  values: string[],
  members: Member[],
): LinePatch | string {
  const typed = members.map((member, index) => ({
    member_id: member.id,
    text: values[index] ?? '',
  }));
  if (mode === 'percent') {
    const shares = typed.flatMap(({ member_id, text }) => {
      const share_bp = parseShare(text);
      return share_bp === null ? [] : [{ member_id, share_bp }];
    });
    if (shares.length !== members.length) return fr.line.invalidShare;
    return { split_mode: mode, percent_shares: shares };
  }
  const shares = typed.flatMap(({ member_id, text }) => {
    const amount_cents = parseAmount(text);
    return amount_cents === null ? [] : [{ member_id, amount_cents }];
  });
  if (shares.length !== members.length) return fr.budget.invalidAmount;
  return { split_mode: mode, fixed_shares: shares };
}
