(() => {
  'use strict';

  // --- Copy button (Invoker Commands + single-path fallback + VoiceOver dedup) ---
  const timers = new WeakMap();
  let lastMessage = '';

  function legacyCopy(text) {
    const previousFocus = document.activeElement;
    const field = Object.assign(document.createElement('textarea'), { value: text });
    field.setAttribute('readonly', '');
    field.style.cssText = 'position:fixed;inset-block-start:0;opacity:0';
    document.body.append(field);
    field.select();
    try {
      return document.execCommand('copy');
    } finally {
      field.remove();
      previousFocus?.focus({ preventScroll: true });
    }
  }

  function report(button, ok) {
    const tip = button.nextElementSibling;
    if (!tip) return;
    clearTimeout(timers.get(button));
    button.removeAttribute('data-copied');
    button.removeAttribute('data-failed');
    let message = ok ? 'Copied' : 'Copy failed';
    if (message === lastMessage) message += '\u00A0';
    lastMessage = message;
    tip.textContent = '';
    void button.offsetWidth;
    button.setAttribute(ok ? 'data-copied' : 'data-failed', '');
    requestAnimationFrame(() => {
      tip.textContent = message;
    });
    timers.set(
      button,
      setTimeout(() => {
        button.removeAttribute('data-copied');
        button.removeAttribute('data-failed');
        tip.textContent = '';
      }, 2000),
    );
  }

  async function copy(button, target) {
    const text = target.matches('input, textarea') ? target.value : target.innerText.trim();
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      report(button, true);
    } catch {
      report(button, legacyCopy(text));
    }
  }

  if ('CommandEvent' in window) {
    document.addEventListener(
      'command',
      (event) => {
        if (event.command === '--copy' && event.source && event.target) {
          copy(event.source, event.target);
        }
      },
      true,
    );
  } else {
    document.addEventListener('click', (event) => {
      if (event.defaultPrevented) return;
      const button = event.target.closest('button[command="--copy"]');
      if (!button) return;
      const target = document.getElementById(button.getAttribute('commandfor'));
      if (target) copy(button, target);
    });
  }

  // --- Accessible tabs (focusgroup + keyboard fallback + hidden="until-found" beforematch) ---
  const hasFocusGroup = Object.hasOwn(HTMLElement.prototype, 'focusGroup');

  for (const container of document.querySelectorAll('[data-tabs]')) {
    const tablist = container.querySelector('[role="tablist"]');
    const tabs = Array.from(tablist.querySelectorAll('[role="tab"]'));
    const panels = Array.from(container.querySelectorAll('[role="tabpanel"]'));

    function selectTab(selected, moveFocus = false) {
      for (const tab of tabs) {
        const isSelected = tab === selected;
        tab.setAttribute('aria-selected', String(isSelected));
        tab.toggleAttribute('focusgroupstart', isSelected);
        if (!hasFocusGroup) {
          tab.tabIndex = isSelected ? 0 : -1;
        }
      }
      for (const panel of panels) {
        const active = panel.getAttribute('aria-labelledby') === selected.id;
        if (active) {
          panel.removeAttribute('hidden');
          panel.tabIndex = 0;
        } else {
          panel.hidden = 'until-found';
          panel.removeAttribute('tabindex');
        }
      }
      selected.scrollIntoView({ block: 'nearest', inline: 'nearest', container: 'nearest' });
      if (moveFocus) selected.focus();
    }

    if (!hasFocusGroup) {
      for (const tab of tabs) {
        tab.tabIndex = tab.getAttribute('aria-selected') === 'true' ? 0 : -1;
      }
    }

    tablist.addEventListener('click', (event) => {
      const tab = event.target.closest('[role="tab"]');
      if (tab && tabs.includes(tab)) selectTab(tab);
    });

    tablist.addEventListener('keydown', (event) => {
      const current = document.activeElement;
      const index = tabs.indexOf(current);
      if (index === -1) return;
      let next = null;
      if (event.key === 'ArrowRight') next = tabs[(index + 1) % tabs.length];
      else if (event.key === 'ArrowLeft') next = tabs[(index - 1 + tabs.length) % tabs.length];
      else if (event.key === 'Home') next = tabs[0];
      else if (event.key === 'End') next = tabs[tabs.length - 1];
      if (next) {
        event.preventDefault();
        selectTab(next, true);
      }
    });

    for (const panel of panels) {
      panel.addEventListener('beforematch', () => {
        const tab = tabs.find((t) => t.id === panel.getAttribute('aria-labelledby'));
        if (tab) selectTab(tab, false);
      });
    }
  }

  // --- Subcommand search & category filter ---
  const searchInput = document.getElementById('cmd-search');
  const chips = Array.from(document.querySelectorAll('[data-category-chip]'));
  const rows = Array.from(document.querySelectorAll('#cmd-rows tr'));
  const countEl = document.getElementById('cmd-count');
  let activeCategory = 'all';

  function applyCommandFilter() {
    const q = (searchInput?.value || '').trim().toLowerCase();
    let visible = 0;
    for (const row of rows) {
      const cat = row.dataset.category || '';
      const text = row.textContent.toLowerCase();
      const matchCat = activeCategory === 'all' || cat === activeCategory;
      const matchQuery = !q || text.includes(q);
      const show = matchCat && matchQuery;
      row.hidden = !show;
      if (show) visible += 1;
    }
    if (countEl) {
      countEl.textContent = `${visible} / ${rows.length} commands`;
    }
  }

  if (searchInput) {
    searchInput.addEventListener('input', applyCommandFilter);
  }
  for (const chip of chips) {
    chip.addEventListener('click', () => {
      activeCategory = chip.dataset.categoryChip || 'all';
      for (const c of chips) {
        c.setAttribute('aria-pressed', String(c === chip));
      }
      applyCommandFilter();
    });
  }
})();
