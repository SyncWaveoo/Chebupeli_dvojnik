/* Нефтяной фон: станки-качалки с настоящей кинематикой четырёхзвенника,
   силуэты вышек, дрейфующая пыль и зерно. Один requestAnimationFrame на страницу. */
(function (global) {
  'use strict';

  var П = {
    нефть: '#0C0D10', графит: '#16181D', сталь: '#3A4048',
    жёлтый: '#FFDB3D', янтарь: '#FF9500', лазурь: '#2F80ED',
    киноварь: '#FC4242', кость: '#F4F1E8'
  };

  var циклы = [];
  var запущен = false;

  function кадр(время) {
    for (var i = 0; i < циклы.length; i++) {
      var ц = циклы[i];
      if (ц.виден) ц.рисуй(время / 1000);
    }
    requestAnimationFrame(кадр);
  }

  function следить(полотно, объект) {
    циклы.push(объект);
    if ('IntersectionObserver' in global) {
      new IntersectionObserver(function (записи) {
        объект.виден = записи[0].isIntersecting;
      }, { threshold: 0.01 }).observe(полотно);
    }
    if (!запущен) { запущен = true; requestAnimationFrame(кадр); }
  }

  function размер(полотно) {
    var п = Math.min(global.devicePixelRatio || 1, 2);
    var ш = полотно.clientWidth || полотно.parentNode.clientWidth || 600;
    var в = полотно.clientHeight || 300;
    if (полотно.width !== Math.round(ш * п) || полотно.height !== Math.round(в * п)) {
      полотно.width = Math.round(ш * п);
      полотно.height = Math.round(в * п);
    }
    return { ш: ш, в: в, п: п };
  }

  /* Пересечение двух окружностей: плечо балансира b вокруг O и шатун L вокруг кривошипа K. */
  function плечо(O, K, b, L) {
    var dx = K.x - O.x, dy = K.y - O.y;
    var d = Math.hypot(dx, dy);
    if (d < 1e-6) return { x: O.x + b, y: O.y };
    d = Math.max(Math.abs(b - L) + 0.001, Math.min(b + L - 0.001, d));
    var a = (b * b - L * L + d * d) / (2 * d);
    var h = Math.sqrt(Math.max(0, b * b - a * a));
    var ux = dx / d, uy = dy / d;
    var x1 = O.x + a * ux - h * uy, y1 = O.y + a * uy + h * ux;
    var x2 = O.x + a * ux + h * uy, y2 = O.y + a * uy - h * ux;
    return y1 < y2 ? { x: x1, y: y1 } : { x: x2, y: y2 };
  }

  function качалка(ctx, x, y, масштаб, фаза, цвет, тень) {
    var O = { x: x, y: y - 92 * масштаб };
    var C = { x: x + 78 * масштаб, y: y - 26 * масштаб };
    var b = 62 * масштаб, a = 96 * масштаб, r = 22 * масштаб, L = 76 * масштаб;

    var K = { x: C.x + r * Math.cos(фаза), y: C.y + r * Math.sin(фаза) };
    var P = плечо(O, K, b, L);
    var ux = (P.x - O.x) / b, uy = (P.y - O.y) / b;
    var H = { x: O.x - a * ux, y: O.y - a * uy };

    ctx.save();
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.strokeStyle = цвет;
    ctx.fillStyle = цвет;

    /* основание */
    ctx.globalAlpha = тень ? 0.5 : 1;
    ctx.lineWidth = 3 * масштаб;
    ctx.beginPath();
    ctx.moveTo(x - 62 * масштаб, y);
    ctx.lineTo(x + 96 * масштаб, y);
    ctx.stroke();

    /* опора-пирамида */
    ctx.lineWidth = 3.4 * масштаб;
    ctx.beginPath();
    ctx.moveTo(x - 26 * масштаб, y);
    ctx.lineTo(O.x, O.y);
    ctx.lineTo(x + 24 * масштаб, y);
    ctx.stroke();
    ctx.lineWidth = 1.6 * масштаб;
    ctx.beginPath();
    ctx.moveTo(x - 15 * масштаб, y - 34 * масштаб);
    ctx.lineTo(x + 14 * масштаб, y - 34 * масштаб);
    ctx.moveTo(x - 26 * масштаб, y);
    ctx.lineTo(x + 14 * масштаб, y - 34 * масштаб);
    ctx.moveTo(x + 24 * масштаб, y);
    ctx.lineTo(x - 15 * масштаб, y - 34 * масштаб);
    ctx.stroke();

    /* кривошип и противовес */
    ctx.lineWidth = 2.6 * масштаб;
    ctx.beginPath();
    ctx.moveTo(C.x, C.y);
    ctx.lineTo(K.x, K.y);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(C.x, C.y, 5 * масштаб, 0, 6.2832);
    ctx.fill();
    ctx.save();
    ctx.translate(K.x, K.y);
    ctx.rotate(фаза);
    ctx.fillRect(-4 * масштаб, -9 * масштаб, 12 * масштаб, 18 * масштаб);
    ctx.restore();

    /* шатун */
    ctx.lineWidth = 2.4 * масштаб;
    ctx.beginPath();
    ctx.moveTo(P.x, P.y);
    ctx.lineTo(K.x, K.y);
    ctx.stroke();

    /* балансир */
    ctx.lineWidth = 5.2 * масштаб;
    ctx.beginPath();
    ctx.moveTo(H.x, H.y);
    ctx.lineTo(P.x, P.y);
    ctx.stroke();

    /* головка балансира */
    ctx.lineWidth = 4 * масштаб;
    ctx.beginPath();
    ctx.arc(H.x, H.y, 13 * масштаб, Math.atan2(uy, ux) - 2.5, Math.atan2(uy, ux) + 0.6);
    ctx.stroke();

    /* полированный шток и устье */
    var устье = y + 4 * масштаб;
    ctx.lineWidth = 2 * масштаб;
    ctx.beginPath();
    ctx.moveTo(H.x, H.y + 11 * масштаб);
    ctx.lineTo(H.x, устье);
    ctx.stroke();
    ctx.lineWidth = 3 * масштаб;
    ctx.beginPath();
    ctx.moveTo(H.x - 9 * масштаб, устье);
    ctx.lineTo(H.x + 9 * масштаб, устье);
    ctx.stroke();

    ctx.beginPath();
    ctx.arc(O.x, O.y, 4 * масштаб, 0, 6.2832);
    ctx.fill();
    ctx.restore();
  }

  function вышка(ctx, x, y, в, ш, цвет) {
    ctx.save();
    ctx.strokeStyle = цвет;
    ctx.lineWidth = 1.6;
    ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.moveTo(x - ш / 2, y);
    ctx.lineTo(x - ш * 0.12, y - в);
    ctx.lineTo(x + ш * 0.12, y - в);
    ctx.lineTo(x + ш / 2, y);
    ctx.stroke();
    var ярусов = 5;
    for (var i = 1; i <= ярусов; i++) {
      var t = i / (ярусов + 1);
      var полуш = (ш / 2) * (1 - t * 0.76);
      var yy = y - в * t;
      ctx.beginPath();
      ctx.moveTo(x - полуш, yy);
      ctx.lineTo(x + полуш, yy);
      ctx.stroke();
    }
    ctx.beginPath();
    ctx.moveTo(x - ш / 2, y);
    ctx.lineTo(x + ш * 0.12, y - в);
    ctx.moveTo(x + ш / 2, y);
    ctx.lineTo(x - ш * 0.12, y - в);
    ctx.stroke();
    ctx.restore();
  }

  var Нефть = {};

  Нефть.фон = function (полотно) {
    if (!полотно) return;
    var ctx = полотно.getContext('2d');
    var пыль = [];
    for (var i = 0; i < 70; i++) {
      пыль.push({
        x: Math.random(), y: Math.random(),
        r: 0.4 + Math.random() * 1.7,
        s: 0.006 + Math.random() * 0.022,
        a: 0.06 + Math.random() * 0.3,
        ф: Math.random() * 6.28
      });
    }
    var объект = {
      виден: true,
      рисуй: function (t) {
        var Р = размер(полотно);
        ctx.setTransform(Р.п, 0, 0, Р.п, 0, 0);
        ctx.clearRect(0, 0, Р.ш, Р.в);

        var небо = ctx.createLinearGradient(0, 0, Р.ш * 0.35, Р.в);
        небо.addColorStop(0, '#101318');
        небо.addColorStop(0.45, '#0C0D10');
        небо.addColorStop(1, '#08090B');
        ctx.fillStyle = небо;
        ctx.fillRect(0, 0, Р.ш, Р.в);

        var зарево = ctx.createRadialGradient(Р.ш * 0.78, Р.в * 0.86, 10, Р.ш * 0.78, Р.в * 0.86, Р.ш * 0.6);
        зарево.addColorStop(0, 'rgba(255,149,0,.20)');
        зарево.addColorStop(0.5, 'rgba(255,219,61,.07)');
        зарево.addColorStop(1, 'rgba(255,219,61,0)');
        ctx.fillStyle = зарево;
        ctx.fillRect(0, 0, Р.ш, Р.в);

        var холод = ctx.createRadialGradient(Р.ш * 0.12, Р.в * 0.1, 10, Р.ш * 0.12, Р.в * 0.1, Р.ш * 0.55);
        холод.addColorStop(0, 'rgba(47,128,237,.16)');
        холод.addColorStop(1, 'rgba(47,128,237,0)');
        ctx.fillStyle = холод;
        ctx.fillRect(0, 0, Р.ш, Р.в);

        ctx.strokeStyle = 'rgba(255,219,61,.045)';
        ctx.lineWidth = 1;
        var шаг = 46;
        for (var gx = (t * 4) % шаг; gx < Р.ш; gx += шаг) {
          ctx.beginPath(); ctx.moveTo(gx, 0); ctx.lineTo(gx, Р.в); ctx.stroke();
        }
        for (var gy = 0; gy < Р.в; gy += шаг) {
          ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(Р.ш, gy); ctx.stroke();
        }

        var горизонт = Р.в * 0.9;
        ctx.globalAlpha = 0.5;
        вышка(ctx, Р.ш * 0.1, горизонт, Р.в * 0.3, 54, '#2A3038');
        вышка(ctx, Р.ш * 0.3, горизонт, Р.в * 0.22, 40, '#252A32');
        вышка(ctx, Р.ш * 0.92, горизонт, Р.в * 0.26, 46, '#2A3038');
        ctx.globalAlpha = 1;

        качалка(ctx, Р.ш * 0.62, горизонт, Math.min(0.62, Р.ш / 1500), t * 0.85, 'rgba(255,219,61,.30)', true);
        качалка(ctx, Р.ш * 0.82, горизонт + 8, Math.min(0.44, Р.ш / 2000), t * 0.85 + 2.1, 'rgba(255,149,0,.22)', true);

        ctx.fillStyle = '#08090B';
        ctx.fillRect(0, горизонт + 6, Р.ш, Р.в - горизонт);
        ctx.strokeStyle = 'rgba(255,219,61,.22)';
        ctx.lineWidth = 1.4;
        ctx.beginPath(); ctx.moveTo(0, горизонт + 6); ctx.lineTo(Р.ш, горизонт + 6); ctx.stroke();

        for (var k = 0; k < пыль.length; k++) {
          var ч = пыль[k];
          ч.y -= ч.s * 0.01;
          if (ч.y < -0.05) { ч.y = 1.05; ч.x = Math.random(); }
          var px = (ч.x + Math.sin(t * 0.25 + ч.ф) * 0.012) * Р.ш;
          var py = ч.y * Р.в;
          ctx.globalAlpha = ч.a * (0.55 + 0.45 * Math.sin(t * 1.1 + ч.ф));
          ctx.fillStyle = k % 7 === 0 ? П.янтарь : П.жёлтый;
          ctx.beginPath(); ctx.arc(px, py, ч.r, 0, 6.2832); ctx.fill();
        }
        ctx.globalAlpha = 1;
      }
    };
    следить(полотно, объект);
    global.addEventListener('resize', function () { размер(полотно); });
  };

  Нефть.качалка = function (полотно) {
    if (!полотно) return;
    var ctx = полотно.getContext('2d');
    var объект = {
      виден: true,
      рисуй: function (t) {
        var Р = размер(полотно);
        ctx.setTransform(Р.п, 0, 0, Р.п, 0, 0);
        ctx.clearRect(0, 0, Р.ш, Р.в);

        var зарево = ctx.createRadialGradient(Р.ш * 0.42, Р.в * 0.72, 8, Р.ш * 0.42, Р.в * 0.72, Р.ш * 0.55);
        зарево.addColorStop(0, 'rgba(255,149,0,.22)');
        зарево.addColorStop(1, 'rgba(255,149,0,0)');
        ctx.fillStyle = зарево;
        ctx.fillRect(0, 0, Р.ш, Р.в);

        ctx.strokeStyle = 'rgba(255,219,61,.10)';
        ctx.lineWidth = 1;
        for (var gy = Р.в * 0.25; gy < Р.в; gy += 22) {
          ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(Р.ш, gy); ctx.stroke();
        }

        var база = Р.в * 0.86;
        var масштаб = Math.min(1.5, Р.ш / 330, Р.в / 190);

        ctx.globalAlpha = 0.34;
        вышка(ctx, Р.ш * 0.9, база, Р.в * 0.5, 46, '#4A5260');
        ctx.globalAlpha = 1;

        качалка(ctx, Р.ш * 0.36, база, масштаб, t * 1.05, П.жёлтый, false);

        ctx.strokeStyle = 'rgba(255,219,61,.5)';
        ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(0, база + 4); ctx.lineTo(Р.ш, база + 4); ctx.stroke();

        var пульс = 0.5 + 0.5 * Math.sin(t * 1.05);
        ctx.fillStyle = 'rgba(255,149,0,' + (0.25 + 0.5 * пульс) + ')';
        ctx.beginPath();
        ctx.arc(Р.ш * 0.36 - 96 * масштаб, база - 20, 3 + 2 * пульс, 0, 6.2832);
        ctx.fill();
      }
    };
    следить(полотно, объект);
    global.addEventListener('resize', function () { размер(полотно); });
  };

  global.Нефть = Нефть;
})(window);