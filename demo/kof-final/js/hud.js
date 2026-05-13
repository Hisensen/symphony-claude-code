window.KOF = window.KOF || {};
window.KOF.hud = {
  draw(ctx, w, h, p1, p2, timeLeft, centerMessage) {
    const BAR_X = 30;
    const BAR_Y = 20;
    const BAR_W = 420;
    const BAR_H = 28;

    // Semi-transparent top bar background
    ctx.save();
    ctx.fillStyle = 'rgba(0,0,0,0.35)';
    ctx.fillRect(0, 0, w, 90);

    // --- Player 1 health bar (left, fills from right edge inward) ---
    const p1MaxHp = p1.maxHp !== undefined ? p1.maxHp : 100;
    const p1Ratio = Math.max(0, Math.min(1, p1.hp / p1MaxHp));

    // Empty bar background
    ctx.fillStyle = 'rgba(80,0,0,0.6)';
    ctx.fillRect(BAR_X, BAR_Y, BAR_W, BAR_H);

    // Filled portion (from right edge inward)
    const p1FillW = BAR_W * p1Ratio;
    if (p1FillW > 0) {
      const p1Grad = ctx.createLinearGradient(0, BAR_Y, 0, BAR_Y + BAR_H);
      p1Grad.addColorStop(0, '#ff6060');
      p1Grad.addColorStop(1, '#cc0000');
      ctx.fillStyle = p1Grad;
      ctx.fillRect(BAR_X + (BAR_W - p1FillW), BAR_Y, p1FillW, BAR_H);
    }

    // Border
    ctx.strokeStyle = '#ffffff';
    ctx.lineWidth = 2;
    ctx.strokeRect(BAR_X, BAR_Y, BAR_W, BAR_H);

    // P1 name label
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 13px sans-serif';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'alphabetic';
    ctx.fillText(p1.name || 'P1', BAR_X, BAR_Y - 6);

    // --- Player 2 health bar (right, fills from left edge inward) ---
    const p2MaxHp = p2.maxHp !== undefined ? p2.maxHp : 100;
    const p2Ratio = Math.max(0, Math.min(1, p2.hp / p2MaxHp));
    const p2BarX = w - BAR_X - BAR_W;

    // Empty bar background
    ctx.fillStyle = 'rgba(0,0,80,0.6)';
    ctx.fillRect(p2BarX, BAR_Y, BAR_W, BAR_H);

    // Filled portion (from left edge inward)
    const p2FillW = BAR_W * p2Ratio;
    if (p2FillW > 0) {
      const p2Grad = ctx.createLinearGradient(0, BAR_Y, 0, BAR_Y + BAR_H);
      p2Grad.addColorStop(0, '#6060ff');
      p2Grad.addColorStop(1, '#0000cc');
      ctx.fillStyle = p2Grad;
      ctx.fillRect(p2BarX, BAR_Y, p2FillW, BAR_H);
    }

    // Border
    ctx.strokeStyle = '#ffffff';
    ctx.lineWidth = 2;
    ctx.strokeRect(p2BarX, BAR_Y, BAR_W, BAR_H);

    // P2 name label
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 13px sans-serif';
    ctx.textAlign = 'right';
    ctx.textBaseline = 'alphabetic';
    ctx.fillText(p2.name || 'P2', w - BAR_X, BAR_Y - 6);

    // --- Timer ---
    const timerVal = Math.max(0, Math.ceil(timeLeft));
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 48px sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'alphabetic';
    ctx.fillText(String(timerVal), w / 2, 62);

    // --- Center message ---
    if (centerMessage && centerMessage.length > 0) {
      const scale = 1 + 0.04 * Math.sin(performance.now() / 180);
      ctx.save();
      ctx.translate(w / 2, h / 2);
      ctx.scale(scale, scale);
      ctx.font = 'bold 96px sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.strokeStyle = '#000000';
      ctx.lineWidth = 4;
      ctx.strokeText(centerMessage, 0, 0);
      ctx.fillStyle = '#ffffff';
      ctx.fillText(centerMessage, 0, 0);
      ctx.restore();
    }

    ctx.restore();
  }
};
