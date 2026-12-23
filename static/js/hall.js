/**
 * Схема зала: раз в 30 секунд запрашивает статусы мест у сервера и перекрашивает места.
 * Статус «занято» в рабочей системе приходит из Gizmo, «забронировано» — из броней.
 */
(function () {
  const ICON = { free: 'desktop_windows', reserved: 'schedule', busy: 'sports_esports', service: 'build' };
  const NAME = { free: 'свободно', reserved: 'забронировано', busy: 'занято', service: 'на обслуживании' };

  async function refresh() {
    try {
      const res = await fetch(window.HALL_API);
      const data = await res.json();
      document.querySelectorAll('.seat[data-seat]').forEach((el) => {
        const status = data.seats[el.dataset.seat];
        if (!status) return;
        el.dataset.status = status;
        el.title = `Место ${el.dataset.seat}: ${NAME[status]}`;
        el.querySelector('.ms').textContent = ICON[status];
      });
      const t = new Date(data.updated);
      const label = document.getElementById('hall-updated');
      if (label) label.textContent = `Данные обновлены в ${t.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' })} · обновляются каждые 30 с`;
    } catch (e) {
      /* нет сети — попробуем в следующий раз */
    }
  }

  refresh();
  setInterval(refresh, 30000);
})();
