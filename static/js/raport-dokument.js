/* Edytor dokumentu "Raport produkcyjny": teksty, zdjęcia i rysowanie po nich. */
(function () {
  'use strict';

  var data = JSON.parse(document.getElementById('rd-data').textContent);
  var photos = data.photos;
  var csrf = (document.querySelector('meta[name="csrf-token"]') || {}).content || '';
  var status = document.getElementById('rd-status');
  var resetBtn = document.getElementById('rd-reset');
  var dirty = false;
  var images = {};

  // Te same proporcje co na serwerze (qar/document.py), żeby PDF wyglądał jak podgląd.
  var LINE_WIDTHS = { 1: 0.004, 2: 0.008, 3: 0.014 };
  var TEXT_SIZES = { 1: 0.035, 2: 0.055, 3: 0.08 };

  function say(text, isError) {
    status.textContent = text;
    status.classList.toggle('error', !!isError);
  }

  function changed() {
    dirty = true;
    say('Niezapisane zmiany');
  }

  window.addEventListener('beforeunload', function (e) {
    if (dirty) { e.preventDefault(); e.returnValue = ''; }
  });

  // ── Rysowanie zdjęcia z zaznaczeniami ────────────────────────────────────
  function drawShape(ctx, shape, w, h) {
    var side = Math.max(w, h);
    var pts = shape.points.map(function (p) { return [p[0] * w, p[1] * h]; });
    var width = Math.max(1, Math.round(LINE_WIDTHS[shape.size] * side));
    var a = pts[0], b = pts[pts.length - 1];
    ctx.save();
    ctx.strokeStyle = ctx.fillStyle = shape.color;
    ctx.lineWidth = width;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.beginPath();
    if (shape.type === 'pen') {
      ctx.moveTo(a[0], a[1]);
      pts.forEach(function (p) { ctx.lineTo(p[0], p[1]); });
      ctx.stroke();
    } else if (shape.type === 'rect') {
      // Ramka do wewnątrz, tak jak w PDF.
      var x = Math.min(a[0], b[0]), y = Math.min(a[1], b[1]);
      var rw = Math.abs(b[0] - a[0]), rh = Math.abs(b[1] - a[1]);
      ctx.lineJoin = 'miter';
      ctx.strokeRect(x + width / 2, y + width / 2, Math.max(0, rw - width), Math.max(0, rh - width));
    } else if (shape.type === 'ellipse') {
      var rx = Math.max(0, Math.abs(b[0] - a[0]) / 2 - width / 2);
      var ry = Math.max(0, Math.abs(b[1] - a[1]) / 2 - width / 2);
      ctx.ellipse((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, rx, ry, 0, 0, Math.PI * 2);
      ctx.stroke();
    } else if (shape.type === 'arrow') {
      var dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy);
      if (len >= 1) {
        var ux = dx / len, uy = dy / len, head = Math.min(len, width * 4.5);
        var bx = b[0] - ux * head, by = b[1] - uy * head;
        ctx.lineCap = 'butt';
        ctx.moveTo(a[0], a[1]);
        ctx.lineTo(bx, by);
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(b[0], b[1]);
        ctx.lineTo(bx - uy * head * 0.55, by + ux * head * 0.55);
        ctx.lineTo(bx + uy * head * 0.55, by - ux * head * 0.55);
        ctx.closePath();
        ctx.fill();
      }
    } else if (shape.type === 'text') {
      var size = Math.max(10, Math.round(TEXT_SIZES[shape.size] * side));
      ctx.font = 'bold ' + size + 'px "DejaVu Sans", "Segoe UI", sans-serif';
      ctx.textBaseline = 'top';
      ctx.lineWidth = Math.max(1, Math.floor(size / 12)) * 2;
      ctx.strokeStyle = (shape.color === '#ffffff' || shape.color === '#ffd400') ? '#000000' : '#ffffff';
      ctx.strokeText(shape.text, a[0], a[1]);
      ctx.fillText(shape.text, a[0], a[1]);
    }
    ctx.restore();
  }

  // Zdjęcie po obrocie, pomniejszone do 2000 px (ten sam porządek co na serwerze: obrót, kadr, zaznaczenia).
  function rotated(photo) {
    var img = images[photo.id];
    if (!img || !img.naturalWidth) return null;
    if (img.rdRotate === photo.rotate && img.rdCanvas) return img.rdCanvas;
    var scale = Math.min(1, 2000 / Math.max(img.naturalWidth, img.naturalHeight));
    var w = Math.round(img.naturalWidth * scale), h = Math.round(img.naturalHeight * scale);
    var turned = photo.rotate === 90 || photo.rotate === 270;
    var canvas = document.createElement('canvas');
    canvas.width = turned ? h : w;
    canvas.height = turned ? w : h;
    var ctx = canvas.getContext('2d');
    ctx.translate(canvas.width / 2, canvas.height / 2);
    ctx.rotate(photo.rotate * Math.PI / 180);
    ctx.drawImage(img, -w / 2, -h / 2, w, h);
    img.rdRotate = photo.rotate;
    img.rdCanvas = canvas;
    return canvas;
  }

  function paintCanvas(canvas, photo, shapes) {
    var src = rotated(photo);
    if (!src) return;
    var c = photo.crop;
    var sx = Math.round(c[0] * src.width), sy = Math.round(c[1] * src.height);
    var w = Math.max(1, Math.round(c[2] * src.width)), h = Math.max(1, Math.round(c[3] * src.height));
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    var ctx = canvas.getContext('2d');
    ctx.drawImage(src, sx, sy, w, h, 0, 0, w, h);
    shapes.forEach(function (shape) { drawShape(ctx, shape, w, h); });
  }

  // Proporcje (szerokość / wysokość) gotowego zdjęcia.
  function aspect(photo) {
    var src = rotated(photo);
    return src ? (photo.crop[2] * src.width) / (photo.crop[3] * src.height) : 4 / 3;
  }

  function round4(v) { return Math.round(v * 10000) / 10000; }
  function clamp(v, low, high) { return Math.min(high, Math.max(low, v)); }

  function rotatePhoto(photo) {
    var c = photo.crop;
    photo.rotate = (photo.rotate + 90) % 360;
    photo.crop = [round4(1 - c[1] - c[3]), c[0], c[3], c[2]];
    photo.shapes = photo.shapes.map(function (shape) {
      return Object.assign({}, shape, { points: shape.points.map(function (p) { return [round4(1 - p[1]), p[0]]; }) });
    });
  }

  // Zaznaczenia zostają na tym samym miejscu zdjęcia po zmianie kadru.
  function setCrop(photo, crop) {
    var old = photo.crop;
    photo.shapes = photo.shapes.map(function (shape) {
      return Object.assign({}, shape, {
        points: shape.points.map(function (p) {
          return [clamp(round4((old[0] + p[0] * old[2] - crop[0]) / crop[2]), -3, 4),
                  clamp(round4((old[1] + p[1] * old[3] - crop[1]) / crop[3]), -3, 4)];
        })
      });
    });
    photo.crop = crop;
  }

  // ── Zdjęcia w dokumencie ─────────────────────────────────────────────────
  var list = document.getElementById('rd-photos');
  var removed = document.getElementById('rd-removed');
  var bar = document.getElementById('rd-photobar');
  var widthSelect = document.getElementById('rd-width');
  var arrangeBtn = document.getElementById('rd-arrange');
  var WIDTHS = [4, 6, 8, 12];
  var layout = data.layout;
  var selected = null;

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function byId(id) {
    return photos.filter(function (p) { return p.id === Number(id); })[0];
  }

  function visible() {
    return photos.filter(function (p) { return !p.hidden; });
  }

  function cardFor(photo) {
    var card = el('figure', 'rd-photo');
    card.dataset.photo = photo.id;
    if (layout === 'rows') card.style.gridColumn = (photo.page_break ? '1 / ' : '') + 'span ' + photo.width;
    var frame = el('div', 'rd-frame');
    var canvas = el('canvas');
    canvas.width = 400;
    canvas.height = 300;
    canvas.tabIndex = 0;
    canvas.setAttribute('role', 'button');
    canvas.setAttribute('aria-label', 'Zdjęcie ' + (photos.indexOf(photo) + 1) + ', wybierz, aby edytować');
    canvas.addEventListener('click', function () { select(photo); });
    canvas.addEventListener('dblclick', function () { openPaint(photo); });
    canvas.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); select(photo); }
    });
    frame.appendChild(canvas);
    if (layout === 'rows') {
      var grip = el('button', 'rd-grip');
      grip.type = 'button';
      grip.title = 'Przeciągnij, aby zmienić rozmiar';
      grip.setAttribute('aria-label', grip.title);
      grip.appendChild(el('i', 'bi bi-arrows-angle-expand'));
      startResize(grip, card, photo);
      frame.appendChild(grip);
    }
    var caption = el('input', 'rd-input rd-caption');
    caption.type = 'text';
    caption.maxLength = 200;
    caption.value = photo.caption;
    caption.placeholder = 'Podpis';
    caption.setAttribute('aria-label', 'Podpis zdjęcia ' + (photos.indexOf(photo) + 1));
    caption.addEventListener('input', function () { photo.caption = caption.value; changed(); });
    card.append(frame, caption);
    paintCanvas(canvas, photo, photo.shapes);
    return card;
  }

  function renderPhotos() {
    if (!list) return;
    list.textContent = '';
    list.classList.toggle('free', layout === 'free');
    visible().forEach(function (photo) {
      if (layout === 'rows' && photo.page_break) list.appendChild(el('div', 'rd-break', 'Nowa strona'));
      list.appendChild(cardFor(photo));
    });
    removed.textContent = '';
    var hidden = photos.filter(function (p) { return p.hidden; });
    removed.hidden = !hidden.length;
    if (hidden.length) removed.appendChild(el('span', '', 'Nie drukowane:'));
    hidden.forEach(function (photo) {
      var back = el('button', 'btn btn-outline btn-sm rd-restore');
      back.type = 'button';
      var thumb = el('canvas');
      paintCanvas(thumb, photo, photo.shapes);
      back.append(thumb, 'Przywróć');
      back.addEventListener('click', function () {
        photo.hidden = false;
        changed();
        renderPhotos();
        select(photo);
      });
      removed.appendChild(back);
    });
    if (selected && selected.hidden) selected = null;
    updateBar();
  }

  function repaint(photo) {
    var card = list && list.querySelector('[data-photo="' + photo.id + '"]');
    if (card) paintCanvas(card.querySelector('.rd-frame canvas'), photo, photo.shapes);
  }

  function updateBar() {
    if (!list) return;
    list.querySelectorAll('.rd-photo').forEach(function (card) {
      card.classList.toggle('selected', !!selected && Number(card.dataset.photo) === selected.id);
    });
    bar.hidden = !selected;
    document.body.classList.toggle('rd-bar-open', !!selected);
    if (!selected) return;
    bar.querySelectorAll('.rd-rows-only').forEach(function (n) { n.hidden = layout !== 'rows'; });
    var shown = visible(), index = shown.indexOf(selected);
    bar.querySelector('[data-act=prev]').disabled = index <= 0;
    bar.querySelector('[data-act=next]').disabled = index >= shown.length - 1;
    bar.querySelector('[data-act=break]').setAttribute('aria-pressed', selected.page_break ? 'true' : 'false');
    widthSelect.value = String(selected.width);
    var count = selected.shapes.length;
    bar.querySelector('[data-act=draw] span').textContent = count ? 'Rysuj (' + count + ')' : 'Rysuj';
  }

  function select(photo) {
    selected = photo;
    updateBar();
  }

  function refresh() {
    changed();
    renderPhotos();
  }

  function swap(photo, step) {
    var shown = visible(), other = shown[shown.indexOf(photo) + step];
    if (!other) return;
    var a = photos.indexOf(photo), b = photos.indexOf(other);
    photos[a] = other;
    photos[b] = photo;
    refresh();
  }

  if (bar) {
    bar.addEventListener('click', function (e) {
      var button = e.target.closest('[data-act]');
      if (!button || !selected) return;
      var photo = selected, act = button.dataset.act;
      if (act === 'draw') openPaint(photo);
      else if (act === 'crop') openCrop(photo);
      else if (act === 'rotate') { rotatePhoto(photo); refresh(); }
      else if (act === 'prev') swap(photo, -1);
      else if (act === 'next') swap(photo, 1);
      else if (act === 'break') { photo.page_break = !photo.page_break; refresh(); }
      else if (act === 'hide') { photo.hidden = true; selected = null; refresh(); }
      else if (act === 'close') { selected = null; updateBar(); }
    });
    widthSelect.addEventListener('change', function () {
      if (!selected) return;
      selected.width = Number(widthSelect.value);
      refresh();
    });
  }

  // Zmiana rozmiaru za róg: szerokość przeskakuje na 1/3, 1/2, 2/3 albo całość.
  function startResize(grip, card, photo) {
    grip.addEventListener('pointerdown', function (e) {
      e.preventDefault();
      e.stopPropagation();
      grip.setPointerCapture(e.pointerId);
      var x0 = e.clientX, y0 = e.clientY, total = list.clientWidth, before = photo.width;
      function move(ev) {
        var wanted = before + (ev.clientX - x0 + ev.clientY - y0) / total * 12;
        var width = WIDTHS.reduce(function (best, w) { return Math.abs(w - wanted) < Math.abs(best - wanted) ? w : best; });
        if (width !== photo.width) {
          photo.width = width;
          card.style.gridColumnEnd = 'span ' + width;
        }
      }
      function up() {
        grip.removeEventListener('pointermove', move);
        grip.removeEventListener('pointerup', up);
        grip.removeEventListener('pointercancel', up);
        if (photo.width !== before) { selected = photo; refresh(); }
      }
      grip.addEventListener('pointermove', move);
      grip.addEventListener('pointerup', up);
      grip.addEventListener('pointercancel', up);
    });
  }

  // Przeciąganie zdjęć w rzędach (na dotyku po przytrzymaniu, żeby dało się przewijać).
  var sortable = null;
  if (list && window.Sortable) {
    sortable = new window.Sortable(list, {
      draggable: '.rd-photo',
      filter: '.rd-grip, .rd-caption',
      preventOnFilter: false,
      animation: 150,
      delay: 220,
      delayOnTouchOnly: true,
      onEnd: function () {
        var order = Array.prototype.map.call(list.querySelectorAll('.rd-photo'), function (c) { return byId(c.dataset.photo); });
        var next = order.concat(photos.filter(function (p) { return p.hidden; }));
        var moved = next.some(function (p, i) { return p !== photos[i]; });
        photos.splice.apply(photos, [0, photos.length].concat(next));
        if (moved) refresh();
      }
    });
  }

  function setLayout(value, silent) {
    layout = value;
    document.querySelectorAll('.rd-mode').forEach(function (b) {
      b.setAttribute('aria-pressed', b.dataset.layout === value ? 'true' : 'false');
    });
    arrangeBtn.hidden = value !== 'free';
    document.getElementById('rd-help').textContent = value === 'rows'
      ? 'Przeciągnij zdjęcie, aby zmienić kolejność. Róg zdjęcia zmienia rozmiar (w prawo lub w dół powiększa). Kliknij zdjęcie, aby je obrócić, przyciąć albo po nim rysować.'
      : 'Kliknij zdjęcie, aby je obrócić, przyciąć albo po nim rysować. Miejsce na stronie ustawisz przyciskiem „Rozmieść na stronach”.';
    if (sortable) sortable.option('disabled', value !== 'rows');
    if (!silent) changed();
    renderPhotos();
  }
  document.querySelectorAll('.rd-mode').forEach(function (b) {
    b.addEventListener('click', function () { if (b.dataset.layout !== layout) setLayout(b.dataset.layout); });
  });

  photos.forEach(function (photo) {
    var img = new Image();
    images[photo.id] = img;
    img.addEventListener('load', function () {
      if (photo.hidden) renderPhotos(); else repaint(photo);
    });
    img.addEventListener('error', function () {
      var card = list.querySelector('[data-photo="' + photo.id + '"]');
      if (card) card.querySelector('canvas').replaceWith(el('p', 'rd-empty', 'Nie udało się wczytać pliku zdjęcia.'));
    });
    img.src = photo.url;
  });
  if (list) setLayout(layout, true);

  // ── Przycinanie ──────────────────────────────────────────────────────────
  var cropView = document.getElementById('rd-crop');
  var cropStage = document.getElementById('rd-crop-stage');
  var cropCanvas = document.getElementById('rd-crop-canvas');
  var cropBox = document.getElementById('rd-crop-box');
  var cropPhoto = null, crop = null;

  function overlay(view, open) {
    view.hidden = !open;
    document.body.style.overflow = open ? 'hidden' : '';
  }

  function showCrop() {
    cropBox.style.left = crop[0] * 100 + '%';
    cropBox.style.top = crop[1] * 100 + '%';
    cropBox.style.width = crop[2] * 100 + '%';
    cropBox.style.height = crop[3] * 100 + '%';
  }

  function openCrop(photo) {
    var src = rotated(photo);
    if (!src) return;
    cropPhoto = photo;
    crop = photo.crop.slice();
    cropCanvas.width = src.width;
    cropCanvas.height = src.height;
    cropCanvas.getContext('2d').drawImage(src, 0, 0);
    overlay(cropView, true);
    showCrop();
    document.getElementById('rd-crop-done').focus();
  }

  cropStage.addEventListener('pointerdown', function (e) {
    var corner = e.target.dataset.corner;
    if (!corner && e.target !== cropBox) return;
    e.preventDefault();
    cropStage.setPointerCapture(e.pointerId);
    var box = cropStage.getBoundingClientRect(), start = crop.slice(), x0 = e.clientX, y0 = e.clientY;
    function move(ev) {
      var dx = (ev.clientX - x0) / box.width, dy = (ev.clientY - y0) / box.height;
      var x1 = start[0], y1 = start[1], x2 = start[0] + start[2], y2 = start[1] + start[3];
      if (!corner) {
        x1 = clamp(x1 + dx, 0, 1 - start[2]);
        y1 = clamp(y1 + dy, 0, 1 - start[3]);
        x2 = x1 + start[2];
        y2 = y1 + start[3];
      } else {
        if (corner.indexOf('w') >= 0) x1 = clamp(x1 + dx, 0, x2 - 0.05); else x2 = clamp(x2 + dx, x1 + 0.05, 1);
        if (corner.indexOf('n') >= 0) y1 = clamp(y1 + dy, 0, y2 - 0.05); else y2 = clamp(y2 + dy, y1 + 0.05, 1);
      }
      crop = [round4(x1), round4(y1), round4(x2 - x1), round4(y2 - y1)];
      showCrop();
    }
    function up() {
      cropStage.removeEventListener('pointermove', move);
      cropStage.removeEventListener('pointerup', up);
      cropStage.removeEventListener('pointercancel', up);
    }
    cropStage.addEventListener('pointermove', move);
    cropStage.addEventListener('pointerup', up);
    cropStage.addEventListener('pointercancel', up);
  });
  document.getElementById('rd-crop-all').addEventListener('click', function () { crop = [0, 0, 1, 1]; showCrop(); });
  document.getElementById('rd-crop-cancel').addEventListener('click', function () { overlay(cropView, false); });
  document.getElementById('rd-crop-done').addEventListener('click', function () {
    overlay(cropView, false);
    if (JSON.stringify(crop) !== JSON.stringify(cropPhoto.crop)) {
      setCrop(cropPhoto, crop);
      refresh();
    }
  });

  // ── Układ dowolny: zdjęcia na stronach ───────────────────────────────────
  var layoutView = document.getElementById('rd-layout');
  var pagesBox = document.getElementById('rd-pages');
  var frontBtn = document.getElementById('rd-front');
  var places = [], textPages = 0, pdfDoc = null, active = null;
  var PAGE_RATIO = 297 / 210;

  // Te same miejsca co na serwerze (document.auto_place): 2 kolumny, 3 rzędy.
  function autoPlace(index, firstPage, ratio) {
    var slot = index % 6;
    return { page: Math.min(firstPage + Math.floor(index / 6), 39), x: [0.07, 0.51][slot % 2],
             y: [0.05, 0.35, 0.65][Math.floor(slot / 2)], w: round4(Math.min(0.42, 0.26 * PAGE_RATIO * ratio)) };
  }

  // Wysokość zdjęcia jako ułamek wysokości strony.
  function heightOf(item) {
    return item.place.w / aspect(item.photo) / PAGE_RATIO;
  }

  function putOnPage(item) {
    var node = item.node, place = item.place;
    node.style.left = place.x * 100 + '%';
    node.style.top = place.y * 100 + '%';
    node.style.width = place.w * 100 + '%';
    var page = pagesBox.children[place.page];
    if (node.parentNode !== page) page.appendChild(node);
  }

  function activate(item) {
    active = item;
    places.forEach(function (i) { i.node.classList.toggle('selected', i === item); });
    frontBtn.disabled = !item;
  }

  function dragPlaced(item) {
    item.node.addEventListener('pointerdown', function (e) {
      e.preventDefault();
      activate(item);
      var resizing = !!e.target.closest('.rd-grip');
      var start = item.node.getBoundingClientRect();
      var offsetX = e.clientX - start.left, offsetY = e.clientY - start.top;
      function move(ev) {
        var place = item.place;
        var pages = pagesBox.children, box = pages[place.page].getBoundingClientRect();
        if (resizing) {
          var most = Math.min(1 - place.x, (1 - place.y) * place.w / heightOf(item));
          place.w = round4(clamp((ev.clientX - box.left) / box.width - place.x, 0.08, most));
        } else {
          for (var i = 0; i < pages.length; i++) {
            var r = pages[i].getBoundingClientRect();
            if (ev.clientY >= r.top && ev.clientY <= r.bottom) { place.page = i; box = r; }
          }
          place.x = round4(clamp((ev.clientX - offsetX - box.left) / box.width, 0, 1 - place.w));
          place.y = round4(clamp((ev.clientY - offsetY - box.top) / box.height, 0, Math.max(0, 1 - heightOf(item))));
          var view = pagesBox.getBoundingClientRect();
          if (ev.clientY > view.bottom - 40) pagesBox.scrollTop += 14;
          else if (ev.clientY < view.top + 40) pagesBox.scrollTop -= 14;
        }
        putOnPage(item);
      }
      function up() {
        document.removeEventListener('pointermove', move);
        document.removeEventListener('pointerup', up);
        document.removeEventListener('pointercancel', up);
      }
      document.addEventListener('pointermove', move);
      document.addEventListener('pointerup', up);
      document.addEventListener('pointercancel', up);
    });
  }

  function addPage() {
    var page = el('div', 'rd-page');
    var canvas = el('canvas', 'rd-page-bg');
    var number = pagesBox.children.length + 1;
    page.append(canvas, el('span', 'rd-page-number', 'Strona ' + number));
    pagesBox.appendChild(page);
    if (pdfDoc && number <= pdfDoc.numPages) {
      pdfDoc.getPage(number).then(function (pdfPage) {
        var width = Math.min(1600, page.clientWidth * (window.devicePixelRatio || 1)) || 800;
        var viewport = pdfPage.getViewport({ scale: width / pdfPage.getViewport({ scale: 1 }).width });
        canvas.width = viewport.width;
        canvas.height = viewport.height;
        return pdfPage.render({ canvasContext: canvas.getContext('2d'), viewport: viewport }).promise
          .then(function () { page.classList.add('ready'); });
      }).catch(function () { say('Nie udało się pokazać tła strony.', true); });
    } else {
      page.classList.add('ready');
    }
    return page;
  }

  function buildPages() {
    pagesBox.textContent = '';
    var needed = places.reduce(function (n, i) { return Math.max(n, i.place.page + 1); }, textPages);
    for (var i = 0; i < Math.max(needed, 1); i++) addPage();
    places.forEach(putOnPage);
    activate(null);
  }

  function fillPlaces(reset) {
    var unplaced = 0;
    places = visible().map(function (photo) {
      var place = !reset && photo.place ? Object.assign({}, photo.place)
        : autoPlace(unplaced++, textPages, aspect(photo));
      var node = el('div', 'rd-placed');
      node.dataset.photo = photo.id;
      var canvas = el('canvas');
      paintCanvas(canvas, photo, photo.shapes);
      var grip = el('span', 'rd-grip');
      grip.appendChild(el('i', 'bi bi-arrows-angle-expand'));
      node.append(canvas, grip);
      if (photo.caption) node.appendChild(el('span', 'rd-placed-caption', photo.caption));
      var item = { photo: photo, place: place, node: node };
      dragPlaced(item);
      return item;
    });
  }

  function loadBackground() {
    return Promise.all([
      import(data.pdfjs_url),
      fetch(data.background_url, {
        method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
        body: JSON.stringify(collect())
      }).then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.arrayBuffer();
      })
    ]).then(function (result) {
      var pdfjs = result[0];
      pdfjs.GlobalWorkerOptions.workerSrc = data.worker_url;
      return pdfjs.getDocument({ data: result[1] }).promise;
    });
  }

  // Kolejność zdjęć i ich miejsca, do wykrycia zmiany.
  function placesKey() {
    return JSON.stringify(photos.map(function (p) { return [p.id, p.place]; }));
  }

  if (arrangeBtn) {
    arrangeBtn.addEventListener('click', function () {
      arrangeBtn.disabled = true;
      say('Przygotowuję strony…');
      loadBackground().then(function (doc) {
        pdfDoc = doc;
        textPages = doc.numPages;
        selected = null;
        updateBar();
        overlay(layoutView, true);
        fillPlaces(false);
        buildPages();
        say(dirty ? 'Niezapisane zmiany' : 'Układ zdjęć otwarty');
      }).catch(function () {
        say('Nie udało się przygotować stron. Sprawdź połączenie i spróbuj ponownie.', true);
      }).then(function () { arrangeBtn.disabled = false; });
    });
    document.getElementById('rd-page-add').addEventListener('click', function () {
      if (pagesBox.children.length >= 40) return;
      addPage().scrollIntoView({ behavior: 'smooth' });
    });
    document.getElementById('rd-auto').addEventListener('click', function () {
      fillPlaces(true);
      buildPages();
    });
    frontBtn.addEventListener('click', function () {
      if (!active) return;
      places.splice(places.indexOf(active), 1);
      places.push(active);
      active.node.parentNode.appendChild(active.node);
    });
    document.getElementById('rd-layout-cancel').addEventListener('click', function () { overlay(layoutView, false); });
    document.getElementById('rd-layout-done').addEventListener('click', function () {
      var before = placesKey();
      places.forEach(function (item) { item.photo.place = item.place; });
      // Kolejność na liście to kolejność nakładania w PDF.
      var order = places.map(function (i) { return i.photo; });
      photos.splice.apply(photos, [0, photos.length].concat(order, photos.filter(function (p) { return p.hidden; })));
      overlay(layoutView, false);
      if (before !== placesKey()) refresh();
    });
  }

  // ── Rysowanie ────────────────────────────────────────────────────────────
  var paint = document.getElementById('rd-paint');
  var board = document.getElementById('rd-canvas');
  var sizeSelect = document.getElementById('rd-size');
  var textInput = document.getElementById('rd-text');
  var tool = 'arrow', color = '#d60000';
  var current = null, shapes = [], history = [], drawing = null, opener = null;

  function redraw() {
    if (current) paintCanvas(board, current, drawing ? shapes.concat([drawing]) : shapes);
  }

  function press(selector, attr, value) {
    paint.querySelectorAll(selector).forEach(function (b) {
      b.setAttribute('aria-pressed', b.dataset[attr] === value ? 'true' : 'false');
    });
  }

  function setTool(name) {
    tool = name;
    press('.rd-tool', 'tool', name);
    textInput.hidden = name !== 'text';
    if (name === 'text') textInput.focus();
  }

  function setColor(value) {
    color = value;
    press('.rd-color', 'color', value);
  }

  function openPaint(photo) {
    if (!rotated(photo)) return;
    current = photo;
    shapes = photo.shapes.slice();
    history = [];
    drawing = null;
    opener = document.activeElement;
    paint.hidden = false;
    document.body.style.overflow = 'hidden';
    setTool(tool);
    setColor(color);
    redraw();
    document.getElementById('rd-done').focus();
  }

  function closePaint() {
    paint.hidden = true;
    document.body.style.overflow = '';
    current = null;
    if (opener && opener.focus) opener.focus();
  }

  paint.querySelectorAll('.rd-tool').forEach(function (b) {
    b.addEventListener('click', function () { setTool(b.dataset.tool); });
  });
  paint.querySelectorAll('.rd-color').forEach(function (b) {
    b.addEventListener('click', function () { setColor(b.dataset.color); });
  });

  function position(e) {
    var box = board.getBoundingClientRect();
    function unit(v) { return Math.round(Math.min(1, Math.max(0, v)) * 10000) / 10000; }
    return [unit((e.clientX - box.left) / box.width), unit((e.clientY - box.top) / box.height)];
  }

  function commit(shape) {
    history.push(shapes.slice());
    shapes.push(shape);
  }

  board.addEventListener('pointerdown', function (e) {
    if (!current) return;
    e.preventDefault();
    var p = position(e);
    var size = Number(sizeSelect.value);
    if (tool === 'text') {
      var text = textInput.value.trim();
      if (!text) { textInput.focus(); return; }
      commit({ type: 'text', color: color, size: size, points: [p], text: text });
      redraw();
      return;
    }
    board.setPointerCapture(e.pointerId);
    drawing = { type: tool, color: color, size: size, points: [p, p] };
  });

  board.addEventListener('pointermove', function (e) {
    if (!drawing) return;
    var p = position(e);
    if (drawing.type === 'pen') {
      if (drawing.points.length < 2000) drawing.points.push(p);
    } else {
      drawing.points[1] = p;
    }
    redraw();
  });

  function finish() {
    if (!drawing) return;
    var a = drawing.points[0], b = drawing.points[drawing.points.length - 1];
    var moved = drawing.type === 'pen' ? drawing.points.length > 2 : Math.hypot(a[0] - b[0], a[1] - b[1]) > 0.01;
    if (moved) commit(drawing);
    drawing = null;
    redraw();
  }
  board.addEventListener('pointerup', finish);
  board.addEventListener('pointercancel', finish);

  document.getElementById('rd-undo').addEventListener('click', function () {
    if (history.length) shapes = history.pop();
    else shapes.pop();
    redraw();
  });
  document.getElementById('rd-clear').addEventListener('click', function () {
    if (!shapes.length) return;
    history.push(shapes.slice());
    shapes = [];
    redraw();
  });
  document.getElementById('rd-cancel').addEventListener('click', closePaint);
  document.getElementById('rd-done').addEventListener('click', function () {
    if (JSON.stringify(current.shapes) !== JSON.stringify(shapes)) {
      current.shapes = shapes;
      changed();
    }
    closePaint();
    renderPhotos();
  });
  document.addEventListener('keydown', function (e) {
    if (paint.hidden) {
      if (e.key !== 'Escape') return;
      var open = [cropView, layoutView].filter(function (v) { return !v.hidden; })[0];
      if (open) overlay(open, false);
      else if (selected) { selected = null; updateBar(); }
      return;
    }
    if (e.key === 'Escape') closePaint();
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
      e.preventDefault();
      document.getElementById('rd-undo').click();
    }
  });

  // ── Teksty ───────────────────────────────────────────────────────────────
  document.execCommand('defaultParagraphSeparator', false, 'p');
  document.execCommand('styleWithCSS', false, false);
  var lastText = null;
  document.querySelectorAll('.rd-text').forEach(function (box) {
    box.addEventListener('focus', function () { lastText = box; });
    box.addEventListener('input', changed);
    box.addEventListener('paste', function (e) {
      // Tylko czysty tekst, żeby z Worda i stron nie przychodziły obce style.
      e.preventDefault();
      var text = (e.clipboardData || window.clipboardData).getData('text/plain');
      document.execCommand('insertText', false, text);
    });
    box.addEventListener('drop', function (e) { e.preventDefault(); });
  });
  document.querySelectorAll('.rd-format').forEach(function (b) {
    b.addEventListener('mousedown', function (e) { e.preventDefault(); });
    b.addEventListener('click', function () {
      if (!lastText) { say('Najpierw kliknij w tekst, który chcesz formatować.'); return; }
      lastText.focus();
      document.execCommand(b.dataset.command, false, null);
      changed();
    });
  });
  document.querySelectorAll('.rd-input[data-field], #rd-extra-heading').forEach(function (input) {
    input.addEventListener('input', changed);
  });

  function marked(box) {
    var key = box.dataset.show;
    var target = document.querySelector('[data-field-row="' + key + '"]')
      || document.querySelector('[data-section-box="' + key + '"] .rd-text')
      || (key === 'photos' ? list : null);
    if (target) target.classList.toggle('rd-off', !box.checked);
  }
  document.querySelectorAll('[data-show]').forEach(function (box) {
    marked(box);
    box.addEventListener('change', function () { marked(box); changed(); });
  });

  // ── Zapis, PDF, przywracanie ─────────────────────────────────────────────
  function collect() {
    var doc = { fields: {}, sections: {}, hidden: [], extra: {}, photos: [] };
    document.querySelectorAll('[data-field]').forEach(function (i) { doc.fields[i.dataset.field] = i.value; });
    document.querySelectorAll('[data-section]').forEach(function (s) { doc.sections[s.dataset.section] = s.innerHTML; });
    document.querySelectorAll('[data-show]').forEach(function (c) { if (!c.checked) doc.hidden.push(c.dataset.show); });
    doc.extra = { heading: document.getElementById('rd-extra-heading').value,
                  html: document.getElementById('rd-extra').innerHTML };
    doc.layout = layout;
    doc.photos = photos.map(function (p) {
      return { id: p.id, caption: p.caption, hidden: p.hidden, width: p.width, rotate: p.rotate, crop: p.crop,
               page_break: p.page_break, place: p.place, shapes: p.shapes };
    });
    return doc;
  }

  function post(url, body) {
    return fetch(url, {
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
      body: JSON.stringify(body)
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok || !d.ok) throw new Error(d.error || 'Serwer odrzucił zapis (HTTP ' + r.status + ').');
        return d;
      });
    });
  }

  function save() {
    say('Zapisuję…');
    var sent = JSON.stringify(collect());
    return post(data.save_url, JSON.parse(sent)).then(function (d) {
      dirty = JSON.stringify(collect()) !== sent;
      say(dirty ? 'Niezapisane zmiany' : 'Zapisane poprawki z ' + d.saved_at);
      resetBtn.hidden = false;
    });
  }

  function failed(err) {
    say(err && err.message && err.message !== 'Failed to fetch' ? err.message
      : 'Nie zapisano. Sprawdź połączenie i spróbuj ponownie.', true);
  }

  document.getElementById('rd-save').addEventListener('click', function () { save().catch(failed); });
  document.getElementById('rd-pdf').addEventListener('click', function () {
    if (!dirty) { window.open(data.pdf_url, '_blank'); return; }
    // Okno otwierane od razu, inaczej przeglądarka zablokuje je po czekaniu na zapis.
    var tab = window.open('', '_blank');
    save().then(function () {
      if (tab) tab.location = data.pdf_url; else window.location = data.pdf_url;
    }).catch(function (err) { if (tab) tab.close(); failed(err); });
  });
  resetBtn.addEventListener('click', function () {
    if (!window.confirm('Usunąć wszystkie poprawki i zaznaczenia z tego dokumentu? Raport się nie zmieni.')) return;
    post(data.reset_url, {}).then(function () { dirty = false; window.location.reload(); }).catch(failed);
  });
  document.addEventListener('keydown', function (e) {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
      e.preventDefault();
      save().catch(failed);
    }
  });
})();
