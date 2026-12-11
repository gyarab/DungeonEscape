// Flicker of a failing lamp, for the power plant's wall lights (used by the preview; the game can
// import it too). flicker(t, seed) -> brightness, 0 (out) to about 1 (full), for time t in seconds.
// It has no state: the same t and seed always give the same value, so every lamp can have its own
// seed and nothing needs to be stored. Multiply the lamp's emissive intensity and its light by it.
export function flicker(t,seed=0,kind='tube'){
  const hash=n=>{ const x=Math.sin(n*127.1+seed*311.7)*43758.5453; return x-Math.floor(x); };
  const slot=Math.floor(t/.09);                       // the lamp decides anew every 90 ms
  const spell=Math.floor(t/3.7), mood=hash(spell*7.3+1.7);   // and every 3.7 s it is in a new mood
  const r=hash(slot*1.31+spell*17.9);
  let level=1;
  if(mood<.3) level=r<.45?.06:r<.7?.45:1;             // a bad spell: stutters between out, half and full
  else if(mood<.38) level=.25+.1*r;                   // a brown-out: glows dull for the whole spell
  else if(r<.04) level=.08;                           // otherwise steady, with the odd blink
  if(kind==='bulb') level=.32+.68*level;   // a bulb browns out, it never goes fully dark              // a filament lamp dips, it does not go out
  return level*(.94+.06*Math.sin(t*314));             // mains shimmer
}
