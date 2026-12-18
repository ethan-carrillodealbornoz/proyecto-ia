/* =====================================================================
   Jarvis Pro — Sesión 2026-12-15 (apartado 7) · Vista MAPA con
   Leaflet. Usa el Leaflet 1.9.4 vendorizado en web/vendor/leaflet/:
   la librería se inyecta de forma perezosa (CSS + JS) la primera vez
   que se abre la pestaña, para que la consola principal no pague ese
   coste. Tiles oscuros de CARTO + geocodificación con Nominatim
   (búsqueda con debounce) + ruteo OSRM (clic en dos puntos: A→B).
   Se carga antes que app.js y expone window.JarvisMap.init().
   ===================================================================== */

(function () {
  "use strict";

  /* ------------------------------------------------------- constantes */

  var LEAFLET_JS = "vendor/leaflet/leaflet.js";
  var LEAFLET_CSS = "vendor/leaflet/leaflet.css";
  var TILE_URL = "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png";
  var TILE_ATTR = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions">CARTO</a>';
  var TILE_SUBDOMAINS = "abcd";
  var TILE_MAX_ZOOM = 19;
  var NOMINATIM_URL = "https://nominatim.openstreetmap.org/search";
  var OSRM_URL = "https://router.project-osrm.org/route/v1/driving/";
  var DEFAULT_CENTER = [40.4168, -3.7038]; // Madrid
  var DEFAULT_ZOOM = 6;
  var SEARCH_DEBOUNCE_MS = 450;
  var MIN_QUERY = 2; // por debajo de 2 caracteres no se consulta Nominatim

  /* ------------------------------------------------------------ estado */

  var map = null;            // instancia L.Map (se crea en la primera apertura)
  var ready = false;         // el mapa ya está montado y operativo
  var leafletPromise = null; // promesa cacheada de carga de Leaflet
  var searchTimer = null;    // debounce de la búsqueda
  var searchMarkers = [];    // marcadores de los resultados de Nominatim
  var routePoints = [];      // clic 1 = punto A, clic 2 = punto B
  var routeMarkers = [];     // marcadores A/B del ruteo
  var routeLine = null;      // polilínea de la ruta OSRM
  var tileErrors = 0;        // fallos de tiles consecutivos (diagnóstico de red)

  /* ------------------------------------------------------------ helpers */

  function $(id) { return document.getElementById(id); }

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text !== undefined && text !== null) { node.textContent = String(text); }
    return node;
  }

  // Línea de estado bajo la cabecera de la vista. isErr pinta en rojo.
  function setStatus(msg, isErr) {
    var box = $("map-status");
    if (!box) { return; }
    box.classList.toggle("is-err", !!isErr);
    box.textContent = msg || "";
  }

  /* ------------------------------------------------ carga perezosa de Leaflet */

  // Inyecta <link rel="stylesheet"> + <script src> de vendor/leaflet la
  // primera vez. Ambos son same-origin, así que la CSP ('self') los
  // permite sin cambios. La promesa se cachea; si la carga falla se
  // resetea a null para que la próxima apertura reintente.
  function loadLeaflet() {
    if (window.L) { return Promise.resolve(window.L); }
    if (leafletPromise) { return leafletPromise; }
    setStatus("Cargando Leaflet…");
    leafletPromise = new Promise(function (resolve, reject) {
      var link = document.createElement("link");
      link.rel = "stylesheet";
      link.href = LEAFLET_CSS;
      document.head.appendChild(link);

      var script = document.createElement("script");
      script.src = LEAFLET_JS;
      script.onload = function () { resolve(window.L); };
      script.onerror = function () {
        leafletPromise = null; // permite reintento en la próxima apertura
        reject(new Error("No se pudo cargar vendor/leaflet"));
      };
      document.head.appendChild(script);
    }).then(function (L) {
      return L;
    }, function (err) {
      leafletPromise = null;
      throw err;
    });
    return leafletPromise;
  }

  // Monta el mapa si aún no existe; si ya está montado, fuerza re-layout
  // (el contenedor estuvo oculto mientras se creaba → tiles desalineados).
  function ensureMap() {
    if (ready && map) {
      map.invalidateSize();
      return Promise.resolve(map);
    }
    return loadLeaflet().then(function (L) {
      initMap(L);
      ready = true;
      setStatus("Mapa listo · busca un lugar o haz clic en dos puntos para la ruta");
      return map;
    }).catch(function (err) {
      setStatus(err.message, true);
    });
  }

  function initMap(L) {
    map = L.map($("map-panel"), {
      center: DEFAULT_CENTER,
      zoom: DEFAULT_ZOOM
    });
    var tiles = L.tileLayer(TILE_URL, {
      attribution: TILE_ATTR,
      maxZoom: TILE_MAX_ZOOM,
      subdomains: TILE_SUBDOMAINS
    });
    tiles.on("tileerror", onTileError);
    tiles.on("tileload", function () { tileErrors = 0; });
    tiles.addTo(map);
    map.on("click", onMapClick);
    map.invalidateSize();
  }

  // Diagnóstico de tiles: si CARTO no responde (sin red, proxy, etc.) se
  // avisa una sola vez en la línea de estado. El mapa no usa ninguna API
  // key, así que el mensaje no menciona keys: es un problema de red.
  function onTileError() {
    tileErrors++;
    if (tileErrors === 1) {
      setStatus("Sin conexión con los servidores de tiles (CARTO) · revisa la red", true);
    }
  }

  /* -------------------------------------------------- ruteo por clics A→B */

  // Clic 1 = origen (A), clic 2 = destino (B) → se calcula la ruta.
  // Un tercer clic reinicia el ruteo y empieza de nuevo.
  function onMapClick(ev) {
    if (routePoints.length >= 2) { clearRoute(); }
    var ll = ev.latlng;
    var label = routePoints.length === 0 ? "A" : "B";
    routePoints.push(ll);
    var marker = L.marker(ll, { title: "Punto " + label }).addTo(map);
    routeMarkers.push(marker);
    marker.bindPopup(label === "A" ? "Punto A (origen)" : "Punto B (destino)").openPopup();
    if (routePoints.length === 2) {
      fetchRoute(routePoints[0], routePoints[1]);
    } else {
      setStatus("Punto A fijado · haz clic en el destino para la ruta");
    }
  }

  // OSRM público (router.project-osrm.org): sin API key. La geometría
  // GeoJSON se dibuja como polilínea cian y se encadena con fitBounds.
  function fetchRoute(a, b) {
    var url = OSRM_URL + a.lng.toFixed(6) + "," + a.lat.toFixed(6) + ";" +
              b.lng.toFixed(6) + "," + b.lat.toFixed(6) +
              "?overview=full&geometries=geojson";
    setStatus("Calculando ruta…");
    fetch(url).then(function (res) {
      return res.json();
    }).then(function (data) {
      if (!data || data.code !== "Ok" || !data.routes || !data.routes.length) {
        throw new Error("sin ruta entre los puntos");
      }
      var route = data.routes[0];
      var coords = route.geometry.coordinates.map(function (c) { return [c[1], c[0]]; });
      routeLine = L.polyline(coords, { color: "#00e5ff", weight: 4, opacity: 0.85 }).addTo(map);
      map.fitBounds(routeLine.getBounds(), { padding: [30, 30] });
      var km = (route.distance / 1000).toFixed(1).replace(".", ",");
      var min = Math.round(route.duration / 60);
      setStatus("Ruta: " + km + " km · " + min + " min (en coche)");
    }).catch(function (err) {
      setStatus("Error de ruta · " + err.message, true);
    });
  }

  /* ------------------------------------------- búsqueda Nominatim (debounce) */

  function scheduleSearch() {
    if (searchTimer) { clearTimeout(searchTimer); }
    searchTimer = setTimeout(doSearch, SEARCH_DEBOUNCE_MS);
  }

  function doSearch() {
    var input = $("map-search-input");
    if (!input) { return; }
    var q = input.value.trim();
    if (q.length < MIN_QUERY) { clearResults(); return; }
    if (!ready) {
      // El mapa aún no está montado: se crea primero; la búsqueda se
      // lanzará desde la próxima pulsación/submit con el mapa ya listo.
      ensureMap();
      return;
    }
    setStatus("Buscando…");
    var url = NOMINATIM_URL + "?format=json&limit=5&q=" + encodeURIComponent(q);
    fetch(url).then(function (res) {
      return res.json();
    }).then(function (items) {
      renderResults(items, q);
    }).catch(function (err) {
      setStatus("Error de búsqueda · " + err.message, true);
    });
  }

  // Resultados como chips clicables en #map-results + marcador por cada uno.
  function renderResults(items, q) {
    clearSearchMarkers();
    clearResults();
    var box = $("map-results");
    if (!items || !items.length) {
      setStatus("Sin resultados para «" + q + "»");
      return;
    }
    items.forEach(function (item) {
      var lat = parseFloat(item.lat);
      var lon = parseFloat(item.lon);
      var marker = L.marker([lat, lon]).addTo(map);
      marker.bindPopup(item.display_name);
      searchMarkers.push(marker);
      var chip = el("button", "map-result", item.display_name);
      chip.type = "button";
      chip.title = "Centrar el mapa en este resultado";
      chip.addEventListener("click", function () {
        map.setView([lat, lon], 14);
        marker.openPopup();
      });
      if (box) { box.appendChild(chip); }
    });
    setStatus(items.length + " resultado(s) · clic en uno para centrar");
  }

  /* ------------------------------------------------------------- limpieza */

  function clearSearchMarkers() {
    searchMarkers.forEach(function (m) { map.removeLayer(m); });
    searchMarkers = [];
  }

  function clearRoute() {
    routeMarkers.forEach(function (m) { map.removeLayer(m); });
    routeMarkers = [];
    routePoints = [];
    if (routeLine) { map.removeLayer(routeLine); routeLine = null; }
  }

  function clearResults() {
    var box = $("map-results");
    if (box) { box.textContent = ""; }
  }

  // Botón LIMPIAR: quita ruta + marcadores + chips y recentra el mapa.
  function clearAll() {
    if (!ready || !map) { return; }
    clearRoute();
    clearSearchMarkers();
    clearResults();
    var input = $("map-search-input");
    if (input) { input.value = ""; }
    map.setView(DEFAULT_CENTER, DEFAULT_ZOOM);
    setStatus("Vista reiniciada");
  }

  /* -------------------------------------------------------------- init */

  function init() {
    if (!$("map-view")) { return; } // página sin la vista MAPA: no hacer nada

    // La pestaña MAPA conmuta la vista usando el setView de services.js
    // (mismo patrón que la pestaña GEMINI: body.view-map + tabs).
    var tabMap = $("tab-map");
    if (tabMap) {
      tabMap.addEventListener("click", function () {
        if (window.JarvisServices && typeof window.JarvisServices.setView === "function") {
          window.JarvisServices.setView("map");
        } else {
          // Fallback defensivo: conmutación manual mínima.
          document.body.classList.add("view-map");
          var view = $("map-view");
          if (view) { view.hidden = false; }
        }
        // El contenedor ya es visible (body.view-map aplicado): montar el mapa.
        ensureMap();
      });
    }

    // Formulario de búsqueda: submit inmediato; mientras se escribe, debounce.
    var form = $("map-search");
    if (form) {
      form.addEventListener("submit", function (ev) {
        ev.preventDefault();
        if (searchTimer) { clearTimeout(searchTimer); searchTimer = null; }
        doSearch();
      });
    }
    var input = $("map-search-input");
    if (input) {
      input.addEventListener("input", scheduleSearch);
    }

    var clearBtn = $("map-clear");
    if (clearBtn) {
      clearBtn.addEventListener("click", clearAll);
    }
  }

  // API pública: la invoca app.js desde boot() (carga mínima y explícita).
  window.JarvisMap = {
    init: init
  };
})();