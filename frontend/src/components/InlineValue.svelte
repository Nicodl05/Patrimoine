<script lang="ts">
  import { tick, type Snippet } from 'svelte';
  import { parseAmount } from '../lib/amount';
  import type { Result } from '../lib/budget.svelte';
  import { amountInput } from '../lib/format';
  import { fr } from '../lib/i18n/fr';

  /**
   * Looks like text, edits in place: Enter or leaving saves, Escape cancels.
   * A number is an amount in cents, a string a name.
   */
  let {
    value,
    label,
    save,
    children,
    align = 'left',
    invalid = fr.budget.invalidAmount,
    clearable = false,
  }: {
    value: string | number;
    label: string;
    save: (next: string | number) => Promise<Result>;
    children: Snippet;
    align?: 'left' | 'right';
    /** Message for unreadable numbers. */
    invalid?: string;
    /** An emptied number field means zero. */
    clearable?: boolean;
  } = $props();

  const errorId = $props.id();
  let editing = $state(false);
  let text = $state('');
  let error = $state('');
  let trigger = $state<HTMLButtonElement>();

  function focusInput(node: HTMLInputElement) {
    node.focus();
    node.select();
  }

  function edit() {
    // Keep what was typed when it was refused.
    if (!error) text = typeof value === 'number' ? (value ? amountInput(value) : '') : value;
    editing = true;
  }

  /** False when what was typed cannot be saved. */
  function commit(): boolean {
    let next: string | number;
    if (typeof value === 'number') {
      const cents = !text.trim() && (clearable || value === 0) ? 0 : parseAmount(text);
      if (cents === null) {
        error = invalid;
        return false;
      }
      next = cents;
    } else {
      next = text.trim();
      if (!next) {
        error = fr.budget.nameRequired;
        return false;
      }
    }
    error = '';
    editing = false;
    if (next === value) return true;
    const typed = text;
    void save(next).then((result) => {
      if (result.ok || !result.message) return;
      text = typed;
      error = result.message;
      editing = true;
    });
    return true;
  }

  async function onkeydown(event: KeyboardEvent) {
    if (event.key === 'Escape') {
      // Also keeps a surrounding dialog open.
      event.preventDefault();
      error = '';
      editing = false;
    } else if (event.key === 'Enter' && !event.isComposing) {
      event.preventDefault();
      if (!commit()) return;
    } else return;
    await tick();
    trigger?.focus();
  }
</script>

{#if editing}
  <input
    class={[
      'field !rounded-[10px] !border-2 !border-accent !px-1.5',
      align === 'right' && 'text-right',
      error && 'text-bad',
    ]}
    aria-label={label}
    aria-invalid={error ? true : undefined}
    aria-describedby={error ? errorId : undefined}
    inputmode={typeof value === 'number' ? 'decimal' : 'text'}
    maxlength={typeof value === 'number' ? 20 : 80}
    autocomplete="off"
    enterkeyhint="done"
    bind:value={text}
    onkeydown={(event) => void onkeydown(event)}
    onblur={() => {
      if (editing) commit();
    }}
    {@attach focusInput}
  />
  {#if error}<p id={errorId} class="text-sm text-bad" role="alert">{error}</p>{/if}
{:else}
  <button
    type="button"
    bind:this={trigger}
    class={[
      'min-h-11 w-full min-w-11 cursor-text rounded-[10px] px-1 break-words hover:bg-soft',
      align === 'right' ? 'text-right' : 'text-left',
    ]}
    aria-label={label}
    aria-describedby="{errorId}-value"
    onclick={edit}
  >
    <span id="{errorId}-value">{@render children()}</span>
  </button>
{/if}
