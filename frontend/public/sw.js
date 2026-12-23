const STATIC_CACHE = 'strick-analysis-static-v2'
const API_CACHE = 'strick-analysis-api-v1'
const APP_SHELL = [
  '/',
  '/index.html',
  '/manifest.webmanifest',
  '/icons/favicon.ico',
  '/icons/favicon-16.png',
  '/icons/favicon-32.png',
  '/icons/apple-touch-icon.png',
  '/icons/icon-192.png',
  '/icons/icon-512.png',
  '/icons/icon-512-maskable.png',
  '/icons/logo-lockup.png',
]
const CURRENT_CACHES = [STATIC_CACHE, API_CACHE]

async function precacheAppShell() {
  const cache = await caches.open(STATIC_CACHE)
  const response = await fetch('/')
  if (!response.ok) {
    throw new Error(`Impossible de charger l’application (${response.status}).`)
  }

  const html = await response.text()
  const assets = [...html.matchAll(/(?:src|href)="([^"]+\.(?:js|css))"/g)]
    .map((match) => match[1])
    .filter((asset) => asset.startsWith('/') && !asset.startsWith('//'))

  await cache.addAll([...APP_SHELL, ...assets])
}

self.addEventListener('install', (event) => {
  event.waitUntil(
    precacheAppShell().then(() => self.skipWaiting()),
  )
})

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((cacheNames) => Promise.all(
        cacheNames
          .filter((cacheName) =>
            cacheName.startsWith('strick-analysis-') && !CURRENT_CACHES.includes(cacheName),
          )
          .map((cacheName) => caches.delete(cacheName)),
      ))
      .then(() => self.clients.claim()),
  )
})

async function networkFirst(request, cacheName, fallbackRequest) {
  const cache = await caches.open(cacheName)
  let response

  try {
    response = await fetch(request)
  } catch (networkError) {
    const cachedResponse = await cache.match(request)
      ?? (fallbackRequest ? await cache.match(fallbackRequest) : undefined)
    if (cachedResponse) return cachedResponse
    throw networkError
  }

  if (response.ok) {
    try {
      await cache.put(request, response.clone())
    } catch (cacheError) {
      console.error('Impossible de mettre la réponse en cache.', cacheError)
    }
  }

  return response
}

self.addEventListener('fetch', (event) => {
  const { request } = event
  if (request.method !== 'GET') return

  const url = new URL(request.url)
  if (url.origin !== self.location.origin) return

  if (url.pathname === '/model-training-status.json') {
    event.respondWith(fetch(request, { cache: 'no-store' }))
    return
  }

  if (url.pathname === '/api/matches') {
    event.respondWith(networkFirst(request, API_CACHE))
    return
  }

  if (url.pathname.startsWith('/api/')) return

  if (request.mode === 'navigate') {
    event.respondWith(networkFirst(request, STATIC_CACHE, '/index.html'))
    return
  }

  event.respondWith(networkFirst(request, STATIC_CACHE))
})
