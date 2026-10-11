// Exercise the real TypeScript modules with an absent customer session.
const assert = require('node:assert/strict');
const { test } = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('../frontend/node_modules/typescript');

function load(file, globals) {
  const module = { exports: {} };
  const source = fs.readFileSync(path.join(__dirname, '../frontend/src/lib', file), 'utf8');
  const compiled = ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.React, esModuleInterop: true },
  }).outputText;
  vm.runInNewContext(compiled, { module, exports: module.exports, process: { env: {} }, ...globals });
  return module.exports;
}

test('SQLite UTC timestamps and explicit timezone offsets identify the same instant', () => {
  const utils = load('utils.ts', { Date });
  for (const timestamp of ['2026-10-11T08:30:00', '2026-10-11T08:30:00Z', '2026-10-11T14:30:00+06:00']) {
    assert.equal(utils.parseUtcTimestamp(timestamp).toISOString(), '2026-10-11T08:30:00.000Z');
  }
});

for (const pathname of ['/admin', '/admin/login', '/admin/users', '/admin/cases', '/admin/dashboards', '/admin/audit', '/login', '/', '/career-home', '/administrator']) {
  test(`customer 401 redirect handling on ${pathname}`, async () => {
    const location = { pathname, href: pathname };
    const removed = [];
    const api = load('api.ts', {
      window: { location }, localStorage: { getItem: () => null, removeItem: key => removed.push(key) },
      fetch: async () => ({ status: 401 }), AbortController, setTimeout, clearTimeout,
    });
    await assert.rejects(api.getMe(), /Unauthorized/);
    const protectedCustomer = ['/career-home', '/administrator'].includes(pathname);
    assert.equal(location.href, protectedCustomer ? '/login' : pathname);
    assert.deepEqual(removed, ['careeros_token']);
  });
}

for (const pathname of ['/admin/login', '/admin/users', '/career-home', '/login']) {
  test(`customer AuthProvider session check on ${pathname}`, () => {
    let customerChecks = 0;
    const react = {
      createContext: () => ({ Provider: 'provider' }), createElement: () => null,
      useState: () => [null, () => {}], useEffect: effect => effect(), useCallback: value => value,
    };
    const auth = load('auth.tsx', {
      window: {}, localStorage: { getItem: () => null },
      require: name => {
        if (name === 'react') return react;
        if (name === 'next/navigation') return { usePathname: () => pathname };
        if (name === './api') return { getMe: () => { customerChecks++; return Promise.resolve(null); } };
        throw new Error(`Unexpected import ${name}`);
      },
    });
    auth.AuthProvider({ children: null });
    assert.equal(customerChecks, pathname.startsWith('/admin/') ? 0 : 1);
  });
}
