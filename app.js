(() => {
  const STORAGE_KEY = 'win-academy-sales-v1';

  const state = {
    entries: load(),
    editingId: null,
    search: '',
    filterOutcome: '',
    filterDevice: '',
    range: '30',
    groupBy: 'none',
  };

  // ---------- persistence ----------
  function load() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      return raw ? JSON.parse(raw) : [];
    } catch {
      return [];
    }
  }
  function save() {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state.entries));
  }
  function uid() {
    return Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
  }

  // ---------- helpers ----------
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  const fmtMoney = (n) =>
    (isFinite(n) ? n : 0).toLocaleString('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 });
  const fmtPct = (n) => `${(isFinite(n) ? n : 0).toFixed(1)}%`;
  const todayStr = () => new Date().toISOString().slice(0, 10);
  const escapeHtml = (s) =>
    String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  function toast(msg) {
    const el = $('#toast');
    el.textContent = msg;
    el.hidden = false;
    clearTimeout(toast._t);
    toast._t = setTimeout(() => (el.hidden = true), 2200);
  }

  // ---------- tabs ----------
  $$('.tab').forEach((btn) => {
    btn.addEventListener('click', () => {
      $$('.tab').forEach((b) => {
        b.classList.toggle('active', b === btn);
        b.setAttribute('aria-selected', b === btn ? 'true' : 'false');
      });
      const tab = btn.dataset.tab;
      $$('.panel').forEach((p) => p.classList.toggle('active', p.id === `tab-${tab}`));
      if (tab === 'analytics') renderAnalytics();
    });
  });

  // ---------- pill groups ----------
  $$('.pill-group').forEach((group) => {
    group.addEventListener('click', (e) => {
      const btn = e.target.closest('.pill');
      if (!btn) return;
      const buttons = $$('.pill', group);
      buttons.forEach((b) => b.classList.toggle('active', b === btn));
      group.querySelector('input[type=hidden]').value = btn.dataset.value;
    });
  });
  function setPill(group, value) {
    const root = document.querySelector(`.pill-group[data-pill="${group}"]`);
    if (!root) return;
    $$('.pill', root).forEach((b) => b.classList.toggle('active', b.dataset.value === value));
    root.querySelector('input[type=hidden]').value = value || '';
  }

  // ---------- form ----------
  const form = $('#entry-form');
  form.querySelector('input[name=date]').value = todayStr();

  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const fd = new FormData(form);
    const data = Object.fromEntries(fd.entries());
    if (!data.name?.trim()) {
      toast('Name is required');
      return;
    }
    if (!data.date) data.date = todayStr();
    data.dealValue = Number(data.dealValue) || 0;
    data.cashCollected = Number(data.cashCollected) || 0;

    if (state.editingId) {
      const i = state.entries.findIndex((x) => x.id === state.editingId);
      if (i !== -1) state.entries[i] = { ...state.entries[i], ...data };
      toast('Entry updated');
      state.editingId = null;
      $('#submit-btn').textContent = 'Add entry';
    } else {
      state.entries.unshift({ id: uid(), createdAt: Date.now(), ...data });
      toast('Entry added');
    }
    save();
    resetForm();
    renderAll();
  });

  $('#reset-form').addEventListener('click', () => {
    state.editingId = null;
    $('#submit-btn').textContent = 'Add entry';
    setTimeout(() => {
      form.querySelector('input[name=date]').value = todayStr();
      ['device', 'showed', 'outcome'].forEach((g) => setPill(g, ''));
    }, 0);
  });

  function resetForm() {
    form.reset();
    form.querySelector('input[name=date]').value = todayStr();
    ['device', 'showed', 'outcome'].forEach((g) => setPill(g, ''));
  }

  function fillForm(entry) {
    Object.entries(entry).forEach(([k, v]) => {
      const el = form.elements[k];
      if (el && 'value' in el) el.value = v ?? '';
    });
    setPill('device', entry.device || '');
    setPill('showed', entry.showed || '');
    setPill('outcome', entry.outcome || '');
    state.editingId = entry.id;
    $('#submit-btn').textContent = 'Save changes';
    form.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  // ---------- filters ----------
  $('#search').addEventListener('input', (e) => {
    state.search = e.target.value.toLowerCase();
    renderTable();
  });
  $('#filter-outcome').addEventListener('change', (e) => {
    state.filterOutcome = e.target.value;
    renderTable();
  });
  $('#filter-device').addEventListener('change', (e) => {
    state.filterDevice = e.target.value;
    renderTable();
  });
  $('#range').addEventListener('change', (e) => {
    state.range = e.target.value;
    renderAnalytics();
  });
  $('#group-by').addEventListener('change', (e) => {
    state.groupBy = e.target.value;
    renderAnalytics();
  });

  // ---------- rendering ----------
  function filteredEntries() {
    const q = state.search;
    return state.entries.filter((e) => {
      if (state.filterOutcome && e.outcome !== state.filterOutcome) return false;
      if (state.filterDevice && e.device !== state.filterDevice) return false;
      if (q) {
        const hay = `${e.name} ${e.email} ${e.phone} ${e.notes} ${e.setter} ${e.closer} ${e.offer} ${e.source}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }

  function renderTable() {
    const rows = filteredEntries();
    const tbody = $('#entries-table tbody');
    tbody.innerHTML = rows
      .map((e) => {
        const contact = [e.email, e.phone].filter(Boolean).join('<br>');
        return `
          <tr data-id="${e.id}">
            <td>${escapeHtml(e.date || '')}</td>
            <td><strong>${escapeHtml(e.name || '')}</strong>${e.source ? `<br><span class="muted">${escapeHtml(e.source)}</span>` : ''}</td>
            <td>${contact || '<span class="muted">—</span>'}</td>
            <td>${escapeHtml(e.closer || '')}${e.setter ? `<br><span class="muted">set: ${escapeHtml(e.setter)}</span>` : ''}</td>
            <td>${escapeHtml(e.offer || '')}</td>
            <td>${e.device ? `<span class="tag ${e.device.toLowerCase()}">${escapeHtml(e.device)}</span>` : '<span class="muted">—</span>'}</td>
            <td>${e.showed ? `<span class="tag ${e.showed}">${showedLabel(e.showed)}</span>` : '<span class="muted">—</span>'}</td>
            <td>${e.outcome ? `<span class="tag ${e.outcome}">${outcomeLabel(e.outcome)}</span>` : '<span class="muted">—</span>'}</td>
            <td class="num">${e.dealValue ? fmtMoney(e.dealValue) : '—'}</td>
            <td class="num">${e.cashCollected ? fmtMoney(e.cashCollected) : '—'}</td>
            <td>${e.notes ? escapeHtml(e.notes).slice(0, 120) + (e.notes.length > 120 ? '…' : '') : '<span class="muted">—</span>'}</td>
            <td class="row-actions">
              <button class="icon-btn edit" title="Edit">✎</button>
              <button class="icon-btn del" title="Delete">✕</button>
            </td>
          </tr>`;
      })
      .join('');

    $('#empty').style.display = rows.length ? 'none' : 'block';
    $('#entry-count').textContent = rows.length ? `· ${rows.length} of ${state.entries.length}` : '';

    tbody.querySelectorAll('tr').forEach((tr) => {
      const id = tr.dataset.id;
      tr.querySelector('.edit').addEventListener('click', () => {
        const entry = state.entries.find((x) => x.id === id);
        if (entry) fillForm(entry);
      });
      tr.querySelector('.del').addEventListener('click', () => {
        if (!confirm('Delete this entry?')) return;
        state.entries = state.entries.filter((x) => x.id !== id);
        save();
        renderAll();
        toast('Entry deleted');
      });
    });

    refreshDatalists();
  }

  function showedLabel(v) {
    return { yes: 'Showed', no: 'No-show', reschedule: 'Resched' }[v] || v;
  }
  function outcomeLabel(v) {
    return { closed: 'Closed', followup: 'Follow-up', lost: 'Lost', pending: 'Pending' }[v] || v;
  }

  function refreshDatalists() {
    const setters = new Set(), closers = new Set();
    state.entries.forEach((e) => { if (e.setter) setters.add(e.setter); if (e.closer) closers.add(e.closer); });
    $('#setter-list').innerHTML = [...setters].map((s) => `<option value="${escapeHtml(s)}">`).join('');
    $('#closer-list').innerHTML = [...closers].map((s) => `<option value="${escapeHtml(s)}">`).join('');
  }

  // ---------- analytics ----------
  function inRange(dateStr) {
    if (!dateStr) return false;
    if (state.range === 'all') return true;
    const d = new Date(dateStr);
    const now = new Date();
    if (state.range === 'mtd') return d.getFullYear() === now.getFullYear() && d.getMonth() === now.getMonth();
    if (state.range === 'ytd') return d.getFullYear() === now.getFullYear();
    const days = Number(state.range);
    const cutoff = new Date();
    cutoff.setDate(cutoff.getDate() - days);
    cutoff.setHours(0, 0, 0, 0);
    return d >= cutoff;
  }

  function computeStats(entries) {
    const leads = entries.length;
    const shows = entries.filter((e) => e.showed === 'yes').length;
    const closes = entries.filter((e) => e.outcome === 'closed').length;
    const revenue = entries.reduce((s, e) => s + (Number(e.dealValue) || 0), 0);
    const cash = entries.reduce((s, e) => s + (Number(e.cashCollected) || 0), 0);
    const showRate = leads ? (shows / leads) * 100 : 0;
    const closeRate = shows ? (closes / shows) * 100 : 0;
    const leadClose = leads ? (closes / leads) * 100 : 0;
    const cashPct = revenue ? (cash / revenue) * 100 : 0;
    const aov = closes ? revenue / closes : 0;
    const cashPerCall = leads ? cash / leads : 0;
    const cashPerShow = shows ? cash / shows : 0;
    return { leads, shows, closes, revenue, cash, showRate, closeRate, leadClose, cashPct, aov, cashPerCall, cashPerShow };
  }

  function renderAnalytics() {
    const scope = state.entries.filter((e) => inRange(e.date));
    const s = computeStats(scope);

    $('#kpi-leads').textContent = s.leads;
    $('#kpi-shows').textContent = s.shows;
    $('#kpi-show-rate').textContent = fmtPct(s.showRate);
    $('#kpi-closes').textContent = s.closes;
    $('#kpi-close-rate').textContent = fmtPct(s.closeRate);
    $('#kpi-lead-close').textContent = fmtPct(s.leadClose);
    $('#kpi-revenue').textContent = fmtMoney(s.revenue);
    $('#kpi-cash').textContent = fmtMoney(s.cash);
    $('#kpi-cash-pct').textContent = fmtPct(s.cashPct);
    $('#kpi-aov').textContent = fmtMoney(s.aov);
    $('#kpi-cash-per-call').textContent = fmtMoney(s.cashPerCall);
    $('#kpi-cash-per-show').textContent = fmtMoney(s.cashPerShow);

    renderBars('#device-breakdown', groupCount(scope, 'device'));
    renderBars('#outcome-breakdown', groupCount(scope, 'outcome', outcomeLabel));

    renderBreakdown(scope);
    renderTrend(scope);
  }

  function groupCount(entries, key, labelFn) {
    const map = new Map();
    entries.forEach((e) => {
      const k = e[key] || 'Unknown';
      map.set(k, (map.get(k) || 0) + 1);
    });
    const total = entries.length;
    return [...map.entries()]
      .sort((a, b) => b[1] - a[1])
      .map(([k, v]) => ({
        label: labelFn ? labelFn(k) : k,
        value: v,
        pct: total ? (v / total) * 100 : 0,
      }));
  }

  function renderBars(sel, rows) {
    const el = $(sel);
    if (!rows.length) {
      el.innerHTML = '<div class="empty">No data.</div>';
      return;
    }
    el.innerHTML = rows
      .map(
        (r) => `
      <div class="bar-row">
        <div>${escapeHtml(r.label)}</div>
        <div class="bar-track"><div class="bar-fill" style="width:${r.pct}%"></div></div>
        <div class="num">${r.value} · ${fmtPct(r.pct)}</div>
      </div>`
      )
      .join('');
  }

  function renderBreakdown(scope) {
    const key = state.groupBy;
    const tbody = $('#breakdown-table tbody');
    const empty = $('#breakdown-empty');
    $('#breakdown-label').textContent = key === 'none' ? '' : `· grouped by ${key}`;

    if (key === 'none') {
      tbody.innerHTML = '';
      empty.style.display = 'block';
      empty.textContent = 'Pick a grouping to see a breakdown.';
      return;
    }

    const groups = new Map();
    scope.forEach((e) => {
      const k = e[key] || 'Unknown';
      if (!groups.has(k)) groups.set(k, []);
      groups.get(k).push(e);
    });

    if (!groups.size) {
      tbody.innerHTML = '';
      empty.style.display = 'block';
      empty.textContent = 'No data in this range.';
      return;
    }
    empty.style.display = 'none';

    const rows = [...groups.entries()]
      .map(([k, arr]) => [k, computeStats(arr)])
      .sort((a, b) => b[1].cash - a[1].cash);

    tbody.innerHTML = rows
      .map(
        ([k, s]) => `
      <tr>
        <td><strong>${escapeHtml(k)}</strong></td>
        <td class="num">${s.leads}</td>
        <td class="num">${s.shows}</td>
        <td class="num">${fmtPct(s.showRate)}</td>
        <td class="num">${s.closes}</td>
        <td class="num">${fmtPct(s.closeRate)}</td>
        <td class="num">${fmtMoney(s.revenue)}</td>
        <td class="num">${fmtMoney(s.cash)}</td>
        <td class="num">${fmtPct(s.cashPct)}</td>
        <td class="num">${fmtMoney(s.aov)}</td>
      </tr>`
      )
      .join('');
  }

  function renderTrend(scope) {
    const el = $('#trend');
    if (!scope.length) {
      el.innerHTML = '<div class="empty">No data in this range.</div>';
      return;
    }
    const byDay = new Map();
    scope.forEach((e) => {
      if (!e.date) return;
      byDay.set(e.date, (byDay.get(e.date) || 0) + (Number(e.cashCollected) || 0));
    });
    if (!byDay.size) {
      el.innerHTML = '<div class="empty">No cash collected in this range.</div>';
      return;
    }
    const sorted = [...byDay.entries()].sort((a, b) => a[0].localeCompare(b[0]));
    const max = Math.max(...sorted.map(([, v]) => v), 1);
    el.innerHTML = sorted
      .map(
        ([d, v]) =>
          `<div class="trend-bar" style="height:${(v / max) * 100}%" data-label="${escapeHtml(d)}: ${fmtMoney(v)}"></div>`
      )
      .join('');
  }

  // ---------- CSV ----------
  const CSV_COLS = [
    'date', 'name', 'email', 'phone', 'setter', 'closer', 'offer', 'source',
    'device', 'showed', 'outcome', 'dealValue', 'cashCollected', 'paymentPlan', 'notes',
  ];

  function toCsv(rows) {
    const header = CSV_COLS.join(',');
    const body = rows
      .map((r) =>
        CSV_COLS.map((c) => {
          const v = r[c] ?? '';
          const s = String(v).replace(/"/g, '""');
          return /[",\n]/.test(s) ? `"${s}"` : s;
        }).join(',')
      )
      .join('\n');
    return header + '\n' + body;
  }

  function parseCsv(text) {
    const rows = [];
    let cur = [], field = '', inQ = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (inQ) {
        if (c === '"' && text[i + 1] === '"') { field += '"'; i++; }
        else if (c === '"') inQ = false;
        else field += c;
      } else {
        if (c === '"') inQ = true;
        else if (c === ',') { cur.push(field); field = ''; }
        else if (c === '\n') { cur.push(field); rows.push(cur); cur = []; field = ''; }
        else if (c === '\r') { /* skip */ }
        else field += c;
      }
    }
    if (field.length || cur.length) { cur.push(field); rows.push(cur); }
    if (!rows.length) return [];
    const header = rows.shift().map((h) => h.trim());
    return rows
      .filter((r) => r.some((v) => v && v.trim()))
      .map((r) => Object.fromEntries(header.map((h, i) => [h, r[i] ?? ''])));
  }

  $('#export-csv').addEventListener('click', () => {
    if (!state.entries.length) return toast('Nothing to export');
    const blob = new Blob([toCsv(state.entries)], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `win-academy-sales-${todayStr()}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  });

  $('#import-csv').addEventListener('change', async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const text = await file.text();
    const rows = parseCsv(text);
    if (!rows.length) return toast('CSV looks empty');
    const imported = rows.map((r) => ({
      id: uid(),
      createdAt: Date.now(),
      date: r.date || '',
      name: r.name || '',
      email: r.email || '',
      phone: r.phone || '',
      setter: r.setter || '',
      closer: r.closer || '',
      offer: r.offer || '',
      source: r.source || '',
      device: r.device || '',
      showed: (r.showed || '').toLowerCase(),
      outcome: (r.outcome || '').toLowerCase(),
      dealValue: Number(r.dealValue) || 0,
      cashCollected: Number(r.cashCollected) || 0,
      paymentPlan: r.paymentPlan || '',
      notes: r.notes || '',
    }));
    state.entries = imported.concat(state.entries);
    save();
    renderAll();
    toast(`Imported ${imported.length} row(s)`);
    e.target.value = '';
  });

  // ---------- init ----------
  function renderAll() {
    renderTable();
    renderAnalytics();
  }

  renderAll();
})();
