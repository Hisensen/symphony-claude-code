// main.js — orchestrator-written glue that wires together the 6 modules that
// 6 parallel Claude agents created (engine, input, fighter, hud, round, stage).
(function () {
  const canvas = document.getElementById('game');
  const W = canvas.width;
  const H = canvas.height;
  const GROUND_Y = Math.floor(H * 0.85);

  const p1 = new KOF.Fighter({
    x: 250, y: GROUND_Y, color: '#d83a3a',
    playerNum: 1, name: 'PLAYER 1', facing: +1,
  });
  const p2 = new KOF.Fighter({
    x: W - 250, y: GROUND_Y, color: '#3a7fd8',
    playerNum: 2, name: 'PLAYER 2', facing: -1,
  });

  const round = new KOF.Round({ duration: 60 });

  // Track the most recent status from round.update so render can use it
  // (avoids calling update twice per frame).
  let lastStatus = { fightActive: false, ended: false, winner: 0, message: 'READY', timeLeft: 60 };

  const scene = {
    update(dt) {
      lastStatus = round.update(dt, p1, p2) || lastStatus;
      // Update fighters only while the round is in the active "fight" phase.
      if (lastStatus.fightActive) {
        p1.update(dt, p2, W, GROUND_Y);
        p2.update(dt, p1, W, GROUND_Y);
      }
    },
    render(ctx, w, h) {
      KOF.stage.draw(ctx, w, h, GROUND_Y);
      p1.render(ctx);
      p2.render(ctx);
      KOF.hud.draw(
        ctx, w, h, p1, p2,
        round.timeLeft !== undefined ? round.timeLeft : lastStatus.timeLeft,
        lastStatus.message
      );

      // Final winner banner once the round has fully ended.
      if (lastStatus.ended) {
        ctx.save();
        ctx.fillStyle = 'rgba(0,0,0,0.5)';
        ctx.fillRect(0, h * 0.62, w, 80);
        ctx.fillStyle = '#fff';
        ctx.font = 'bold 36px sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        const winnerText =
          lastStatus.winner === 1 ? 'PLAYER 1 WINS' :
          lastStatus.winner === 2 ? 'PLAYER 2 WINS' : 'DRAW';
        ctx.fillText(winnerText, w / 2, h * 0.62 + 40);
        ctx.fillStyle = '#bbb';
        ctx.font = '14px sans-serif';
        ctx.fillText('press F5 to restart', w / 2, h * 0.62 + 68);
        ctx.restore();
      }
    },
  };

  KOF.engine.start(canvas, scene);
})();
