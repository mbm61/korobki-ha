    /* --- фото: сначала сохраняются на устройстве, на сервер уходят при связи --- */
    var URLS = {}, PEND = {}, rq = false;
    function later() { if (rq || destroyed) return; rq = true; requestAnimationFrame(function () { rq = false; render(); }); }
    function abToBlob(ab) { return new Blob([ab], { type: 'image/jpeg' }); }
    function blobToAb(b) {
      if (b.arrayBuffer) return b.arrayBuffer();
      return new Promise(function (res) { var fr = new FileReader(); fr.onload = function () { res(fr.result); }; fr.readAsArrayBuffer(b); });
    }
    function newPhotoId() {
      var a = new Uint8Array(8); (window.crypto || window.msCrypto).getRandomValues(a);
      return Array.prototype.map.call(a, function (b) { return ('0' + b.toString(16)).slice(-2); }).join('');
    }
    /* Blob-адреса фото занимают память. Порядок использования: самые давние отзываем, когда их больше URL_MAX.
       Видимые фото перерисовкой каждый раз «освежаются», поэтому на экране они не отзываются */
    var URL_LRU = [], URL_MAX = 300, URL_KEEP = 200;
    function touchUrl(key) {
      var i = URL_LRU.indexOf(key); if (i > -1) URL_LRU.splice(i, 1);
      URL_LRU.push(key);
      if (URL_LRU.length > URL_MAX) {
        URL_LRU.splice(0, URL_LRU.length - URL_KEEP).forEach(function (k) {
          if (URLS[k]) { URL.revokeObjectURL(URLS[k]); delete URLS[k]; }
        });
      }
    }
    function photoUrl(id, full) {
      var key = id + (full ? 'f' : 't');
      if (URLS[key]) { touchUrl(key); return URLS[key]; }
      if (!PEND[key]) {
        PEND[key] = 1;
        dbGet('photos', id, function (rec) {
          var ab = rec && (full ? rec.full : rec.thumb);
          if (ab) { URLS[key] = URL.createObjectURL(abToBlob(ab)); touchUrl(key); delete PEND[key]; later(); return; }
          fetchPhoto(id, full, key);
        });
      }
      return null;
    }
    /* Запись фото меняется по одному id строго по очереди: dbGet → изменение → dbPut.
       Иначе full и thumb, загруженные одновременно, читают одну и ту же старую запись и затирают друг друга */
    var PHOTO_CHAIN = {};
    function updPhoto(id, patch) {
      var prev = PHOTO_CHAIN[id] || Promise.resolve();
      var next = prev.then(function () {
        return new Promise(function (res) {
          dbGet('photos', id, function (cur) { cur = cur || { up: 1 }; patch(cur); dbPut('photos', id, cur); res(); });
        });
      });
      PHOTO_CHAIN[id] = next.catch(function () {});   // сбой одного шага не останавливает очередь
      return next;
    }
    function fetchPhoto(id, full, key) {
      call('GET', '/api/korobki/photo/' + id + (full ? '' : '/thumb')).then(function (r) {
        if (!r.ok) { var e = new Error('missing'); e.missing = true; throw e; }
        return r.blob();
      }).then(function (b) {
        return blobToAb(b).then(function (ab) {
          updPhoto(id, function (cur) { if (full) cur.full = ab; else cur.thumb = ab; });
          URLS[key] = URL.createObjectURL(b); touchUrl(key); delete PEND[key]; later();
        });
      }).catch(function (e) { PEND[key] = e && e.missing ? 3 : 2; });
    }
    function retryPhotos() {
      var any = false, used = {};
      /* Фото, которого не было на сервере (3), снова пробуем, если оно есть в записях: могло появиться с другого устройства */
      Object.keys(recs).forEach(function (id) { (recs[id].ph || []).forEach(function (pid) { used[pid] = 1; }); });
      Object.keys(PEND).forEach(function (k) { if (PEND[k] === 2 || (PEND[k] === 3 && used[k.slice(0, -1)])   /* ключ = id фото + суффикс f/t */) { delete PEND[k]; any = true; } });
      if (any) later();
    }
    function prefetchThumbs() {
      Object.keys(recs).forEach(function (id) {
        var r = recs[id];
        if (!r.d && r.ph) r.ph.forEach(function (pid) { photoUrl(pid); });
      });
    }
    function firstPhoto(n) { return n.ph && n.ph[0] ? photoUrl(n.ph[0]) : null; }
    function toBlob(img, max, q, cb) {
      var w = img.naturalWidth || img.width, h = img.naturalHeight || img.height, k = Math.min(1, max / Math.max(w, h));
      var c = document.createElement('canvas'); c.width = Math.round(w * k); c.height = Math.round(h * k);
      c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
      c.toBlob(cb, 'image/jpeg', q);
    }
    /* Уменьшение фото. EXIF-ориентация: на старых iOS обычный <img> её не применяет, а createImageBitmap с
       imageOrientation:'from-image' применяет. Если его нет или он не сработал, берём прежний путь через <img> */
    function shrink(file, cb) {
      if (window.createImageBitmap) {
        createImageBitmap(file, { imageOrientation: 'from-image' }).then(function (bmp) {
          toBlob(bmp, 1000, 0.72, function (full) {
            toBlob(bmp, 240, 0.7, function (thumb) { if (bmp.close) bmp.close(); cb(full, thumb); });
          });
        }).catch(function () { shrinkImg(file, cb); });
        return;
      }
      shrinkImg(file, cb);
    }
    function shrinkImg(file, cb) {
      var url = URL.createObjectURL(file), img = new Image();
      img.onload = function () {
        toBlob(img, 1000, 0.72, function (full) {
          toBlob(img, 240, 0.7, function (thumb) { URL.revokeObjectURL(url); cb(full, thumb); });
        });
      };
      img.onerror = function () { URL.revokeObjectURL(url); cb(null, null); };
      img.src = url;
    }
    /* Миниатюра для отправки на сервер: не больше THUMB_MAX. Если сохранена полноразмерная (старый импорт)
       или миниатюры нет, делаем её из полного фото. Полноразмерная картинка как миниатюра не уходит */
    var THUMB_MAX = 512 * 1024;
    function thumbBlobFor(rec) {
      if (rec.thumb && rec.thumb.byteLength <= THUMB_MAX) return Promise.resolve(abToBlob(rec.thumb));
      if (!rec.full) return Promise.resolve(null);
      return new Promise(function (res) { shrink(abToBlob(rec.full), function (full, thumb) { res(thumb || null); }); });
    }
    function addPhotoLocal(file) {
      return new Promise(function (resolve) {
        shrink(file, function (full, thumb) {
          if (!full || !thumb) return resolve(null);
          Promise.all([blobToAb(full), blobToAb(thumb)]).then(function (abs) {
            var pid = newPhotoId();
            dbPut('photos', pid, { full: abs[0], thumb: abs[1], up: 0 });
            URLS[pid + 'f'] = URL.createObjectURL(full); URLS[pid + 't'] = URL.createObjectURL(thumb);
            touchUrl(pid + 'f'); touchUrl(pid + 't');
            upq.push(pid); persist();
            resolve(pid);
          }).catch(function () { resolve(null); });
        });
      });
    }
    function dropPhoto(pid) {
      ['f', 't'].forEach(function (s) { if (URLS[pid + s]) { URL.revokeObjectURL(URLS[pid + s]); delete URLS[pid + s]; } delete PEND[pid + s]; });
      dbDel('photos', pid);
      upq = upq.filter(function (x) { return x !== pid; });
      if (delq.indexOf(pid) < 0) delq.push(pid);
      persist();
    }

