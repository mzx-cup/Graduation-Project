// Opt-in development diagnostic. No network requests, persistence or production UI.
export function startRenderingProbe() {
  const samples: number[] = [];
  let previous = 0, start = 0, longTasks = 0, longTaskMs = 0;
  const observer = new PerformanceObserver(list => {
    for (const e of list.getEntries()) { longTasks++; longTaskMs += e.duration; }
  });
  if (PerformanceObserver.supportedEntryTypes.includes('longtask')) observer.observe({entryTypes:['longtask']});
  function tick(now: number) {
    if (!start) start = now;
    if (previous) samples.push(now - previous);
    previous = now;
    if (now - start < 10000) { requestAnimationFrame(tick); return; }
    observer.disconnect();
    const sorted = [...samples].sort((a,b)=>a-b);
    console.info('RENDER_PROBE '+JSON.stringify({
      durationMs:now-start, frameCount:samples.length,
      medianFrameMs:sorted[Math.floor(sorted.length*.5)], p95FrameMs:sorted[Math.floor(sorted.length*.95)],
      framesOver33ms:samples.filter(n=>n>33.4).length, longTasks, longTaskMs,
      backdropSurfaces:[...document.querySelectorAll('.glass')].filter(e=>getComputedStyle(e).backdropFilter!=='none').length,
      canvases:document.querySelectorAll('canvas').length,
      infiniteAnimations:document.getAnimations().filter(a=>a.effect?.getTiming().iterations===Infinity).length,
      visibility:document.visibilityState, note:'10s rAF scheduling diagnostic; not a GPU/whole-device benchmark',
    }));
  }
  setTimeout(()=>requestAnimationFrame(tick),1500);
}
