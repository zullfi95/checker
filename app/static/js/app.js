/* ================================================================
   ЧЕКЕР — app.js
   Классы CSS: navy/teal/surface theme
   ================================================================ */

// --- Маппинги ---
const TOPIC_MAP = {
  deposit: 'Депозит', withdrawal: 'Вывод', account: 'Аккаунт',
  bonus: 'Бонусы', betting: 'Ставки', routing: 'Маршрутизация', general: 'Общий'
};
const INPUT_MAP  = { text: 'Текст', file: 'Файл', screenshot: 'Скриншот' };
const CRITERIA_MAP = {
  dialogue_structure:     'Структура диалога',
  request_clarification:  'Прояснение запроса',
  response_quality:       'Качество ответа',
  objection_handling:     'Работа с возражениями',
  communication_quality:  'Грамотность и вежливость',
  program_usage:          'Работа с программами',
  critical_errors:        'Критические ошибки',
};
const ANNO_ICONS  = { error: '🔴', warning: '⚠️', info: 'ℹ️' };
const ANNO_BADGES = {
  error:   { cls: 'err',  label: 'Ошибка' },
  warning: { cls: 'warn', label: 'Замечание' },
  info:    { cls: 'info', label: 'Инфо' },
};

// Цветовые классы по шкале оценок (под CSS: score-red / score-orange / score-green)
function scoreColorKey(s) {
  if (s < 4) return 'red';
  if (s < 7) return 'orange';
  return 'green';
}
function scoreCircleClass(s)  { return 'score-circle score-' + scoreColorKey(s); }
function scoreBadgeCssClass(s){ return 'score-badge score-'  + scoreColorKey(s); }
function criterionScoreClass(s){ return 'crit-score score-'  + scoreColorKey(s); }

// Цвет прогресс-бара критерия (hex inline, т.к. в CSS нет отдельных bar-* классов)
function barColor(s) {
  if (s < 4) return '#ef4444';
  if (s < 7) return '#f97316';
  return '#22c55e';
}

// --- Состояние ---
let activeTab   = 'text';
let currentPage = 1;

// ================================================================
// ПЕРЕКЛЮЧЕНИЕ ТАБОВ
// ================================================================
function switchTab(tab) {
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
  document.getElementById('tab-' + tab)?.classList.add('active');
  document.getElementById('content-' + tab)?.classList.add('active');
  activeTab = tab;
  hideError();
}

// ================================================================
// ВЫБОР ФАЙЛОВ
// ================================================================
function onFileSelected(input) {
  const label = document.getElementById('fileLabel');
  if (label) label.textContent = input.files.length ? '✓ ' + input.files[0].name : '';
}
function onScreenshotSelected(input) {
  const label = document.getElementById('screenshotLabel');
  if (label) label.textContent = input.files.length ? '✓ ' + input.files[0].name : '';
}

function initDropZone(zoneId, inputId, labelId) {
  const zone  = document.getElementById(zoneId);
  const input = document.getElementById(inputId);
  if (!zone) return;
  ['dragenter','dragover'].forEach(ev => zone.addEventListener(ev, e => { e.preventDefault(); zone.classList.add('drag-over'); }));
  ['dragleave','drop'].forEach(ev => zone.addEventListener(ev, e => { e.preventDefault(); zone.classList.remove('drag-over'); }));
  zone.addEventListener('drop', e => {
    const file = e.dataTransfer?.files[0];
    if (!file) return;
    const dt = new DataTransfer(); dt.items.add(file); input.files = dt.files;
    const lbl = document.getElementById(labelId);
    if (lbl) lbl.textContent = '✓ ' + file.name;
  });
}

// ================================================================
// ЗАПУСК ПРОВЕРКИ
// ================================================================
async function startCheck() {
  if (activeTab === 'text')       await submitText();
  else if (activeTab === 'file')  await submitFile();
  else                            await submitScreenshot();
}

async function submitText() {
  const text = (document.getElementById('dialogueText')?.value ?? '').trim();
  if (text.length < 10) { showError('Введите текст диалога (минимум 10 символов)'); return; }
  await runCheck('/api/check/text', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ dialogue_text: text }),
  });
}

async function submitFile() {
  const input = document.getElementById('fileInput');
  if (!input?.files.length) { showError('Выберите файл для загрузки'); return; }
  const fd = new FormData(); fd.append('file', input.files[0]);
  await runCheck('/api/check/file', { method: 'POST', body: fd });
}

async function submitScreenshot() {
  const input = document.getElementById('screenshotInput');
  if (!input?.files.length) { showError('Выберите скриншот для загрузки'); return; }
  const fd = new FormData(); fd.append('file', input.files[0]);
  await runCheck('/api/check/screenshot', { method: 'POST', body: fd });
}

