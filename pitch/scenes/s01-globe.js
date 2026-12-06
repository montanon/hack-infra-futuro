/* Offline globe: d3.geoOrthographic on a canvas. render(u) is a pure function of the flight
   progress u (0..1): camera centre by great-circle interpolation, zoom linear in log scale,
   coarse Natural Earth 1:50m data while far away, 1:10m data (cross-faded) once close. */
(function () {
  "use strict";
  var U = Pitch.util, TH = Pitch.theme;
  var K0 = 470, K1 = 150000;            // projection scale in px per radian: whole globe -> about 40 km across
  var EARTH_KM = 6371;
  var START = [-30, 14];                // lon, lat: over the Atlantic

  Pitch.globe = function (parent) {
    var canvas = U.canvas(parent, Pitch.W, Pitch.H);
    var ctx = U.sizeCanvas(canvas);
    var dom = Pitch.fig("G4"), hig = Pitch.fig("G5"), port = Pitch.fig("G2");
    var target = [dom.lon, dom.lat];
    var fly = d3.geoInterpolate(START, target);
    var proj = d3.geoOrthographic().clipAngle(90).precision(0.6);
    var grat = d3.geoGraticule10();
    var world = Pitch.geo.world, cl = Pitch.geo.chile;
    var stars = U.range(140).map(function (i) { return [U.rand(i) * Pitch.W, U.rand(i + 400) * Pitch.H, 0.6 + U.rand(i + 900) * 1.6, U.rand(i + 1300)]; });
    var cache = {};
    function col(n) { return (cache[n] = cache[n] || TH.token(n)); }

    function camera(u) {
      var pc = d3.easeCubicInOut(U.sub(u, 0.0, 0.6));
      var lk = U.lerp(Math.log(K0), Math.log(K1), d3.easeSinInOut(u));
      return { c: fly(pc), k: Math.exp(lk) };
    }
    function setProj(cam) {
      proj.rotate([-cam.c[0], -cam.c[1]]).scale(cam.k).translate([Pitch.W / 2, Pitch.H / 2]);
    }
    function alphaLod(k) { return d3.easeCubicInOut(U.sub(Math.log(k), Math.log(5000), Math.log(16000))); }

    function fillPath(path, fill, stroke, lw, alpha) {
      ctx.globalAlpha = alpha;
      if (fill) { ctx.fillStyle = fill; ctx.fill(path); }
      if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw; ctx.lineJoin = "round"; ctx.stroke(path); }
      ctx.globalAlpha = 1;
    }
    function make(geo) {
      var p = new Path2D();
      d3.geoPath(proj, p)(geo);
      return p;
    }
    function label(text, xy, size, alpha, color, dy) {
      if (!xy || alpha <= 0) return;
      ctx.globalAlpha = alpha;
      ctx.font = "700 " + size + "px " + col("--font-display");
      ctx.fillStyle = color || col("--c-fg");
      ctx.textAlign = "center";
      ctx.shadowColor = col("--c-bg"); ctx.shadowBlur = 12;
      ctx.fillText(text, xy[0], xy[1] + (dy || 0));
      ctx.shadowBlur = 0; ctx.globalAlpha = 1;
    }

    /* Fine layer (1:10m): drawn on its own canvas and cross-faded as one group, so land over
       land keeps its colour while the detail fades in. */
    var layer = null, lctx = null;
    function fine(a) {
      var main = ctx, target = main;
      if (a < 0.999) {
        if (!layer || layer.width !== canvas.width) { layer = document.createElement("canvas"); layer.width = canvas.width; layer.height = canvas.height; lctx = layer.getContext("2d"); }
        lctx.setTransform(1, 0, 0, 1, 0, 0); lctx.clearRect(0, 0, layer.width, layer.height);
        lctx.setTransform(canvas._r, 0, 0, canvas._r, 0, 0);
        ctx = lctx; target = lctx;
      }
      fillPath(make(cl.box), col("--c-ocean"), null, 0, 1);
      var coast = make(cl.land);
      [60, 36, 16].forEach(function (w, i) { ctx.globalAlpha = 0.05 + i * 0.03; ctx.strokeStyle = col("--c-blue"); ctx.lineWidth = w; ctx.lineJoin = "round"; ctx.stroke(coast); });
      ctx.globalAlpha = 1;
      fillPath(coast, col("--c-land"), col("--c-land-line"), 2.2, 1);
      fillPath(make(cl.region), col("--c-blue"), col("--c-blue"), 3, 0.2);
      ctx = main;
      if (target !== main) { main.save(); main.setTransform(1, 0, 0, 1, 0, 0); main.globalAlpha = a; main.drawImage(layer, 0, 0); main.restore(); }
    }

    function render(u) {
      var r = canvas._r, cam = camera(u), k = cam.k, a10 = alphaLod(k);
      ctx.setTransform(r, 0, 0, r, 0, 0);
      ctx.clearRect(0, 0, Pitch.W, Pitch.H);
      ctx.fillStyle = col("--c-bg"); ctx.fillRect(0, 0, Pitch.W, Pitch.H);
      setProj(cam);
      var far = 1 - U.sub(Math.log(k), Math.log(900), Math.log(4000));
      stars.forEach(function (s) { ctx.globalAlpha = far * (0.25 + 0.5 * s[3]); ctx.fillStyle = col("--c-star"); ctx.fillRect(s[0], s[1], s[2], s[2]); });
      ctx.globalAlpha = 1;
      var sphere = make({ type: "Sphere" });
      ctx.fillStyle = col("--c-ocean"); ctx.fill(sphere);
      if (far > 0) { ctx.save(); ctx.shadowColor = col("--c-glow"); ctx.shadowBlur = 50; fillPath(sphere, null, col("--c-blue"), 3, far * 0.8); ctx.restore(); }
      fillPath(make(grat), null, col("--c-blue"), 1, 0.13 * (1 - U.sub(Math.log(k), Math.log(500), Math.log(3500))));

      if (a10 < 1) {
        var land = make(world.land);
        fillPath(land, col("--c-land"), col("--c-land-line"), 1.2, 1);
        fillPath(make(world.chile), col("--c-blue"), col("--c-blue"), 2.4, 0.5 * (1 - a10));
      }
      if (a10 > 0) fine(a10);
      var lk = Math.log(k);
      label("CHILE", proj([-71.2, -33.2]), 34, U.sub(lk, Math.log(1200), Math.log(2400)) * (1 - U.sub(lk, Math.log(6000), Math.log(14000))), col("--c-blue"));
      label("Región de Coquimbo", proj([-70.9, -30.1]), 32, U.sub(lk, Math.log(5000), Math.log(10000)) * (1 - U.sub(lk, Math.log(40000), Math.log(80000))), col("--c-blue"));
      scaleBar(k);
      var near = U.sub(lk, Math.log(45000), Math.log(90000));
      label(hig.label_es, proj([hig.lon, hig.lat]), 28, near, col("--c-muted"), -14);
      label(port.label_es, proj([port.lon, port.lat]), 28, near, col("--c-muted"), -14);
      dot(proj([hig.lon, hig.lat]), 6, col("--c-muted"), near);
      dot(proj([port.lon, port.lat]), 6, col("--c-muted"), near);
      marker(u, k);
      readout(cam.c, u);
    }

    function dot(xy, rad, color, alpha) {
      if (!xy || alpha <= 0) return;
      ctx.globalAlpha = alpha; ctx.fillStyle = color; ctx.beginPath(); ctx.arc(xy[0], xy[1], rad, 0, 6.2832); ctx.fill(); ctx.globalAlpha = 1;
    }
    function marker(u, k) {
      var xy = proj(target);
      if (!xy) return;
      var appear = U.sub(Math.log(k), Math.log(600), Math.log(1500));
      var ms = u * 7200, y = col("--c-yellow");
      var big = U.sub(u, 0.8, 1);
      for (var i = 0; i < 3; i++) {
        var ph = ((ms / 1400) + i / 3) % 1;
        var rad = (8 + ph * (22 + 90 * big));
        ctx.globalAlpha = appear * (1 - ph) * 0.8; ctx.strokeStyle = y; ctx.lineWidth = 3;
        ctx.beginPath(); ctx.arc(xy[0], xy[1], rad, 0, 6.2832); ctx.stroke();
      }
      ctx.globalAlpha = appear; ctx.fillStyle = y; ctx.shadowColor = y; ctx.shadowBlur = 24;
      ctx.beginPath(); ctx.arc(xy[0], xy[1], 7 + 5 * big, 0, 6.2832); ctx.fill();
      ctx.shadowBlur = 0; ctx.globalAlpha = 1;
      label(dom.label_es, xy, 40, U.sub(u, 0.84, 0.94), y, -34);
    }
    function scaleBar(k) {
      var kmPx = EARTH_KM / k, target = kmPx * 200, p = Math.pow(10, Math.floor(Math.log10(target)));
      var nice = [1, 2, 5, 10].map(function (m) { return m * p; }).filter(function (v) { return v <= target * 1.25; }).pop();
      var w = nice / kmPx, x = 110, y = Pitch.H - 74;
      ctx.strokeStyle = col("--c-fg"); ctx.lineWidth = 3; ctx.globalAlpha = 0.9;
      ctx.beginPath(); ctx.moveTo(x, y - 12); ctx.lineTo(x, y); ctx.lineTo(x + w, y); ctx.lineTo(x + w, y - 12); ctx.stroke();
      ctx.fillStyle = col("--c-fg"); ctx.font = "28px " + col("--font-mono"); ctx.textAlign = "left";
      ctx.fillText(U.int(nice) + " km", x, y - 24); ctx.globalAlpha = 1;
    }
    function readout(c, u) {
      var lat = Math.abs(c[1]), lon = Math.abs(c[0]);
      ctx.fillStyle = col("--c-muted"); ctx.font = "28px " + col("--font-mono"); ctx.textAlign = "right";
      ctx.fillText(U.dec(lat, 2) + "° " + (c[1] < 0 ? "S" : "N") + "   " + U.dec(lon, 2) + "° " + (c[0] < 0 ? "O" : "E"), Pitch.W - 110, Pitch.H - 74);
    }
    return {
      canvas: canvas,
      render: render,
      resize: function () { ctx = U.sizeCanvas(canvas); },
      markerXY: function () { setProj(camera(1)); return proj(target); },
      destroy: function () { canvas.remove(); },
    };
  };
})();
