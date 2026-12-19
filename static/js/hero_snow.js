// Снегопад в hero-секции главной: белые хлопья на <canvas data-hero-snow>.
// Canvas лежит поверх фона и видео, но под текстом баннера (см. z-index
// в home.html). Экономия ресурсов:
//   - requestAnimationFrame с дельтой времени (пауза на скрытой вкладке — бесплатно);
//   - IntersectionObserver останавливает отрисовку, когда hero уехала за экран;
//   - devicePixelRatio ограничен 2 (на ретине 3x не тратим лишние пиксели);
//   - число хлопьев зависит от площади hero, потолок MAX_FLAKES;
//   - prefers-reduced-motion — снег не запускается вообще.
// Скрипт подключается обычным тегом в конце home.html; без JS канвас пуст.
(function () {
    function init() {
        var canvas = document.querySelector('canvas[data-hero-snow]');
        if (!canvas || canvas.dataset.snowReady) return;
        // Без наблюдателей или при запросе «меньше движения» не рисуем.
        if (!window.ResizeObserver || !window.IntersectionObserver) return;
        if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
        var ctx = canvas.getContext && canvas.getContext('2d');
        if (!ctx) return;
        canvas.dataset.snowReady = '1';

        var hero = canvas.parentElement;
        var AREA_PER_FLAKE = 9000;   // px² на один хлопья — чем больше, тем реже снег
        var MAX_FLAKES = 140;
        var flakes = [];
        var w = 0;
        var h = 0;
        var raf = 0;
        var last = 0;

        // Хлопья: радиус 1–3.6 px, скорость растёт с размером, покачивание —
        // синусоида вокруг базовой x с амплитудой 6–22 px, лёгкая непрозрачность.
        function makeFlake(anywhere) {
            var r = 1 + Math.random() * 2.6;
            return {
                x: Math.random() * w,
                y: anywhere ? Math.random() * h : -r * 2,
                r: r,
                speed: 18 + r * 14,        // px/с
                sway: 6 + Math.random() * 16,
                phase: Math.random() * 6.28,
                alpha: 0.65 + Math.random() * 0.35,
            };
        }

        function resize() {
            var nw = hero.clientWidth;
            var nh = hero.clientHeight;
            if (!nw || !nh) return;
            // При ресайзе сохраняем относительные позиции — снег не «прыгает».
            if (w && h) flakes.forEach(function (f) {
                f.x *= nw / w;
                f.y *= nh / h;
            });
            w = nw;
            h = nh;
            var dpr = Math.min(window.devicePixelRatio || 1, 2);
            canvas.width = w * dpr;
            canvas.height = h * dpr;
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            ctx.fillStyle = '#fff';
            var count = Math.min(MAX_FLAKES, Math.round(w * h / AREA_PER_FLAKE));
            while (flakes.length < count) flakes.push(makeFlake(true));
            flakes.length = count;
        }

        function frame(now) {
            // dt ограничена: после вкладки, свёрнутой на пару минут, хлопья
            // не проваливаются разом, а продолжают с того же места.
            var dt = Math.min((now - last) / 1000, 0.05);
            last = now;
            ctx.clearRect(0, 0, w, h);
            flakes.forEach(function (f, i) {
                f.y += f.speed * dt;
                f.phase += dt;
                // Ушёл за нижний край — пересоздаём над верхним.
                if (f.y > h + f.r * 2) {
                    flakes[i] = makeFlake(false);
                    return;
                }
                ctx.globalAlpha = f.alpha;
                ctx.beginPath();
                ctx.arc(f.x + Math.sin(f.phase) * f.sway, f.y, f.r, 0, 6.28);
                ctx.fill();
            });
            raf = requestAnimationFrame(frame);
        }

        new ResizeObserver(resize).observe(hero);
        new IntersectionObserver(function (entries) {
            cancelAnimationFrame(raf);
            raf = 0;
            if (entries[0].isIntersecting) {
                last = performance.now();
                raf = requestAnimationFrame(frame);
            }
        }).observe(hero);

        resize();
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
    else init();
})();