async function runCheck(url, fetchOptions) {
  setLoading(true);
  hideError();
  hideResult();
  try {
    const resp = await fetch(url, fetchOptions);
    if (!resp.ok) {
      let msg = `Ошибка сервера (${resp.status})`;
      try {
        const err = await resp.json();
        msg = err.detail || err.message || msg;
      } catch (_) {
        const txt = await resp.text();
        if (txt && txt.length < 300) msg = txt;
      }
      showError(msg);
      return;
    }
    const data = await resp.json();
    renderResult(data);
  } catch (err) {
    showError('Ошибка сети: ' + err.message);
  } finally {
    setLoading(false);
  }
}

// ================================================================
// РЕНДЕР РЕЗУЛЬТАТА
// ================================================================
function renderResult(data) {
  const panel = document.getElementById('resultPanel');
  if (!panel) return;
  panel.style.display = 'block';
  setTimeout(() => panel.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50);

  // Оценка
  const score = data.overall_score ?? 0;
  const scoreEl  = document.getElementById('scoreValue');
  const circleEl = document.getElementById('scoreCircle');
  if (scoreEl)  scoreEl.textContent = score.toFixed(1);
  if (circleEl) circleEl.className  = scoreCircleClass(score);

  // Метаданные
  const topicEl = document.getElementById('topicBadge');
  const inputEl = document.getElementById('inputTypeBadge');
  if (topicEl) topicEl.textContent = TOPIC_MAP[data.dialogue_type] ?? data.dialogue_type;
  if (inputEl) inputEl.textContent = INPUT_MAP[data.input_type]    ?? data.input_type;

  // Резюме
  const summEl = document.getElementById('scoreSummary');
  if (summEl) summEl.textContent = data.summary ?? '';

  // Регламенты
  const regEl = document.getElementById('regulationsUsed');
  if (regEl) {
    if (data.regulations_used?.length) {
      regEl.innerHTML = data.regulations_used
        .map(r => `<span>${escHtml(r)}</span>`).join('');
    } else {
      regEl.innerHTML = '';
    }
  }

  // Критерии
  renderCriteria(data.criteria ?? {}, 'criteriaGrid');

  // Аннотированный чат
  renderChat(data.messages ?? [], data.annotations ?? [], 'chatContainer');

  // Рекомендации
  const recs        = data.recommendations ?? [];
  const recsSection = document.getElementById('recsSection');
  const recsList    = document.getElementById('recsList');
  if (recsSection && recsList) {
    if (recs.length) {
      recsList.innerHTML  = recs.map(r => `<li>${escHtml(r)}</li>`).join('');
      recsSection.style.display = 'block';
    } else {
      recsSection.style.display = 'none';
    }
  }
}

// ================================================================
// КРИТЕРИИ
// ================================================================
function renderCriteria(criteria, gridId) {
  const grid = document.getElementById(gridId);
  if (!grid) return;
  grid.innerHTML = '';

  const order = ['dialogue_structure', 'request_clarification', 'response_quality', 'objection_handling', 'communication_quality', 'program_usage', 'critical_errors'];
  order.forEach(key => {
    const c = criteria[key];
    if (!c) return;
    const score = c.score ?? 0;
    const pct   = Math.round((score / 10) * 100);
    const card  = document.createElement('div');
    card.className = 'criterion-card' + (key === 'critical_errors' && score === 0 ? ' crit-danger' : '');
    card.innerHTML = `
      <div class="crit-name">${CRITERIA_MAP[key] ?? key}</div>
      <div class="${criterionScoreClass(score)}">${score.toFixed(1)}</div>
      <div class="crit-bar">
        <div class="crit-bar-fill" style="width:${pct}%;background:${barColor(score)}"></div>
      </div>
      <div class="crit-details">${escHtml(c.details ?? '')}</div>
    `;
    card.addEventListener('click', () => card.classList.toggle('expanded'));
    grid.appendChild(card);
  });
}

