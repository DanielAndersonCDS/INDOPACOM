/* Indo-Pacific wargame globe viewer.
 *
 * Loads a timeline produced by `python -m engine run ...` and plays it back on
 * a Cesium globe. This is the God's Eye View half of the project: the engine
 * decides what happens, this just draws it.
 */

(function () {
  "use strict";

  var params = new URLSearchParams(location.search);
  var DATA_URL = params.get("data") || "../out/taiwan.json";

  var COLORS = {
    US: "#4fc3f7",
    PRC: "#ff5c5c",
  };
  var ALT = { air: 11000, surface: 0, subsurface: 0, land: 0 };
  var SIZE = { air: 7, surface: 11, subsurface: 8, land: 10 };

  var viewer = null;
  var slides = [];
  var allEvents = [];
  var idx = 0;
  var timer = null;
  var speedMs = 700;
  var unitEntities = Object.create(null);
  var liveEventEntities = [];
  var showLabels = false;

  function $(id) { return document.getElementById(id); }

  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  function setStatus(msg) { $("status").textContent = msg || ""; }

  function sideColor(side, alpha) {
    var c = Cesium.Color.fromCssColorString(COLORS[side] || "#cbd5e1");
    return alpha === undefined ? c : c.withAlpha(alpha);
  }

  function initViewer() {
    var v = new Cesium.Viewer("cesiumContainer", {
      baseLayer: false,
      animation: false,
      timeline: false,
      geocoder: false,
      homeButton: false,
      sceneModePicker: false,
      baseLayerPicker: false,
      navigationHelpButton: false,
      fullscreenButton: false,
      infoBox: false,
      selectionIndicator: false,
      shouldAnimate: true,
    });

    v.imageryLayers.addImageryProvider(
      new Cesium.UrlTemplateImageryProvider({
        url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        credit: "© OpenStreetMap contributors",
        maximumLevel: 18,
      })
    );
    var layer = v.imageryLayers.get(0);
    layer.brightness = 0.35;
    layer.contrast = 1.25;
    layer.saturation = 0.12;

    v.scene.globe.baseColor = Cesium.Color.fromCssColorString("#05070d");
    v.scene.backgroundColor = Cesium.Color.fromCssColorString("#02030a");
    v.scene.globe.showGroundAtmosphere = true;
    v.scene.screenSpaceCameraController.enableCollisionDetection = false;
    return v;
  }

  function drawZones(zones) {
    zones.forEach(function (z) {
      var color = z.contested ? Cesium.Color.ORANGE : Cesium.Color.CYAN;
      viewer.entities.add({
        position: Cesium.Cartesian3.fromDegrees(z.lon, z.lat, 10),
        ellipse: {
          semiMinorAxis: z.radius_km * 1000,
          semiMajorAxis: z.radius_km * 1000,
          height: 10,
          material: color.withAlpha(0.05),
          outline: true,
          outlineColor: color.withAlpha(0.45),
          outlineWidth: 1,
        },
        label: {
          text: z.name,
          font: "12px monospace",
          fillColor: Cesium.Color.WHITE.withAlpha(0.7),
          style: Cesium.LabelStyle.FILL,
          verticalOrigin: Cesium.VerticalOrigin.BOTTOM,
          pixelOffset: new Cesium.Cartesian2(0, -4),
          scale: 0.85,
          distanceDisplayCondition: new Cesium.DistanceDisplayCondition(0, 6.0e6),
        },
      });
    });
  }

  function unitLabel(u) {
    return u.nation && u.nation !== u.side ? u.nation + " " + u.platform : u.platform;
  }

  function unitEntity(u) {
    var e = unitEntities[u.id];
    var cart = Cesium.Cartesian3.fromDegrees(u.lon, u.lat, ALT[u.domain] || 0);
    var alpha = 0.35 + 0.65 * Math.max(0.1, u.hp);
    var color = sideColor(u.side, alpha);

    if (!e) {
      e = viewer.entities.add({
        position: new Cesium.ConstantPositionProperty(cart),
        point: {
          pixelSize: SIZE[u.domain] || 9,
          color: color,
          outlineColor: Cesium.Color.BLACK.withAlpha(0.7),
          outlineWidth: 1,
        },
        label: {
          text: unitLabel(u),
          font: "11px monospace",
          fillColor: sideColor(u.side, 0.85),
          style: Cesium.LabelStyle.FILL,
          pixelOffset: new Cesium.Cartesian2(0, -14),
          scale: 0.72,
          show: showLabels,
          distanceDisplayCondition: new Cesium.DistanceDisplayCondition(0, 4.5e5),
        },
      });
      unitEntities[u.id] = e;
    } else {
      e.position = new Cesium.ConstantPositionProperty(cart);
      e.point.pixelSize = SIZE[u.domain] || 9;
      e.point.color = color;
      if (e.label) {
        e.label.show = showLabels;
        e.label.text = unitLabel(u);
      }
    }
    e.show = u.status !== "destroyed";
  }

  function spawnEvents(events, tick) {
    events.forEach(function (ev) {
      var color = sideColor(ev.side, 0.95);
      var e = viewer.entities.add({
        position: Cesium.Cartesian3.fromDegrees(ev.lon, ev.lat, 4000),
        point: {
          pixelSize: ev.kind === "kill" ? 15 : 9,
          color: color,
          outlineColor: color.withAlpha(0.4),
          outlineWidth: ev.kind === "kill" ? 4 : 2,
        },
        label: {
          text: ev.text,
          font: "11px monospace",
          fillColor: color,
          showBackground: true,
          backgroundColor: Cesium.Color.BLACK.withAlpha(0.65),
          pixelOffset: new Cesium.Cartesian2(0, -20),
          scale: 0.82,
          horizontalOrigin: Cesium.HorizontalOrigin.LEFT,
          distanceDisplayCondition: new Cesium.DistanceDisplayCondition(0, 2.0e6),
        },
      });
      liveEventEntities.push({ entity: e, born: tick });
    });
  }

  function cullEvents(tick) {
    while (liveEventEntities.length && tick - liveEventEntities[0].born > 8) {
      viewer.entities.remove(liveEventEntities.shift().entity);
    }
  }

  function updateFeed(snapshotIndex) {
    var relevant = allEvents.filter(function (e) { return e.i <= snapshotIndex; });
    var recent = relevant.slice(-14).reverse();
    $("feed").innerHTML = recent
      .map(function (e) {
        var cls = e.side === "US" ? "us" : "prc";
        return '<li><span class="t">T+' + e.i + '</span><span class="' + cls + '">' + esc(e.text) + "</span></li>";
      })
      .join("");
  }

  function updateHud(snap) {
    $("tick-label").textContent = snap.label;
    $("esc-val").textContent = snap.escalation.toFixed(2);
    $("esc-fill").style.width = Math.round(snap.escalation * 100) + "%";
    var us = snap.score.US || 0;
    var prc = snap.score.PRC || 0;
    $("score").innerHTML =
      '<span style="color:var(--us)">US net ' + (us >= 0 ? "+" : "") + us.toFixed(0) + "</span>" +
      '<span style="color:var(--prc)">PRC net ' + (prc >= 0 ? "+" : "") + prc.toFixed(0) + "</span>";
    $("scrub").value = idx;
    updateFeed(idx);
  }

  function render(i) {
    idx = Math.max(0, Math.min(slides.length - 1, i));
    var snap = slides[idx];
    snap.units.forEach(unitEntity);
    spawnEvents(snap.events, idx);
    cullEvents(idx);
    updateHud(snap);
  }

  function pause() {
    if (timer) { clearInterval(timer); timer = null; }
    $("play").textContent = "Play";
  }

  function play() {
    pause();
    if (idx >= slides.length - 1) { idx = 0; }
    $("play").textContent = "Pause";
    timer = setInterval(function () {
      if (idx >= slides.length - 1) { pause(); return; }
      render(idx + 1);
    }, speedMs);
  }

  function wireControls() {
    $("play").addEventListener("click", function () {
      if (timer) { pause(); } else { play(); }
    });
    $("prev").addEventListener("click", function () { pause(); render(idx - 1); });
    $("next").addEventListener("click", function () { pause(); render(idx + 1); });
    $("scrub").addEventListener("input", function (e) {
      pause();
      render(parseInt(e.target.value, 10));
    });
    $("speed").addEventListener("change", function (e) {
      speedMs = parseInt(e.target.value, 10);
      if (timer) { play(); }
    });
    $("labels").addEventListener("change", function (e) {
      showLabels = e.target.checked;
      Object.keys(unitEntities).forEach(function (k) {
        if (unitEntities[k].label) { unitEntities[k].label.show = showLabels; }
      });
    });
  }

  function boot() {
    if (location.protocol === "file:") {
      setStatus("Open this through a local server, e.g. `python -m http.server` at the project root, then /viewer/.");
      return;
    }
    setStatus("Loading " + DATA_URL + " …");
    fetch(DATA_URL)
      .then(function (r) {
        if (!r.ok) { throw new Error(r.status + " " + r.statusText); }
        return r.json();
      })
      .then(function (data) {
        slides = data.snapshots || [];
        if (!slides.length) { throw new Error("timeline has no snapshots"); }
        allEvents = [];
        slides.forEach(function (s, i) {
          s.events.forEach(function (e) { allEvents.push(Object.assign({ i: i }, e)); });
        });

        $("scenario-name").textContent = data.scenario.name;
        $("scenario-desc").textContent = data.scenario.description || "";
        $("scrub").max = slides.length - 1;

        viewer = initViewer();
        drawZones(data.zones || []);
        wireControls();

        var b = data.bounds;
        viewer.camera.flyTo({
          destination: Cesium.Rectangle.fromDegrees(b.lon_min, b.lat_min, b.lon_max, b.lat_max),
          duration: 1.2,
        });

        render(0);
        setStatus("");
        play();
      })
      .catch(function (err) {
        setStatus("Could not load timeline: " + err.message);
      });
  }

  boot();
})();
