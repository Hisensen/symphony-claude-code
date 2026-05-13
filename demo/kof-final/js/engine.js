window.KOF = window.KOF || {};
window.KOF.engine = {
  start(canvas, scene) {
    const ctx = canvas.getContext('2d');
    let lastTime = performance.now();
    let rafId = null;
    let running = true;

    function loop(now) {
      if (!running) return;
      let dt = (now - lastTime) / 1000;
      if (dt > 0.05) dt = 0.05;
      lastTime = now;

      scene.update(dt);
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      scene.render(ctx, canvas.width, canvas.height);

      rafId = requestAnimationFrame(loop);
    }

    rafId = requestAnimationFrame(loop);

    return function stop() {
      running = false;
      if (rafId !== null) cancelAnimationFrame(rafId);
    };
  }
};
