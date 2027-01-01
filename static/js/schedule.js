// Reveal JS-only controls
document.querySelectorAll('.filter-bar').forEach(el => el.style.display = 'block');
document.getElementById('theme-toggle').style.display = 'inline-block';
document.querySelectorAll('.copy-btn').forEach(el => el.style.display = 'inline-flex');

const STORAGE_KEY = 'mor-group-filter';
const NP_STORAGE_KEY = 'mor-show-no-practice';
const THEME_KEY = 'mor-theme';
const FILTER_OPEN_KEY = 'mor-filter-open';

function applyTheme(theme) {
  document.documentElement.setAttribute('data-theme', theme);
  const btn = document.getElementById('theme-toggle');
  if (btn) {
    const dark = theme === 'dark';
    btn.textContent = dark ? '☀️' : '🌙';
    btn.setAttribute('aria-label', dark ? 'Switch to light mode' : 'Switch to dark mode');
    btn.setAttribute('title', dark ? 'Switch to light mode' : 'Switch to dark mode');
  }
}

function initTheme() {
  const saved = localStorage.getItem(THEME_KEY);
  const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
  applyTheme(saved || (prefersDark ? 'dark' : 'light'));
}

document.getElementById('theme-toggle')?.addEventListener('click', () => {
  const current = document.documentElement.getAttribute('data-theme');
  const next = current === 'dark' ? 'light' : 'dark';
  localStorage.setItem(THEME_KEY, next);
  applyTheme(next);
});

function saveNpToggle() {
  const el = document.getElementById('show-no-practice');
  if (el) localStorage.setItem(NP_STORAGE_KEY, el.checked);
}

function loadNpToggle() {
  const el = document.getElementById('show-no-practice');
  if (el) el.checked = localStorage.getItem(NP_STORAGE_KEY) === 'true';
}

function activeGroups() {
  return new Set(
    [...document.querySelectorAll('.group-filter:checked')].map(cb => cb.dataset.group)
  );
}

function saveFilter() {
  const checked = [...document.querySelectorAll('.group-filter:checked')].map(cb => cb.dataset.group);
  localStorage.setItem(STORAGE_KEY, JSON.stringify(checked));
}

function loadFilter() {
  const saved = localStorage.getItem(STORAGE_KEY);
  if (saved === null) return;
  try {
    const checked = new Set(JSON.parse(saved));
    document.querySelectorAll('.group-filter').forEach(cb => {
      cb.checked = checked.has(cb.dataset.group);
    });
  } catch (e) {
    localStorage.removeItem(STORAGE_KEY);
  }
}

function applyFilter(announce) {
  const active = activeGroups();
  const showNp = document.getElementById('show-no-practice')?.checked ?? false;

  // Today's sessions
  document.querySelectorAll('.session[data-group]').forEach(el => {
    if (el.classList.contains('no-practice-row')) {
      el.hidden = !(showNp && active.has(el.dataset.group));
    } else {
      el.hidden = !active.has(el.dataset.group);
    }
  });

  // Upcoming: show/hide each group div
  document.querySelectorAll('.upcoming-day').forEach(day => {
    const groupDivs = [...day.querySelectorAll('div[data-group]')];
    const unnamedDivs = [...day.querySelectorAll('div:not([data-group]):not(.no-practice)')];
    let anyVisible = unnamedDivs.length > 0;

    groupDivs.forEach(div => {
      let visible;
      if (div.classList.contains('no-practice-row')) {
        visible = showNp && active.has(div.dataset.group);
      } else {
        visible = active.has(div.dataset.group);
      }
      div.hidden = !visible;
      if (visible) anyVisible = true;
    });

    day.querySelector('.no-practice:not([data-group])').hidden = anyVisible;
  });

  if (announce) {
    const statusEl = document.getElementById('filter-status');
    if (statusEl) {
      const count = active.size;
      statusEl.textContent = `Showing ${count} group${count !== 1 ? 's' : ''}`;
    }
  }
}

function loadFilterOpen() {
  if (localStorage.getItem(FILTER_OPEN_KEY) === 'false') {
    const btn = document.getElementById('filter-toggle');
    const content = document.getElementById('filter-content');
    if (btn && content) {
      btn.setAttribute('aria-expanded', 'false');
      content.style.display = 'none';
    }
  }
}

document.getElementById('filter-toggle')?.addEventListener('click', () => {
  const content = document.getElementById('filter-content');
  const btn = document.getElementById('filter-toggle');
  const expanded = btn.getAttribute('aria-expanded') === 'true';
  btn.setAttribute('aria-expanded', !expanded);
  content.style.display = expanded ? 'none' : '';
  localStorage.setItem(FILTER_OPEN_KEY, !expanded);
});

document.querySelectorAll('.group-filter').forEach(cb => cb.addEventListener('change', () => {
  saveFilter();
  applyFilter(true);
}));

document.getElementById('select-all').addEventListener('click', () => {
  document.querySelectorAll('.group-filter').forEach(cb => cb.checked = true);
  saveFilter();
  applyFilter(true);
});

document.getElementById('clear-all').addEventListener('click', () => {
  document.querySelectorAll('.group-filter').forEach(cb => cb.checked = false);
  saveFilter();
  applyFilter(true);
});

document.getElementById('show-no-practice')?.addEventListener('change', () => {
  saveNpToggle();
  applyFilter(true);
});

async function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const textarea = document.createElement('textarea');
  textarea.value = text;
  textarea.style.position = 'fixed';
  textarea.style.opacity = '0';
  document.body.appendChild(textarea);
  textarea.select();
  document.execCommand('copy');
  document.body.removeChild(textarea);
}

document.querySelectorAll('.copy-btn').forEach(btn => {
  btn.addEventListener('click', async () => {
    const target = document.getElementById(btn.dataset.copyTarget);
    const statusEl = document.getElementById('copy-status');
    if (!target) return;
    try {
      await copyText(target.textContent);
      if (statusEl) statusEl.textContent = 'Copied to clipboard';
      const icon = btn.querySelector('span');
      const original = icon.textContent;
      icon.textContent = '✅';
      btn.setAttribute('aria-label', 'Copied');
      setTimeout(() => {
        icon.textContent = original;
        btn.setAttribute('aria-label', btn.dataset.label);
      }, 1500);
    } catch (e) {
      if (statusEl) statusEl.textContent = 'Could not copy to clipboard';
    }
  });
});

const SECTION_KEY_PREFIX = 'mor-section-open-';

document.querySelectorAll('.section-toggle').forEach(details => {
  const key = SECTION_KEY_PREFIX + details.id;
  const saved = localStorage.getItem(key);
  if (saved !== null) details.open = saved === 'true';
  details.addEventListener('toggle', () => {
    localStorage.setItem(key, details.open);
  });
});

// Restore saved selections and theme, then apply on page load
initTheme();
loadFilter();
loadNpToggle();
loadFilterOpen();
applyFilter(false);
