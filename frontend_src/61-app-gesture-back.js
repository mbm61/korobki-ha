    /* Переход свайпом с соседней страницей (как в приложении «Климат»). Страница-цель стоит у края экрана
       (#peer) и едет вместе с текущей (#page) под пальцем. Текущая размывается по мере ухода, цель — по мере прихода.
       Отпустили дальше четверти экрана или быстрым движением — переход довершается и состояние меняется;
       иначе обе страницы возвращаются на место. Во время анимации новые жесты не принимаются */
    var SL_BLUR = 8, SL_EASE = 'transform .3s cubic-bezier(.22,.8,.3,1), filter .3s ease', slideBusy = false;
    function snapS() { var o = {}; for (var k in S) if (Object.prototype.hasOwnProperty.call(S, k)) o[k] = S[k]; return o; }
    function restoreS(o) { for (var k in o) if (Object.prototype.hasOwnProperty.call(o, k)) S[k] = o[k]; }
    /* HTML страницы, какой она будет после перехода. Состояние меняется только на время сборки и возвращается обратно */
    function pageAfter(mut) {
      var saved = snapS(), html = '';
      try {
        mut();
        var searching = S.q.trim() !== '', T = trail();
        var top = sr.querySelector('.top').cloneNode(true);
        top.querySelectorAll('[id]').forEach(function (e) { e.removeAttribute('id'); });
        var crumbs = top.querySelector('.crumbs'); if (crumbs) crumbs.innerHTML = crumbsHtml(T);
        var back = top.querySelector('.toprow .menu'); if (back) back.hidden = !(S.path.length || S.mode || searching);
        html = '<div class="wrap">' + top.outerHTML + '<main>' + viewHtml(T) + '</main></div>';
      } finally { restoreS(saved); }
      return html;
    }
    /* То же, что goBack(), но без перерисовки: только изменение состояния */
    function backMut() {
      if (S.q.trim()) { S.q = ''; return; }
      S.adding = false; S.edit = false; S.conf = null;
      if (S.mode === 'cat') { S.mode = 'cats'; return; }
      if (S.mode === 'cats' || S.mode === 'trash' || S.mode === 'find') { S.mode = null; return; }
      if (S.path.length) S.path = S.path.slice(0, -1);
    }
    function slideStart(dir, html) {   // dir: +1 — цель слева (назад), -1 — цель справа (следующее)
      var peer = sr.querySelector('#peer');
      slideBusy = true;
      peer.innerHTML = html;
      peer.style.transition = 'none'; peer.style.transform = ''; peer.style.filter = '';
      peer.style.left = dir > 0 ? '-100%' : '100%';
      peer.hidden = false;
      sr.querySelector('#page').style.transition = 'none';
    }
    function slideSet(dx, w, animated) {   // dx — смещение текущей страницы; цель едет с ним же
      var page = sr.querySelector('#page'), peer = sr.querySelector('#peer');
      var p = Math.min(1, Math.abs(dx) / w), t = 'translate3d(' + dx + 'px,0,0)';
      page.style.transition = animated ? SL_EASE : 'none'; peer.style.transition = animated ? SL_EASE : 'none';
      page.style.transform = t; peer.style.transform = t;
      page.style.filter = 'blur(' + (p * SL_BLUR).toFixed(2) + 'px)';
      peer.style.filter = 'blur(' + ((1 - p) * SL_BLUR).toFixed(2) + 'px)';
    }
    function slideEnd(dir, commit, w, done) {
      slideSet(commit ? dir * w : 0, w, true);
      setTimeout(function () {
        if (commit) done();   // состояние меняется и страница перерисовывается; цель уже стоит на месте
        var page = sr.querySelector('#page'), peer = sr.querySelector('#peer');
        page.style.transition = 'none'; page.style.transform = ''; page.style.filter = '';
        peer.hidden = true; peer.innerHTML = ''; peer.style.transition = 'none'; peer.style.transform = ''; peer.style.filter = '';
        slideBusy = false;
        if (commit) toTop();
      }, 310);
    }

    /* Жест 2: свайп слева направо на фильтрах и категориях = «Назад». Страница назад едет слева */
    (function () {
      var st = null, locked = false, dx = 0, tm = 0, w = 0, dir = 1;
      function can() { return !slideBusy && !S.sheet && !!(S.mode || S.q.trim()); }
      host.addEventListener('touchstart', function (e) {
        st = null; locked = false; dx = 0;
        if (e.touches.length !== 1 || !can()) return;
        if (e.target && e.target.closest && e.target.closest('input, textarea, select, [data-nav]')) return;
        st = { x: e.touches[0].clientX, y: e.touches[0].clientY }; tm = Date.now();
      }, { passive: true });
      host.addEventListener('touchmove', function (e) {
        if (!st) return;
        var mx = e.touches[0].clientX - st.x, my = e.touches[0].clientY - st.y;
        if (!locked) {
          if (Math.abs(mx) < 8 && Math.abs(my) < 8) return;
          if (!(mx > 0 && Math.abs(mx) > Math.abs(my))) { st = null; return; }
          w = window.innerWidth; locked = true;
          slideStart(dir, pageAfter(backMut));
        }
        dx = Math.max(0, mx);
        slideSet(dx, w, false);
        if (e.cancelable) e.preventDefault();
      }, { passive: false });
      function end() {
        if (!st) return;
        var was = locked, d = dx, fast = d / Math.max(1, Date.now() - tm) > 0.5;
        st = null; locked = false; dx = 0;
        if (!was) return;
        slideEnd(dir, d > w * 0.25 || (fast && d > 40), w, goBack);
      }
      host.addEventListener('touchend', end); host.addEventListener('touchcancel', end);
    })();

    /* Жест 3: на экране места или коробки свайп листает соседние. Палец влево = следующее, вправо = предыдущее; по кругу.
       На главной не работает, на фильтрах и категориях тоже (там свой «назад») */
    (function () {
      var st = null, locked = false, target = null, dir = 0, dx = 0, w = 0, tm = 0;
      function siblingPath(d) {
        if (S.sheet || S.mode || S.q.trim() || S.adding || !S.path.length) return null;
        var T = trail(), cur = T.cur, parent = T.nodes[T.nodes.length - 2];
        if (!parent) return null;
        var sibs = (parent.ch || []).filter(function (x) { return x.t === cur.t; });
        if (sibs.length < 2) return null;
        var i = sibs.indexOf(cur), next = sibs[(i + d + sibs.length) % sibs.length];
        return S.path.slice(0, -1).concat(next.id);
      }
      host.addEventListener('touchstart', function (e) {
        st = null; locked = false; dx = 0;
        if (e.touches.length !== 1 || slideBusy) return;
        if (e.target && e.target.closest && e.target.closest('input, textarea, select, [data-nav], #crumbs, #sheet')) return;
        st = { x: e.touches[0].clientX, y: e.touches[0].clientY }; tm = Date.now();
      }, { passive: true });
      host.addEventListener('touchmove', function (e) {
        if (!st || e.touches.length !== 1) return;
        var mx = e.touches[0].clientX - st.x, my = e.touches[0].clientY - st.y;
        if (!locked) {
          if (Math.abs(mx) < 8 && Math.abs(my) < 8) return;
          if (Math.abs(mx) <= Math.abs(my)) { st = null; return; }
          dir = mx < 0 ? -1 : 1;          // направление движения страницы: влево — следующее, вправо — предыдущее
          target = siblingPath(-dir);
          if (!target) { st = null; return; }
          w = window.innerWidth; locked = true;
          var path = target;
          slideStart(dir, pageAfter(function () { S.path = path; S.conf = null; }));
        }
        dx = dir < 0 ? Math.min(0, mx) : Math.max(0, mx);
        slideSet(dx, w, false);
        if (e.cancelable) e.preventDefault();
      }, { passive: false });
      function end() {
        if (!st) return;
        var was = locked, path = target, d = Math.abs(dx), fast = d / Math.max(1, Date.now() - tm) > 0.5, sgn = dir;
        st = null; locked = false; dx = 0; target = null;
        if (!was) return;
        slideEnd(sgn, d > w * 0.25 || (fast && d > 40), w, function () { S.path = path; S.conf = null; render(); });
      }
      host.addEventListener('touchend', end); host.addEventListener('touchcancel', end);
    })();

    /* Жест 4: свайп вверх, начатый у нижнего края (у кнопок «Домой» и «Назад») = на главный экран.
       Не работает на карточке вещи и на фотографии, на главной не нужен */
    (function () {
      var st = null;
      host.addEventListener('touchstart', function (e) {
        st = null;
        if (e.touches.length !== 1) return;
        if (e.touches[0].clientY < window.innerHeight - 140) return;
        st = { x: e.touches[0].clientX, y: e.touches[0].clientY };
      }, { passive: true });
      host.addEventListener('touchend', function (e) {
        if (!st || !e.changedTouches || !e.changedTouches.length) { st = null; return; }
        var dx = e.changedTouches[0].clientX - st.x, dy = e.changedTouches[0].clientY - st.y;
        st = null;
        if (-dy < 60 || Math.abs(dx) > Math.abs(dy) * 0.6) return;
        if (S.sheet && (S.sheet.type === 'item' || S.sheet.type === 'viewer')) return;
        if (!S.path.length && !S.mode && !S.q.trim() && !S.sheet) return;
        goHome();
      }, { passive: true });
    })();

    dbOpen(function (ok) { if (!ok) memOnly = true; afterDb(); });

    return {
      setNarrow: function (v) { narrow = !!v; render(); },
      route: function (r) { applyRoute(r, false); },
      destroy: function () {
        destroyed = true; clearTimeout(syncT); clearTimeout(bootT); clearInterval(pollT);
        document.removeEventListener('visibilitychange', onVisible);
        window.removeEventListener('korobki-update', onPanelUpdate);
        window.removeEventListener('online', onOnline);
        window.removeEventListener('offline', onOffline);
        window.removeEventListener('pagehide', doPersist);
        if (unsub) { try { unsub(); } catch (e) {} }
        doPersist();
      }
    };
  }

