window.KOF = window.KOF || {};
window.KOF.stage = {
  draw(ctx, w, h, groundY) {
    // Sky gradient
    const sky = ctx.createLinearGradient(0, 0, 0, groundY);
    sky.addColorStop(0, '#2a1a4a');
    sky.addColorStop(0.55, '#c8632f');
    sky.addColorStop(1, '#f0a050');
    ctx.fillStyle = sky;
    ctx.fillRect(0, 0, w, groundY);

    // Sun
    const sunX = w * 0.78;
    const sunY = h * 0.25;
    const sunR = 50;
    const sun = ctx.createRadialGradient(sunX, sunY, 0, sunX, sunY, sunR);
    sun.addColorStop(0, 'rgba(255, 250, 200, 0.95)');
    sun.addColorStop(0.4, 'rgba(255, 220, 80, 0.6)');
    sun.addColorStop(1, 'rgba(255, 180, 40, 0)');
    ctx.fillStyle = sun;
    ctx.beginPath();
    ctx.arc(sunX, sunY, sunR, 0, Math.PI * 2);
    ctx.fill();

    // Clouds
    ctx.fillStyle = 'rgba(30, 15, 50, 0.35)';
    const clouds = [
      { x: w * 0.15, y: h * 0.18, rx: 55, ry: 14 },
      { x: w * 0.52, y: h * 0.12, rx: 70, ry: 16 },
    ];
    clouds.forEach(({ x, y, rx, ry }) => {
      ctx.beginPath();
      ctx.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2);
      ctx.fill();
    });

    // Distant mountains
    ctx.fillStyle = 'rgba(40, 20, 60, 0.7)';
    // Left mountain group
    ctx.beginPath();
    ctx.moveTo(0, groundY);
    ctx.lineTo(0, groundY - 80);
    ctx.lineTo(w * 0.08, groundY - 115);
    ctx.lineTo(w * 0.16, groundY - 70);
    ctx.lineTo(w * 0.22, groundY - 100);
    ctx.lineTo(w * 0.32, groundY - 55);
    ctx.lineTo(w * 0.32, groundY);
    ctx.closePath();
    ctx.fill();
    // Right mountain group
    ctx.beginPath();
    ctx.moveTo(w * 0.58, groundY);
    ctx.lineTo(w * 0.58, groundY - 60);
    ctx.lineTo(w * 0.67, groundY - 110);
    ctx.lineTo(w * 0.75, groundY - 75);
    ctx.lineTo(w * 0.83, groundY - 120);
    ctx.lineTo(w * 0.92, groundY - 65);
    ctx.lineTo(w, groundY - 50);
    ctx.lineTo(w, groundY);
    ctx.closePath();
    ctx.fill();

    // Ground
    ctx.fillStyle = '#3a2a1a';
    ctx.fillRect(0, groundY, w, h - groundY);

    // Platform edge band
    ctx.fillStyle = '#5a4030';
    ctx.fillRect(0, groundY, w, 8);

    // Floor line
    ctx.strokeStyle = '#1a0e08';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(0, groundY);
    ctx.lineTo(w, groundY);
    ctx.stroke();
  }
};
