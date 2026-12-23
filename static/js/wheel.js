/**
 * Барабан выбора значения — как в будильнике iPhone.
 * Список прокручивается с привязкой к строкам (CSS scroll-snap), строки вне центра
 * поворачиваются и бледнеют. Недоступные значения зачёркнуты, выбрать их можно,
 * но форма покажет, что время занято.
 *
 *   const w = new Wheel(element, { items: [{ value: 0, label: '00', disabled: false }], value: 0, onChange: v => {} });
 *   w.setItems(items); w.setValue(v);
 */
(function () {
  const ITEM_H = 40;
  const VISIBLE = 5;
  const PAD = ITEM_H * Math.floor(VISIBLE / 2);

  class Wheel {
    constructor(root, { items, value, onChange, label }) {
      this.root = root;
      this.items = items;
      this.value = value;
      this.onChange = onChange || (() => {});
      root.classList.add('wheel');
      root.setAttribute('role', 'listbox');
      root.setAttribute('tabindex', '0');
      if (label) root.setAttribute('aria-label', label);
      root.innerHTML = '<div class="wheel__band"></div><div class="wheel__list"></div>';
      this.list = root.querySelector('.wheel__list');
      this.list.style.paddingBlock = PAD + 'px';
      this.list.addEventListener('scroll', () => this.onScroll(), { passive: true });
      root.addEventListener('keydown', (e) => this.onKey(e));
      this.render();
      requestAnimationFrame(() => this.scrollToValue(false));
    }

    render() {
      this.list.innerHTML = '';
      this.items.forEach((item, i) => {
        const el = document.createElement('div');
        el.className = 'wheel__item' + (item.disabled ? ' is-disabled' : '');
        el.textContent = item.label;
        el.setAttribute('role', 'option');
        el.addEventListener('click', () => this.list.scrollTo({ top: i * ITEM_H, behavior: 'smooth' }));
        this.list.appendChild(el);
      });
      this.paint();
    }

    index() {
      return Math.max(0, this.items.findIndex((it) => it.value === this.value));
    }

    scrollToValue(smooth) {
      this.list.scrollTo({ top: this.index() * ITEM_H, behavior: smooth ? 'smooth' : 'auto' });
      this.paint();
    }

    /** Поворот строк, как у цилиндра. */
    paint() {
      const pos = this.list.scrollTop / ITEM_H;
      [...this.list.children].forEach((el, i) => {
        const d = pos - i;
        const a = Math.min(3, Math.abs(d));
        el.style.transform = `perspective(400px) rotateX(${d * 22}deg) scale(${1 - a * 0.06})`;
        el.style.opacity = String(1 - a * 0.28);
      });
    }

    onScroll() {
      cancelAnimationFrame(this.raf);
      this.raf = requestAnimationFrame(() => this.paint());
      clearTimeout(this.settle);
      this.settle = setTimeout(() => {
        const i = Math.min(this.items.length - 1, Math.max(0, Math.round(this.list.scrollTop / ITEM_H)));
        const v = this.items[i].value;
        if (v !== this.value) {
          this.value = v;
          if (navigator.vibrate) navigator.vibrate(5);
          this.onChange(v);
        }
      }, 120);
    }

    onKey(e) {
      const i = this.index();
      if (e.key === 'ArrowDown' && i < this.items.length - 1) this.setValue(this.items[i + 1].value, true);
      else if (e.key === 'ArrowUp' && i > 0) this.setValue(this.items[i - 1].value, true);
      else return;
      e.preventDefault();
    }

    setItems(items) {
      const sameLabels = items.length === this.items.length && items.every((it, i) => it.label === this.items[i].label);
      this.items = items;
      if (sameLabels) {
        [...this.list.children].forEach((el, i) => el.classList.toggle('is-disabled', !!items[i].disabled));
      } else {
        this.render();
        this.scrollToValue(false);
      }
    }

    setValue(v, notify) {
      if (v === this.value) return;
      this.value = v;
      this.scrollToValue(true);
      if (notify) this.onChange(v);
    }
  }

  window.Wheel = Wheel;
})();
