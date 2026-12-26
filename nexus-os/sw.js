/* Nexus OS service worker -- cache shell assets so the installed
   (home-screen) app opens offline. NexusCord itself is live-only
   (cross-origin) and always fetched from the network.
   Registered only in secure http(s) contexts (see index.html);
   file:// installs (copy-to-device / APK) don't use this. */
var CACHE = "nexus-os-v1";
var CORE = [
  "./",
  "index.html",
  "manifest.webmanifest",
  "css/nexus.css",
  "css/nexuscord.css",
  "js/libdata.js",
  "js/libparse.js",
  "js/nexus.js",
  "icons/icon-192.png",
  "icons/icon-512.png"
];

self.addEventListener("install", function (e) {
  e.waitUntil(
    caches.open(CACHE).then(function (c) { return c.addAll(CORE); })
      .then(function () { return self.skipWaiting(); })
  );
});

self.addEventListener("activate", function (e) {
  e.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.map(function (k) {
        return k === CACHE ? null : caches.delete(k);
      }));
    }).then(function () { return self.clients.claim(); })
  );
});

self.addEventListener("fetch", function (e) {
  var url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== self.location.origin) return;
  e.respondWith(
    caches.match(e.request).then(function (hit) {
      var network = fetch(e.request).then(function (res) {
        if (res.ok) {
          var copy = res.clone();
          caches.open(CACHE).then(function (c) { c.put(e.request, copy); });
        }
        return res;
      }).catch(function () { return hit; });
      return hit || network;
    })
  );
});
