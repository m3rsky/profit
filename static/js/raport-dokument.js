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

  function paintCanvas(canvas, photo, shapes) {
    var img = images[photo.id];
    if (!img || !img.naturalWidth) return;
    var scale = Math.min(1, 2000 / Math.max(img.naturalWidth, img.naturalHeight));
    var w = Math.round(img.naturalWidth * scale), h = Math.round(img.naturalHeight * scale);
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    var ctx = canvas.getContext('2d');
    ctx.drawImage(img, 0, 0, w, h);
    shapes.forEach(function (s) { drawShape(ctx, s, w, h); });
  }

  // ── Lista zdjęć ──────────────────────────────────────────────────────────
  var list = document.getElementById('rd-photos');

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function button(icon, label, onClick) {
    var b = el('button', 'btn btn-outline btn-sm');
    b.type = 'button';
    b.title = label;
    b.setAttribute('aria-label', label);
    b.appendChild(el('i', 'bi ' + icon));
    b.addEventListener('click', onClick);
    return b;
  }

  function renderPhotos() {
    list.textContent = '';
    photos.forEach(function (photo, index) {
      var card = el('figure', 'rd-photo' + (photo.size === 'full' ? ' full' : '') + (photo.hidden ? ' rd-off' : ''));
      card.dataset.photo = photo.id;
      var canvas = el('canvas');
      canvas.width = 400;
      canvas.height = 300;
      canvas.title = 'Kliknij, aby rysować po zdjęciu';
      canvas.addEventListener('click', function () { openPaint(photo); });

      var caption = el('input', 'rd-input rd-caption');
      caption.type = 'text';
      caption.maxLength = 200;
      caption.value = photo.caption;
      caption.placeholder = 'Podpis zdjęcia (opcjonalnie)';
      caption.setAttribute('aria-label', 'Podpis zdjęcia ' + (index + 1));
      caption.addEventListener('input', function () { photo.caption = caption.value; changed(); });

      var tools = el('div', 'rd-photo-tools');
      var draw = button('bi-brush', 'Rysuj po zdjęciu', function () { openPaint(photo); });
      draw.classList.add('rd-draw');
      draw.append(' Rysuj' + (photo.shapes.length ? ' (' + photo.shapes.length + ')' : ''));
      var up = button('bi-arrow-up', 'Przesuń wcześniej', function () { move(index, -1); });
      var down = button('bi-arrow-down', 'Przesuń dalej', function () { move(index, 1); });
      up.disabled = index === 0;
      down.disabled = index === photos.length - 1;
      var size = button(photo.size === 'full' ? 'bi-arrows-angle-contract' : 'bi-arrows-angle-expand',
        photo.size === 'full' ? 'Pomniejsz (dwa w rzędzie)' : 'Powiększ (cała szerokość)', function () {
          photo.size = photo.size === 'full' ? 'half' : 'full';
          changed();
          renderPhotos();
        });
      size.classList.add('rd-resize');
      var show = el('label');
      var check = el('input');
      check.type = 'checkbox';
      check.checked = !photo.hidden;
      check.addEventListener('change', function () {
        photo.hidden = !check.checked;
        card.classList.toggle('rd-off', photo.hidden);
        changed();
      });
      show.append(check, 'w dokumencie');
      tools.append(draw, up, down, size, show);
      card.append(canvas, caption, tools);
      list.appendChild(card);
      paintCanvas(canvas, photo, photo.shapes);
    });
  }

  function move(index, step) {
    var other = index + step;
    if (other < 0 || other >= photos.length) return;
    var tmp = photos[index];
    photos[index] = photos[other];
    photos[other] = tmp;
    changed();
    renderPhotos();
  }

  photos.forEach(function (photo) {
    var img = new Image();
    images[photo.id] = img;
    img.addEventListener('load', function () {
      var card = list.querySelector('[data-photo="' + photo.id + '"]');
      if (card) paintCanvas(card.querySelector('canvas'), photo, photo.shapes);
    });
    img.addEventListener('error', function () {
      var card = list.querySelector('[data-photo="' + photo.id + '"]');
      if (card) card.querySelector('canvas').replaceWith(el('p', 'rd-empty', 'Nie udało się wczytać pliku zdjęcia.'));
    });
    img.src = photo.url;
  });
  renderPhotos();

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
    if (!images[photo.id] || !images[photo.id].naturalWidth) return;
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
    if (paint.hidden) return;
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
    doc.photos = photos.map(function (p) {
      return { id: p.id, caption: p.caption, hidden: p.hidden, size: p.size, shapes: p.shapes };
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
