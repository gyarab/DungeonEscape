// Mode menus and side content register themselves here (campaign, side maps, demo, contracts,
// expedition, rescue, co-op, workshop, friend challenges, practice tutorial, evidence wall).
export const modes = {};
export function registerMode(name, fn) { modes[name] = fn; }
