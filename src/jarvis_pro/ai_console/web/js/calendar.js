/* ============================================================
   Jarvis — Vista CALENDARIO (apartado 8)
   ------------------------------------------------------------
   Calendario mensual futurista con eventos por día. La
   persistencia vive en el backend REST /api/calendar/events
   (GET/POST/PUT/DELETE, gestionado por ai_console/
   console_window.py). localStorage queda como espejo local:
     - "jarvis.calendar.mirror": copia del último estado
       del backend (array de {id, date, time, text}); es la
       fuente de datos cuando el backend no responde.
     - "jarvis.calendar.events": formato LEGADO { "YYYY-MM-DD":
       [ { "time", "text" } ] }. Si el backend arranca vacío y
       hay datos legados, se migran con POST y se borra la
       clave legacy (migración única de primera uso).
   Patrón autocontenido igual que gemini.js / map.js:
     - IIFE "use strict", ES5, sin dependencias externas.
     - init() con guard: si #calendar-view no existe, no hace nada.
     - Estilos en css/theme.css (bloque "Apartado 8").
   ============================================================ */
(function () {
  "use strict";

  /* ---------------------------------------------------------- constantes */

  var API_PATH = "/api/calendar/events";
  var LEGACY_KEY = "jarvis.calendar.events";   // formato viejo {date: [{time, text}]}
  var MIRROR_KEY = "jarvis.calendar.mirror";   // espejo local [{id, date, time, text}]
  var MAX_TEXT = 120;                 // largo máximo del texto del evento
  var MONTHS = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"
  ];
  var WEEKDAYS_SHORT = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"];

  /* -------------------------------------------------------------- estado */

  var now = new Date();               // momento de la carga de la página
  var todayKey = dateKey(now);        // "YYYY-MM-DD" de hoy
  var viewYear = now.getFullYear();   // mes que se pinta
  var viewMonth = now.getMonth();     // 0-11
  var selectedKey = todayKey;         // día seleccionado (panel derecho)
  var events = [];                    // [{id, date, time, text}] (espejo del backend)
  var online = true;                  // false si la última operación fue por red
  var migrating = false;              // evita reentrar en refresh durante la migración

  /* ------------------------------------------------------------- helpers */

  function $(id) { return document.getElementById(id); }

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text != null) { node.textContent = text; }
    return node;
  }

  function pad2(n) { return n < 10 ? "0" + n : String(n); }

  function dateKey(d) {
    return d.getFullYear() + "-" + pad2(d.getMonth() + 1) + "-" + pad2(d.getDate());
  }

  function setStatus(msg, isErr) {
    var box = $("calendar-status");
    if (!box) { return; }
    box.textContent = msg;
    if (isErr) { box.classList.add("is-err"); }
    else { box.classList.remove("is-err"); }
  }

  function errMsg(err) {
    return (err && err.message) ? err.message : String(err);
  }

  // Un fallo de red propaga un TypeError de fetch ("Failed to fetch");
  // los errores de contrato del backend llegan como Error con mensaje.
  function isNetworkError(err) {
    if (!err) { return false; }
    if (err instanceof TypeError) { return true; }
    return /failed to fetch|network|load failed/i.test(String(err.message || ""));
  }

  // Id para eventos creados sin backend (no existen todavía en el store).
  function localId() {
    return "local-" + Date.now() + "-" + Math.floor(Math.random() * 1000);
  }

  // Fetch JSON con manejo uniforme del contrato {ok, ...} / {ok:false, error}.
  // Si app.js definió window.JarvisAuth.fetchJson, se delega: la cookie
  // jarvis_session viaja sola en same-origin (F02-T03).
  function api(path, opts) {
    if (window.JarvisAuth && window.JarvisAuth.fetchJson) {
      return window.JarvisAuth.fetchJson(path, opts);
    }
    return fetch(path, opts).then(function (res) {
      return res.json().then(function (data) {
        if (!res.ok || data.ok === false) {
          throw new Error(data.error || ("HTTP " + res.status));
        }
        return data;
      }, function () {
        throw new Error("HTTP " + res.status);
      });
    });
  }

  function jsonBody(obj) {
    return {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(obj)
    };
  }

  function methodBody(method, obj) {
    return {
      method: method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(obj)
    };
  }

  function readJSON(key) {
    try {
      var raw = window.localStorage.getItem(key);
      return raw ? JSON.parse(raw) : null;
    } catch (exc) {
      return null;
    }
  }

  function writeJSON(key, value) {
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
    } catch (exc) {
      /* almacenamiento lleno o bloqueado: el espejo es opcional */
    }
  }

  /* ------------------------------------------------------- datos y red */

  function saveMirror() {
    writeJSON(MIRROR_KEY, events);
  }

  // Carga el espejo local y pasa a modo offline con aviso.
  function goOffline(err) {
    online = false;
    var mirror = readJSON(MIRROR_KEY);
    events = (mirror && mirror.length != null) ? mirror : [];
    setStatus("Sin conexión con el servidor · usando copia local" +
      (err ? " (" + errMsg(err) + ")" : ""), true);
    renderAll();
  }

  // Migra el formato LEGADO {date: [{time, text}]} con POST uno a uno.
  // Solo se invoca cuando el backend responde con lista vacía.
  function migrateLegacy() {
    var legacy = readJSON(LEGACY_KEY);
    if (!legacy || typeof legacy !== "object" || Array.isArray(legacy)) {
      return Promise.resolve(false);
    }
    var dates = Object.keys(legacy);
    var jobs = [];
    dates.forEach(function (date) {
      var list = legacy[date];
      if (!list || typeof list !== "object") { return; }
      // Arrays antiguos y, por si acaso, objetos con claves numéricas.
      var items = Array.isArray(list) ? list : Object.keys(list)
        .sort().map(function (k) { return list[k]; });
      items.forEach(function (item) {
        if (!item || typeof item !== "object") { return; }
        jobs.push(api(API_PATH, jsonBody({
          date: date,
          time: item.time || "",
          text: String(item.text || "").slice(0, MAX_TEXT)
        })).then(function () { return true; }, function () { return false; }));
      });
    });
    if (!jobs.length) { return Promise.resolve(false); }
    return Promise.all(jobs).then(function (results) {
      var okCount = results.filter(Boolean).length;
      if (okCount === results.length) {
        // Migración completa: se borra la clave legacy.
        try { window.localStorage.removeItem(LEGACY_KEY); } catch (exc) { /* noop */ }
        return true;
      }
      return false; // parcial: la clave se conserva para reintentar
    });
  }

  function refresh() {
    if (migrating) { return Promise.resolve(); }
    return api(API_PATH).then(function (data) {
      online = true;
      events = Array.isArray(data.events) ? data.events : [];
      // ¿Backend vacío con datos legacy que migrar?
      var legacy = readJSON(LEGACY_KEY);
      if (!events.length && legacy && typeof legacy === "object" &&
          !Array.isArray(legacy) && Object.keys(legacy).length) {
        migrating = true;
        setStatus("Migrando eventos locales al servidor…", false);
        return migrateLegacy().then(function () {
          migrating = false;
          return api(API_PATH);
        }).then(function (data2) {
          events = Array.isArray(data2.events) ? data2.events : events;
        });
      }
    }).then(function () {
      finishRefresh();
    }, function (err) {
      migrating = false;
      if (isNetworkError(err)) { goOffline(err); return; }
      setStatus("Error al cargar el calendario: " + errMsg(err), true);
    });
  }

  function finishRefresh() {
    saveMirror();
    setStatus(online ? "Calendario listo." : "Sin conexión con el servidor · usando copia local", !online);
    renderAll();
  }

  /* ----------------------------------------------------------- render */

  function eventsOn(date) {
    return events.filter(function (ev) { return ev.date === date; })
      .sort(function (a, b) {
        var ta = a.time || "99:99";
        var tb = b.time || "99:99";
        return ta < tb ? -1 : (ta > tb ? 1 : 0);
      });
  }

  function renderGrid() {
    var grid = $("cal-grid");
    var title = $("cal-title");
    if (!grid) { return; }
    if (title) { title.textContent = MONTHS[viewMonth] + " " + viewYear; }
    grid.innerHTML = "";

    // Cabecera de días de la semana (lun-dom).
    WEEKDAYS_SHORT.forEach(function (name) {
      grid.appendChild(el("div", "cal-weekday", name));
    });

    // Celdas vacías hasta el primer día (la semana empieza en lunes).
    var first = new Date(viewYear, viewMonth, 1);
    var offset = (first.getDay() + 6) % 7;
    for (var i = 0; i < offset; i++) {
      grid.appendChild(el("div", "cal-cell is-empty"));
    }

    // Celdas de los días del mes.
    var days = new Date(viewYear, viewMonth + 1, 0).getDate();
    for (var day = 1; day <= days; day++) {
      var key = viewYear + "-" + pad2(viewMonth + 1) + "-" + pad2(day);
      var cell = el("div", "cal-cell");
      cell.setAttribute("data-date", key);
      cell.setAttribute("role", "gridcell");
      cell.appendChild(el("span", "cal-day-num", String(day)));
      var count = eventsOn(key).length;
      if (count) {
        cell.classList.add("has-events");
        cell.appendChild(el("span", "cal-dot", String(count)));
      }
      if (key === todayKey) { cell.classList.add("is-today"); }
      if (key === selectedKey) { cell.classList.add("is-selected"); }
      grid.appendChild(cell);
    }
  }

  function renderDay() {
    var title = $("calendar-day-title");
    var list = $("calendar-events");
    if (!title || !list) { return; }

    // "lunes 15 de diciembre de 2026" (capitalizado vía CSS).
    var parts = selectedKey.split("-");
    var d = new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
    title.textContent = d.toLocaleDateString("es-ES", {
      weekday: "long", day: "numeric", month: "long", year: "numeric"
    });

    list.innerHTML = "";
    var dayEvents = eventsOn(selectedKey);
    if (!dayEvents.length) {
      list.appendChild(el("li", "cal-empty", "Sin eventos este día."));
      return;
    }
    dayEvents.forEach(function (ev) {
      var item = el("li", "cal-event");
      item.setAttribute("data-id", String(ev.id));
      item.appendChild(el("span", "cal-event-time", ev.time || "--:--"));
      var text = el("span", "cal-event-text", ev.text);
      text.title = "Clic para editar";
      item.appendChild(text);
      var del = el("button", "cal-event-del", "×");
      del.type = "button";
      del.title = "Borrar evento";
      del.setAttribute("data-del", String(ev.id));
      item.appendChild(del);
      list.appendChild(item);
    });
  }

  function renderAll() {
    renderGrid();
    renderDay();
  }

  /* -------------------------------------------------------- operaciones */

  function addEvent(text, time) {
    var payload = { date: selectedKey, time: time || "", text: text };
    if (!online) {
      // Modo offline: alta local con id provisional; el espejo la conserva.
      events.push({ id: localId(), date: payload.date, time: payload.time, text: payload.text });
      saveMirror();
      renderAll();
      setStatus("Sin conexión: evento guardado en la copia local.", true);
      return Promise.resolve();
    }
    return api(API_PATH, jsonBody(payload)).then(function () {
      return refresh();
    }, function (err) {
      if (isNetworkError(err)) { goOffline(err); return; }
      setStatus("Error al guardar: " + errMsg(err), true);
    });
  }

  function updateEvent(id, text) {
    if (!online) {
      setStatus("Sin conexión: no se puede editar sin el servidor.", true);
      return Promise.resolve();
    }
    return api(API_PATH + "/" + encodeURIComponent(id),
      methodBody("PUT", { text: text })).then(function () {
      return refresh();
    }, function (err) {
      if (isNetworkError(err)) { goOffline(err); return; }
      setStatus("Error al editar: " + errMsg(err), true);
    });
  }

  function deleteEvent(id) {
    if (!online) {
      setStatus("Sin conexión: no se puede borrar sin el servidor.", true);
      return Promise.resolve();
    }
    return api(API_PATH + "/" + encodeURIComponent(id), { method: "DELETE" })
      .then(function () {
        return refresh();
      }, function (err) {
        if (isNetworkError(err)) { goOffline(err); return; }
        setStatus("Error al borrar: " + errMsg(err), true);
      });
  }

  /* -------------------------------------------------------------- init */

  function bindEvents() {
    // La pestaña CALENDARIO conmuta la vista usando el setView de services.js
    // (mismo patrón que las pestañas MAPA/GEMINI: body.view-calendar + tabs).
    var tabCalendar = $("tab-calendar");
    if (tabCalendar) {
      tabCalendar.addEventListener("click", function () {
        if (window.JarvisServices && typeof window.JarvisServices.setView === "function") {
          window.JarvisServices.setView("calendar");
        }
      });
    }

    var prev = $("cal-prev");
    var next = $("cal-next");
    var today = $("cal-today");
    if (prev) {
      prev.addEventListener("click", function () {
        viewMonth -= 1;
        if (viewMonth < 0) { viewMonth = 11; viewYear -= 1; }
        renderGrid();
      });
    }
    if (next) {
      next.addEventListener("click", function () {
        viewMonth += 1;
        if (viewMonth > 11) { viewMonth = 0; viewYear += 1; }
        renderGrid();
      });
    }
    if (today) {
      today.addEventListener("click", function () {
        var d = new Date();
        viewYear = d.getFullYear();
        viewMonth = d.getMonth();
        todayKey = dateKey(d);
        selectedKey = todayKey;
        renderAll();
      });
    }

    // Clic en una celda del mes: selecciona el día.
    var grid = $("cal-grid");
    if (grid) {
      grid.addEventListener("click", function (ev) {
        var cell = ev.target.closest ? ev.target.closest(".cal-cell[data-date]") : null;
        if (!cell || cell.classList.contains("is-empty")) { return; }
        selectedKey = cell.getAttribute("data-date");
        renderAll();
      });
    }

    // Formulario de alta (submit).
    var form = $("calendar-form");
    if (form) {
      form.addEventListener("submit", function (ev) {
        ev.preventDefault();
        var textInput = $("calendar-text");
        var timeInput = $("calendar-time");
        var text = String(textInput.value || "").trim().slice(0, MAX_TEXT);
        if (!text) {
          setStatus("Escribe el texto del evento antes de añadirlo.", true);
          return;
        }
        addEvent(text, timeInput ? timeInput.value : "").then(function () {
          textInput.value = "";
          if (timeInput) { timeInput.value = ""; }
        });
      });
    }

    // Delegación en la lista del día: editar (clic en texto) y borrar (×).
    var list = $("calendar-events");
    if (list) {
      list.addEventListener("click", function (ev) {
        var target = ev.target;
        var item = target.closest ? target.closest(".cal-event") : null;
        if (!item) { return; }
        var id = item.getAttribute("data-id");
        if (target.classList.contains("cal-event-del")) {
          if (window.confirm("¿Borrar este evento?")) { deleteEvent(id); }
          return;
        }
        if (target.classList.contains("cal-event-text")) {
          var current = item.querySelector(".cal-event-text");
          var newText = window.prompt("Nuevo texto del evento:", current ? current.textContent : "");
          if (newText == null) { return; }
          newText = String(newText).trim().slice(0, MAX_TEXT);
          if (!newText) {
            setStatus("El texto no puede quedar vacío.", true);
            return;
          }
          updateEvent(id, newText);
        }
      });
    }
  }

  function init() {
    if (!$("calendar-view")) { return; } // pestaña no presente: nada que hacer
    bindEvents();
    setStatus("Calendario listo.", false);
    renderAll();
    refresh();
  }

  /* ------------------------------------------------------------- export */

  window.JarvisCalendar = { init: init };
})();