// Desktop and touch controls (UX-001, UX-002). Produces one input frame per tick for the sim:
// {forward, strafe, yaw, pitch, sprint, sneak, pressed:Set}. Held inputs clear on blur and pause.
const ACTIONS = { KeyE: 'interact', KeyQ: 'stone', KeyG: 'decoy', KeyR: 'wedge', KeyF: 'lantern', KeyL: 'setLantern', KeyK: 'oil', Digit1: 'potion1', Digit2: 'potion2', KeyV: 'mirror', KeyM: 'map', KeyI: 'guide', Escape: 'pause' };
const MOVE = { KeyW: 'f', ArrowUp: 'f', KeyS: 'b', ArrowDown: 'b', KeyA: 'l', ArrowLeft: 'l', KeyD: 'r', ArrowRight: 'r' };
const GAME_KEYS = new Set([...Object.keys(ACTIONS), ...Object.keys(MOVE), 'ShiftLeft', 'ShiftRight', 'KeyC', 'Space', 'Tab']);

export class Input {
  constructor(canvas) {
    this.canvas = canvas;
    this.held = new Set();
    this.pressed = new Set();
    this.yaw = 0; this.pitch = 0;
    this.sensitivity = 1;
    this.active = false;          // a run is being played
    this.operatorKeys = false;    // co-op: arrow keys belong to the operator (FND-004)
    this.touch = { move: null, look: null, mx: 0, my: 0, sprint: false, sneak: false };
    this.onAction = null;
    addEventListener('keydown', e => this.keydown(e), { capture: true });
    addEventListener('keyup', e => this.keyup(e), { capture: true });
    addEventListener('blur', () => this.clear());
    document.addEventListener('visibilitychange', () => { if (document.hidden) this.clear(); });
    document.addEventListener('mousemove', e => this.mouse(e));
    canvas.addEventListener('click', () => { if (this.active) this.lock(); });
    document.addEventListener('pointerlockchange', () => { if (!document.pointerLockElement && this.active) this.onLockLost?.(); });
    document.addEventListener('pointerlockerror', () => { this.lockDenied = true; });
  }
  setActive(on) { this.active = on; this.clear(); }
  lock() {
    if (matchMedia('(pointer: coarse)').matches) return;
    try { const r = this.canvas.requestPointerLock?.(); r?.catch?.(() => { this.lockDenied = true; }); }
    catch { this.lockDenied = true; }
  }
  unlock() { if (document.pointerLockElement) document.exitPointerLock?.(); }
  clear() { this.held.clear(); this.pressed.clear(); this.touch.mx = this.touch.my = 0; this.touch.sprint = false; }
  // a new run starts with run and sneak switched off
  resetToggles() { this.touch.sprintLatch = false; this.touch.sneak = false; this.touch.sprint = false; document.querySelectorAll('#t-run, #t-sneak').forEach(b => b.classList.remove('on')); }
  keydown(e) {
    if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement || e.target instanceof HTMLSelectElement) return;
    if (!this.active) { if (e.code === 'Escape' || e.code === 'KeyI') this.onAction?.(ACTIONS[e.code], e); return; }
    if (e.ctrlKey || e.metaKey || e.altKey) return;   // never a gameplay modifier; leave browser shortcuts alone
    if (GAME_KEYS.has(e.code)) e.preventDefault();
    if (this.operatorKeys && e.code.startsWith('Arrow')) { this.onOperator?.(e.code); return; }
    if (e.repeat) return;
    this.held.add(e.code);
    const a = ACTIONS[e.code];
    if (a) {
      if (a === 'pause' || a === 'map' || a === 'guide') this.onAction?.(a, e);
      else this.pressed.add(a);
    }
  }
  keyup(e) { this.held.delete(e.code); if (this.active && GAME_KEYS.has(e.code)) e.preventDefault(); }
  mouse(e) {
    if (!this.active || document.pointerLockElement !== this.canvas) return;
    const k = 0.0022 * this.sensitivity;
    this.yaw -= e.movementX * k;
    this.pitch = Math.max(-1.3, Math.min(1.3, this.pitch - e.movementY * k));
  }
  press(action) { this.pressed.add(action); }
  frame() {
    const h = this.held, t = this.touch;
    let forward = (h.has('KeyW') || (!this.operatorKeys && h.has('ArrowUp')) ? 1 : 0) - (h.has('KeyS') || (!this.operatorKeys && h.has('ArrowDown')) ? 1 : 0);
    let strafe = (h.has('KeyD') || (!this.operatorKeys && h.has('ArrowRight')) ? 1 : 0) - (h.has('KeyA') || (!this.operatorKeys && h.has('ArrowLeft')) ? 1 : 0);
    if (t.move) { forward = -t.my; strafe = t.mx; }
    const out = {
      forward, strafe, yaw: this.yaw, pitch: this.pitch,
      sprint: h.has('ShiftLeft') || h.has('ShiftRight') || t.sprint,
      sneak: h.has('KeyC') || t.sneak,
      pressed: this.pressed,
    };
    this.pressed = new Set();
    return out;
  }

  // ---------- touch: move joystick, drag-to-look, buttons ----------
  bindTouch(root) {
    const stick = root.querySelector('#stick'), knob = root.querySelector('#knob');
    const look = this.canvas;
    const area = root.querySelector('#touch-move');
    area.addEventListener('pointerdown', e => {
      e.preventDefault();
      area.setPointerCapture(e.pointerId);
      const r = area.getBoundingClientRect();
      this.touch.move = { id: e.pointerId, cx: e.clientX, cy: e.clientY };
      stick.style.left = (e.clientX - r.left) + 'px'; stick.style.top = (e.clientY - r.top) + 'px';
      stick.hidden = false;
      area.classList.add('used');
    });
    area.addEventListener('pointermove', e => {
      const m = this.touch.move;
      if (!m || m.id !== e.pointerId) return;
      const dx = e.clientX - m.cx, dy = e.clientY - m.cy, max = 50;
      const len = Math.hypot(dx, dy), k = len > max ? max / len : 1;
      this.touch.mx = dx * k / max; this.touch.my = dy * k / max;
      knob.style.transform = `translate(${dx * k}px, ${dy * k}px)`;
      this.touch.sprint = len > max * 1.6 || this.touch.sprintLatch;
    });
    const endMove = e => { if (this.touch.move?.id === e.pointerId) { this.touch.move = null; this.touch.mx = this.touch.my = 0; this.touch.sprint = false; stick.hidden = true; knob.style.transform = ''; } };
    area.addEventListener('pointerup', endMove); area.addEventListener('pointercancel', endMove);
    look.addEventListener('pointerdown', e => { if (e.pointerType !== 'touch' || !this.active) return; this.touch.look = { id: e.pointerId, x: e.clientX, y: e.clientY }; });
    look.addEventListener('pointermove', e => {
      const l = this.touch.look;
      if (!l || l.id !== e.pointerId) return;
      const k = 0.005 * this.sensitivity;
      this.yaw -= (e.clientX - l.x) * k;
      this.pitch = Math.max(-1.3, Math.min(1.3, this.pitch - (e.clientY - l.y) * k));
      l.x = e.clientX; l.y = e.clientY;
    });
    const endLook = e => { if (this.touch.look?.id === e.pointerId) this.touch.look = null; };
    look.addEventListener('pointerup', endLook); look.addEventListener('pointercancel', endLook);
    // operator buttons for the two-player mission (FND-004)
    for (const b of root.querySelectorAll('[data-op]')) b.addEventListener('pointerdown', e => { e.preventDefault(); e.stopPropagation(); this.onOperator?.(b.dataset.op); });
    for (const b of root.querySelectorAll('[data-act]')) {
      b.addEventListener('pointerdown', e => {
        e.preventDefault(); e.stopPropagation();
        const a = b.dataset.act;
        if (a === 'sprint') { this.touch.sprintLatch = !this.touch.sprintLatch; this.touch.sprint = this.touch.sprintLatch; b.classList.toggle('on', this.touch.sprintLatch); }
        else if (a === 'sneak') { this.touch.sneak = !this.touch.sneak; b.classList.toggle('on', this.touch.sneak); }
        else if (a === 'pause' || a === 'map' || a === 'guide') this.onAction?.(a, e);
        else this.pressed.add(a);
      });
    }
  }
}
export { ACTIONS };
