import { readPreference, writePreference } from './storage';

// The theme key and values are shared with public/theme.js.
const THEME_KEY = 'foyer.theme';
const MASK_KEY = 'foyer.hideAmounts';

export const THEMES = ['light', 'dark', 'auto'] as const;
export type Theme = (typeof THEMES)[number];

const stored = readPreference(THEME_KEY);

export const preferences = $state({
  theme: THEMES.find((theme) => theme === stored) ?? 'dark',
  hideAmounts: readPreference(MASK_KEY) === '1',
});

export function setTheme(theme: Theme): void {
  preferences.theme = theme;
  writePreference(THEME_KEY, theme);
  if (theme === 'auto') delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = theme;
}

export function toggleAmounts(): void {
  preferences.hideAmounts = !preferences.hideAmounts;
  writePreference(MASK_KEY, preferences.hideAmounts ? '1' : '0');
}