// ================================================================
// АННОТИРОВАННЫЙ ЧАТ
// ================================================================
function renderChat(messages, annotations, containerId) {
  const container = document.getElementById(containerId);
  if (!container) return;
  container.innerHTML = '';

  // Индекс аннотаций: message_index → [annotation, ...]
  const annoMap = {};
  annotations.forEach(a => {
    (annoMap[a.message_index] ??= []).push(a);
  });

  messages.forEach(msg => {
    const annos = annoMap[msg.index] ?? [];
    const hasAnno = annos.length > 0 && msg.role === 'operator';

    // Строка сообщения
    const row = document.createElement('div');
    // Если есть аннотации — operator-block для правильной раскладки
    if (hasAnno) {
      row.className = 'msg-row operator-block';
    } else {
      row.className = 'msg-row ' + (msg.role === 'operator' ? 'operator' : 'client');
    }

    // Role label
    const roleLabel = document.createElement('div');
    roleLabel.className = 'role-label';
    roleLabel.textContent = msg.role === 'operator' ? 'Оператор'
                          : msg.role === 'client'   ? 'Клиент' : '';

    // Пузырь
    const bubble = document.createElement('div');
    bubble.className = 'bubble ' + (msg.role === 'operator' ? 'bubble-operator' : 'bubble-client');
    bubble.textContent = msg.text;

    if (msg.timestamp) {
      const ts = document.createElement('span');
      ts.className = 'bubble-ts';
      ts.textContent = msg.timestamp;
      bubble.appendChild(ts);
    }

    row.appendChild(roleLabel);
    row.appendChild(bubble);
    container.appendChild(row);

    // Аннотации — сразу после сообщения оператора
    annos.forEach(a => {
      const badge = ANNO_BADGES[a.type] ?? { cls: 'info', label: 'Инфо' };
      const card = document.createElement('div');
      card.className = `annotation-card ann-${a.type}`;
      card.innerHTML = `
        <span class="ann-badge ${badge.cls}">${ANNO_ICONS[a.type] ?? '•'} ${badge.label}</span>
        <div class="ann-comment">${escHtml(a.comment)}</div>
        <div class="ann-regulation"><i class="bi bi-journal-text"></i> ${escHtml(a.regulation)}</div>
      `;
      container.appendChild(card);
    });
  });
}

// ================================================================
// ИСТОРИЯ
// ================================================================
async function loadHistory(page) {
  page = page ?? 1;
  currentPage = page;

  const spinner   = document.getElementById('historySpinner');
  const tableEl   = document.getElementById('historyTable');
  const emptyEl   = document.getElementById('emptyState');
  const pagination = document.getElementById('paginationRow');

  spinner  && (spinner.style.display   = 'flex');
  tableEl  && (tableEl.style.display   = 'none');
  emptyEl  && (emptyEl.style.display   = 'none');
  pagination && (pagination.style.display = 'none');

  try {
    const resp = await fetch(`/api/history?page=${page}&per_page=20`);
    const data = await resp.json();
    spinner && (spinner.style.display = 'none');

    if (!data.items?.length) {
      emptyEl && (emptyEl.style.display = 'block');
      return;
    }
    renderHistoryTable(data);
  } catch (err) {
    spinner && (spinner.style.display = 'none');
    if (emptyEl) {
      emptyEl.style.display = 'block';
      const sub = emptyEl.querySelector('.empty-sub');
      if (sub) sub.textContent = 'Ошибка загрузки: ' + err.message;
    }
  }
}

