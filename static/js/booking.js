/**
 * Форма брони: выбор мест, тарифа, даты и времени барабанами.
 * Занятое время приходит с сервера (/booking/api/seat/<n>/busy/), стоимость считает сервер
 * (/booking/api/seat/<n>/quote/). Окончательную проверку правил тоже делает сервер при отправке.
 *
 * Все моменты времени считаются как смещение от полуночи по времени клуба,
 * которую присылает сервер, — поэтому часовой пояс браузера не важен.
 */
(function () {
  const cfg = JSON.parse(document.getElementById('booking-config').textContent);
  const STEP = 30 * 60 * 1000;
  const HOUR = 60 * 60 * 1000;
  const pad = (n) => String(n).padStart(2, '0');
  const $ = (id) => document.getElementById(id);

  const state = {
    seats: [cfg.seat],
    kind: 'hour',
    day: cfg.days[0].date,
    step: null,
    hours: 2,
    busy: [],
    service: [],
    now: Date.parse(cfg.now),
  };

  const dayInfo = () => cfg.days.find((d) => d.date === state.day);
  const midnight = () => Date.parse(dayInfo().midnight);
  const kindInfo = (k = state.kind) => cfg.kinds[k];

  /** Интервал брони, формула (6); для «Ночи» — с 22:00. */
  function interval(t, kind = state.kind, hours = state.hours) {
    const k = kindInfo(kind);
    const start = kind === 'night' ? midnight() + 22 * HOUR : t;
    const minutes = kind === 'hour' ? k.minutes * hours : k.minutes;
    return [start, start + minutes * 60 * 1000];
  }

  /** Свободны ли все выбранные места на интервале — формула (1). */
  function freeAt(t, kind = state.kind, hours = state.hours) {
    const [s, e] = interval(t, kind, hours);
    if (s < state.now) return false;
    if (state.seats.some((n) => state.service.includes(n))) return false;
    return !state.busy.some((b) => state.seats.includes(b.seat) && s < b.end && b.start < e);
  }

  function firstFree(kind = state.kind) {
    for (let i = 0; i < 48; i++) if (freeAt(midnight() + i * STEP, kind)) return i;
    return Math.max(0, Math.min(47, Math.ceil((state.now - midnight()) / STEP)));
  }

  const current = () => (state.step === null ? firstFree() : state.step);
  const chosenStart = () => (state.kind === 'night' ? midnight() + 22 * HOUR : midnight() + current() * STEP);

  // ── Барабаны ──
  const hoursWheel = new Wheel($('wheel-hours'), {
    label: 'Часы', items: [], value: 0,
    onChange: (h) => { state.step = h * 2 + (current() % 2); update(); },
  });
  const minutesWheel = new Wheel($('wheel-minutes'), {
    label: 'Минуты', items: [], value: 0,
    onChange: (m) => { state.step = Math.floor(current() / 2) * 2 + m; update(); },
  });
  const lengthWheel = new Wheel($('wheel-length'), {
    label: 'Длительность', value: state.hours,
    items: Array.from({ length: 12 }, (_, i) => ({ value: i + 1, label: `${i + 1} ч` })),
    onChange: (h) => { state.hours = h; update(); },
  });

  function refreshWheels() {
    const step = current();
    const h = Math.floor(step / 2);
    const m = step % 2;
    const base = midnight();
    hoursWheel.setItems(Array.from({ length: 24 }, (_, i) => ({
      value: i, label: pad(i), disabled: !freeAt(base + i * HOUR) && !freeAt(base + i * HOUR + STEP),
    })));
    minutesWheel.setItems([0, 1].map((v) => ({ value: v, label: v ? '30' : '00', disabled: !freeAt(base + h * HOUR + v * STEP) })));
    lengthWheel.setItems(Array.from({ length: 12 }, (_, i) => ({
      value: i + 1, label: `${i + 1} ч`, disabled: !freeAt(base + step * STEP, 'hour', i + 1),
    })));
    hoursWheel.setValue(h);
    minutesWheel.setValue(m);
  }

  // ── Отображение ──
  function rangeText(s, e) {
    const dayIndex = cfg.days.findIndex((d) => d.date === state.day);
    const label = dayIndex === 0 ? 'сегодня' : dayIndex === 1 ? 'завтра' : dayInfo().label;
    const t = (ms) => { const off = (ms - midnight()) / 60000; const mins = ((off % 1440) + 1440) % 1440; return `${pad(Math.floor(mins / 60))}:${pad(mins % 60)}`; };
    return `${label}, ${t(s)}–${t(e)}`;
  }

  let quoteTimer;
  function update() {
    const night = state.kind === 'night';
    $('night-block').hidden = !night;
    $('wheels-block').hidden = night;
    const hourly = state.kind === 'hour';
    $('wheel-length').hidden = !hourly;
    $('package-length').hidden = hourly;
    $('package-hours').textContent = `${kindInfo().minutes / 60} ч`;
    if (!night) refreshWheels();

    const start = chosenStart();
    const [s, e] = interval(start);
    const free = freeAt(start);
    $('range-text').textContent = rangeText(s, e);
    $('busy-badge').hidden = free;
    $('sum-seats').textContent = state.seats.join(', ');
    $('sum-kind').textContent = kindInfo().name;
    $('submit-btn').disabled = !free;

    // Скрытые поля формы — то, что уйдёт на сервер.
    const fields = { kind: state.kind, date: state.day, step: night ? 44 : current(), hours: state.hours };
    $('hidden-fields').innerHTML =
      state.seats.map((n) => `<input type="hidden" name="seats" value="${n}">`).join('') +
      Object.entries(fields).map(([k, v]) => `<input type="hidden" name="${k}" value="${v}">`).join('');

    clearTimeout(quoteTimer);
    quoteTimer = setTimeout(async () => {
      const q = new URLSearchParams({ seats: state.seats.join(','), ...fields });
      const res = await fetch(`${cfg.urls.quote}?${q}`);
      if (res.ok) {
        const data = await res.json();
        $('sum-price').textContent = `${data.total.toLocaleString('ru-RU')} ₽`;
        $('submit-btn').textContent = free ? `${cfg.submitLabel} · ${data.total.toLocaleString('ru-RU')} ₽` : 'Время занято';
      }
    }, 150);
  }

  async function loadBusy() {
    const res = await fetch(`${cfg.urls.busy}?date=${state.day}`);
    const data = await res.json();
    state.now = Date.parse(data.now);
    state.service = data.service;
    state.busy = data.busy.map((b) => ({ seat: b.seat, start: Date.parse(b.start), end: Date.parse(b.end) }));
  }

  /** При смене даты или тарифа сохраняем выбранное время, если оно свободно. */
  function keepOrFirst(kind = state.kind) {
    const step = current();
    state.step = freeAt(midnight() + step * STEP, kind) ? step : firstFree(kind);
  }

  function chips(containerId, attr, onPick) {
    const box = $(containerId);
    if (!box) return;
    box.addEventListener('click', (e) => {
      const btn = e.target.closest('.chip');
      if (!btn || btn.disabled) return;
      onPick(btn.dataset[attr], btn, box);
    });
  }
  const selectOne = (btn, box) => box.querySelectorAll('.chip').forEach((c) => c.classList.toggle('is-on', c === btn));

  chips('kind-chips', 'kind', (kind, btn, box) => { selectOne(btn, box); keepOrFirst(kind); state.kind = kind; update(); });
  chips('day-chips', 'day', async (day, btn, box) => {
    selectOne(btn, box);
    const step = current();
    state.day = day;
    await loadBusy();
    state.step = freeAt(midnight() + step * STEP) ? step : firstFree();
    update();
  });
  chips('seat-chips', 'seat', (n, btn) => {
    const num = Number(n);
    if (state.seats.includes(num)) {
      if (state.seats.length === 1) return;
      state.seats = state.seats.filter((x) => x !== num);
    } else state.seats = [...state.seats, num].sort((a, b) => a - b);
    btn.classList.toggle('is-on', state.seats.includes(num));
    update();
  });

  loadBusy().then(() => { state.step = firstFree(); update(); });
})();
