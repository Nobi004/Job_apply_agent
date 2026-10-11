// Recovery app redirect after the short frontend has passed deployment checks.
const http = require('node:http');
const destination = 'https://careeros-app.azurewebsites.net';

http.createServer((request, response) => {
  response.setHeader('Cache-Control', 'no-store');
  response.setHeader('X-Content-Type-Options', 'nosniff');
  if (!['GET', 'HEAD'].includes(request.method)) {
    response.writeHead(409, { 'Content-Type': 'application/json' });
    response.end(JSON.stringify({ detail: `Please sign in again at ${destination}` }));
    return;
  }
  const path = new URL(request.url, 'https://legacy.invalid');
  // Old-origin OAuth state cookies cannot validate a callback on the new origin.
  // Restart sign-in without forwarding authorization codes or state parameters.
  const location = path.pathname.startsWith('/api/auth/')
    ? `${destination}/login`
    : destination + path.pathname + path.search;
  response.writeHead(307, { Location: location });
  response.end();
}).listen(Number(process.env.PORT || 8080), '0.0.0.0');