function renderHistoryTable(data) {
  const tableEl  = document.getElementById('historyTable');
  const tbody    = document.getElementById('historyBody');
  const pagination = document.getElementById('paginationRow');
  if (!tableEl || !tbody) return;

  tbody.innerHTML = '';
  const offset = (data.page - 1) * data.per_page;

  data.items.forEach((item, i) => {
    const dt      = new Date(item.created_at + 'Z');
    const dateStr = dt.toLocaleDateString('ru-RU') + ' '
                  + dt.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' });
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td>${offset + i + 1}</td>
      <td class="hist-cell-date">${escHtml(dateStr)}</td>
      <td><span class="hist-cell-type">${INPUT_MAP[item.input_type] ?? item.input_type}</span></td>
      <td>${escHtml(TOPIC_MAP[item.dialogue_type] ?? item.dialogue_type)}</td>
      <td><span class="${scoreBadgeCssClass(item.overall_score)}">${item.overall_score.toFixed(1)}</span></td>
      <td class="hist-cell-count">${item.annotation_count}</td>
      <td><button class="view-btn" onclick="showDetail('${escHtml(item.id)}')"><i class="bi bi-eye"></i> Подробнее</button></td>
    `;
    tbody.appendChild(tr);
  });

  tableEl.style.display = 'table';

  // Пагинация
  const totalPages = Math.ceil(data.total / data.per_page);
  if (pagination && totalPages > 1) {
    pagination.style.display = 'flex';
    const pi = document.getElementById('pageInfo');
    if (pi) pi.textContent = `Стр. ${data.page} из ${totalPages}`;
    const prevBtn = document.getElementById('prevBtn');
    const nextBtn = document.getElementById('nextBtn');
    if (prevBtn) prevBtn.disabled = data.page <= 1;
    if (nextBtn) nextBtn.disabled = data.page >= totalPages;
  }
}

// ================================================================
// ДЕТАЛИ В МОДАЛЬНОМ ОКНЕ
// ================================================================
async function showDetail(id) {
  const modalBody = document.getElementById('modalBody');
  if (!modalBody) return;
  modalBody.innerHTML = `<div class="loading-spinner"><div class="progress-spinner"></div> Загрузка...</div>`;

  const modalEl = document.getElementById('detailModal');
  const modal   = bootstrap.Modal.getOrCreateInstance(modalEl);
  modal.show();

  try {
    const resp = await fetch(`/api/history/${id}`);
    if (!resp.ok) throw new Error('Проверка не найдена');
    const data = await resp.json();

    const score = data.overall_score ?? 0;
    modalBody.innerHTML = '';

    // Шапка
    const header = document.createElement('div');
    header.className = 'detail-score-header';
    header.innerHTML = `
      <div class="${scoreCircleClass(score)} detail-score-circle">
        <span class="score-value" style="font-size:1.5rem">${score.toFixed(1)}</span>
        <span class="score-max">/10</span>
      </div>
      <div>
        <div class="detail-score-meta">
          <span class="topic-badge">${TOPIC_MAP[data.dialogue_type] ?? data.dialogue_type}</span>
          <span class="input-type-badge">${INPUT_MAP[data.input_type] ?? data.input_type}</span>
        </div>
        <p class="detail-score-summary">${escHtml(data.summary ?? '')}</p>
      </div>`;
    modalBody.appendChild(header);

    // Критерии
    const gridId = 'modalCriteriaGrid_' + Date.now();
    const gridWrap = document.createElement('div');
    gridWrap.className = 'criteria-grid';
    gridWrap.id = gridId;
    gridWrap.style.marginBottom = '1.5rem';
    modalBody.appendChild(gridWrap);
    renderCriteria(data.criteria ?? {}, gridId);

    // Раздел чата
    const chatLabel = document.createElement('div');
    chatLabel.className = 'section-label';
    chatLabel.innerHTML = '<i class="bi bi-chat-dots"></i> Аннотированный диалог';
    modalBody.appendChild(chatLabel);

    const chatId = 'modalChat_' + Date.now();
    const chatContainer = document.createElement('div');
    chatContainer.className = 'chat-container';
    chatContainer.id = chatId;
    chatContainer.style.marginBottom = '1.5rem';
    modalBody.appendChild(chatContainer);
    renderChat(data.messages ?? [], data.annotations ?? [], chatId);

    // Рекомендации
    const recs = data.recommendations ?? [];
    if (recs.length) {
      const recsLabel = document.createElement('div');
      recsLabel.className = 'section-label';
      recsLabel.innerHTML = '<i class="bi bi-lightbulb"></i> Рекомендации';
      const recsList = document.createElement('ol');
      recsList.className = 'recs-list';
      recsList.innerHTML = recs.map(r => `<li>${escHtml(r)}</li>`).join('');
      modalBody.appendChild(recsLabel);
      modalBody.appendChild(recsList);
    }

  } catch (err) {
    modalBody.innerHTML = `<div class="alert-error"><i class="bi bi-exclamation-triangle-fill"></i> ${escHtml(err.message)}</div>`;
  }
}

// ================================================================
// ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
// ================================================================
function setLoading(on) {
  const btn  = document.getElementById('checkBtn');
  const prog = document.getElementById('progressBlock');
  if (btn)  btn.disabled     = on;
  if (prog) prog.style.display = on ? 'flex' : 'none';

  if (on && prog) {
    const steps = prog.querySelectorAll('.progress-step');
    steps.forEach(s => s.classList.remove('active','done'));
    if (steps[0]) {
      steps[0].classList.add('active');
      setTimeout(() => {
        steps[0]?.classList.replace('active','done');
        steps[1]?.classList.add('active');
      }, 2800);
    }
  }
}

function showError(msg)  {
  const el   = document.getElementById('errorBlock');
  const msgEl = document.getElementById('errorMsg');
  if (el)   el.style.display   = 'flex';
  if (msgEl) msgEl.textContent = msg;
}
function hideError()  { const el = document.getElementById('errorBlock');  if (el) el.style.display = 'none'; }
function hideResult() { const el = document.getElementById('resultPanel'); if (el) el.style.display = 'none'; }
function resetForm()  {
  hideResult();
  const ta = document.getElementById('dialogueText');
  if (ta) ta.value = '';
  window.scrollTo({ top: 0, behavior: 'smooth' });
}

function escHtml(str) {
  return String(str ?? '')
    .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
    .replace(/"/g,'&quot;').replace(/'/g,'&#39;');
}

// ================================================================
// INIT
// ================================================================
document.addEventListener('DOMContentLoaded', () => {
  initDropZone('fileDropZone',       'fileInput',       'fileLabel');
  initDropZone('screenshotDropZone', 'screenshotInput', 'screenshotLabel');
  if (document.getElementById('historyBody')) loadHistory(1);
});
