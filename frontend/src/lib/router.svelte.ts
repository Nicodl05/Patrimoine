/** Minimal History API router; the server answers every path with index.html. */
export const PATHS = {
  home: '/',
  budget: '/budget',
  detail: '/detail',
  invest: '/invest',
  settings: '/parametres',
} as const;

export type Page = keyof typeof PATHS;

export const PAGES = Object.keys(PATHS) as Page[];

function pageOf(pathname: string): Page {
  return PAGES.find((page) => PATHS[page] === pathname) ?? 'home';
}

export const route = $state({ page: pageOf(location.pathname) });

window.addEventListener('popstate', () => {
  route.page = pageOf(location.pathname);
});

export function navigate(page: Page): void {
  if (location.pathname !== PATHS[page]) history.pushState(null, '', PATHS[page]);
  route.page = page;
  window.scrollTo(0, 0);
}

/** Click handler for real links: modified clicks keep the browser behaviour. */
export function followLink(event: MouseEvent, page: Page): void {
  if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)
    return;
  event.preventDefault();
  navigate(page);
}
