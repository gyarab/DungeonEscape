export function ok(v, msg = 'expected truthy') { if (!v) throw new Error(msg); }
export function eq(a, b, msg = '') { if (a !== b) throw new Error(`${msg} expected ${JSON.stringify(b)} got ${JSON.stringify(a)}`); }
export function near(a, b, eps, msg = '') { if (Math.abs(a - b) > eps) throw new Error(`${msg} expected ${b}±${eps} got ${a}`); }
