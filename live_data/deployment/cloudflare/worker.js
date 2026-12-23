const ORIGIN = 'https://api.dane.gov.pl';

export default {
  async fetch(request, env) {
    if (!env.CATALOG_TOKEN || request.headers.get('Authorization') !== `Bearer ${env.CATALOG_TOKEN}`) {
      return new Response('Unauthorized', { status: 401 });
    }
    const url = new URL(request.url);
    const catalog = /^\/(?:resources(?:\/\d+)?|datasets\/\d+\/resources)\/?$/;
    const download = /^\/resources\/\d+(?:,[^/]+)?\/file\/?$/;
    const file = /^\/media\/resources\//;
    if (!['GET', 'HEAD'].includes(request.method) || !(catalog.test(url.pathname) || download.test(url.pathname) || file.test(url.pathname))) {
      return new Response('Not found', { status: 404 });
    }
    const upstream = new URL(url.pathname + url.search, ORIGIN);
    try {
      const response = await fetch(upstream, {
        method: request.method,
        redirect: 'manual',
        headers: { 'User-Agent': 'WarsawMarketMonitor/1.0 (public data research)' },
        signal: AbortSignal.timeout(45000),
        cf: { cacheTtl: 0 },
      });
      const headers = new Headers(response.headers);
      headers.set('Cache-Control', 'no-store');
      const location = headers.get('Location');
      if (location) {
        const destination = new URL(location, upstream);
        if (destination.origin === ORIGIN) {
          headers.set('Location', new URL(destination.pathname + destination.search, url.origin).href);
        }
      }
      return new Response(response.body, { status: response.status, headers });
    } catch (error) {
      return new Response(`Public catalog unavailable: ${error.name}`, { status: 502 });
    }
  },
};
