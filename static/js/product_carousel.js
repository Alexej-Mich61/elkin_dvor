// Автопрокрутка каруселей товаров на главной: раз в несколько секунд листает
// ленту то вправо, то влево (ping-pong), показывая, что её можно скроллить.
// Ручное взаимодействие (касание, колесо мыши, наведение) ставит автопрокрутку
// на паузу. Скрипт подключается обычным тегом в body — до старта Alpine.js,
// чтобы успеть зарегистрировать компонент по событию alpine:init.
document.addEventListener('alpine:init', () => {
    Alpine.data('productCarousel', () => ({
        timer: null,
        resumeTimer: null,
        direction: 1,

        init() {
            // Уважаем prefers-reduced-motion: без автопрокрутки.
            if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
            this.start();
            this.$el.addEventListener('pointerdown', () => this.pause(8000));
            this.$el.addEventListener('wheel', () => this.pause(8000), { passive: true });
            this.$el.addEventListener('mouseenter', () => this.pause());
            this.$el.addEventListener('mouseleave', () => this.pause(1500));
        },

        destroy() {
            clearInterval(this.timer);
            clearTimeout(this.resumeTimer);
        },

        start() {
            if (this.timer) return;
            this.timer = setInterval(() => this.step(), 4000);
        },

        // Пауза; с resumeAfter — автовозобновление через указанное число мс.
        pause(resumeAfter) {
            clearInterval(this.timer);
            this.timer = null;
            clearTimeout(this.resumeTimer);
            this.resumeTimer = resumeAfter ? setTimeout(() => this.start(), resumeAfter) : null;
        },

        step() {
            const track = this.$refs.track;
            // Скрытая вкладка каталога (x-show) — не крутим.
            if (!track || track.offsetParent === null) return;
            const maxScroll = track.scrollWidth - track.clientWidth;
            // Всё помещается в ширину — крутить нечего.
            if (maxScroll <= 5) return;
            // Крайние позиции — снап-точки первой карточки и конца ленты
            // (scrollLeft у левого края равен отступу первой карточки, не 0).
            const first = track.firstElementChild;
            const startPos = first ? first.offsetLeft : 0;
            if (track.scrollLeft >= maxScroll - 5) this.direction = -1;
            else if (track.scrollLeft <= startPos + 5) this.direction = 1;
            // Шаг — одна карточка (ширина + gap), чтобы снап ложился ровно.
            const gap = first ? parseFloat(getComputedStyle(track).columnGap) || 0 : 0;
            const step = first ? first.getBoundingClientRect().width + gap : 300;
            track.scrollBy({ left: step * this.direction, behavior: 'smooth' });
        },
    }));
});
