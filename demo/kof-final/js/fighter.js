window.KOF = window.KOF || {};
window.KOF.Fighter = class Fighter {
  constructor({ x, y, color, playerNum, name, facing }) {
    this.x = x;
    this.y = y;
    this.color = color;
    this.playerNum = playerNum;
    this.name = name;
    this.facing = facing;

    this.hp = 100;
    this.maxHp = 100;

    this.vx = 0;
    this.vy = 0;

    this.state = 'idle';

    // Attack timers (in seconds)
    this._attackTimer = 0;    // time remaining in current attack (active + recovery)
    this._attackActive = 0;   // time remaining in active window
    this._attackType = null;  // 'punch' | 'kick' | null
    this._attackHit = false;  // whether this swing already landed

    this._hitTimer = 0;       // time remaining in hit stun

    this.W = 60;
    this.H = 110;
  }

  _onGround(groundY) {
    return this.y >= groundY;
  }

  update(dt, opponent, stageWidth, groundY) {
    if (this.state === 'ko') return;

    const input = window.KOF.input;
    const onGround = this._onGround(groundY);

    // --- Hit stun ---
    if (this.state === 'hit') {
      this._hitTimer -= dt;
      if (this._hitTimer <= 0) {
        this._hitTimer = 0;
        this.state = this.hp <= 0 ? 'ko' : 'idle';
      }
    }

    // --- Attack timers ---
    if (this._attackTimer > 0) {
      this._attackTimer -= dt;
      if (this._attackActive > 0) {
        this._attackActive -= dt;
        if (this._attackActive <= 0) {
          this._attackActive = 0;
        }
      }
      if (this._attackTimer <= 0) {
        this._attackTimer = 0;
        this._attackType = null;
        this._attackHit = false;
        if (this.state === 'punch' || this.state === 'kick') {
          this.state = 'idle';
        }
      }
    }

    const canAct = this.state !== 'hit' && this.state !== 'ko';
    const isAttacking = this._attackTimer > 0;

    // --- New attacks ---
    if (canAct && !isAttacking && onGround) {
      if (input.isDown(this.playerNum, 'punch')) {
        this.state = 'punch';
        this._attackType = 'punch';
        this._attackTimer = 0.250;
        this._attackActive = 0.120;
        this._attackHit = false;
      } else if (input.isDown(this.playerNum, 'kick')) {
        this.state = 'kick';
        this._attackType = 'kick';
        this._attackTimer = 0.350;
        this._attackActive = 0.180;
        this._attackHit = false;
      }
    }

    // --- Movement ---
    if (canAct && !isAttacking) {
      this.vx = 0;
      if (input.isDown(this.playerNum, 'left')) {
        this.vx = -260;
        if (onGround) this.state = 'walk';
      } else if (input.isDown(this.playerNum, 'right')) {
        this.vx = 260;
        if (onGround) this.state = 'walk';
      } else {
        if (onGround && this.state === 'walk') this.state = 'idle';
      }

      if (input.isDown(this.playerNum, 'up') && onGround) {
        this.vy = -750;
        this.state = 'jump';
      }
    } else if (isAttacking) {
      this.vx = 0;
    }

    // --- Gravity ---
    this.vy += 2000 * dt;

    // --- Position ---
    this.x += this.vx * dt;
    this.y += this.vy * dt;

    // --- Ground clamp ---
    if (this.y >= groundY) {
      this.y = groundY;
      this.vy = 0;
      if (this.state === 'jump') this.state = 'idle';
    }

    // --- Stage x clamp ---
    this.x = Math.max(30, Math.min(stageWidth - 30, this.x));

    // --- Auto-facing ---
    if (canAct && !isAttacking && this.state !== 'hit') {
      this.facing = opponent.x > this.x ? 1 : -1;
    }

    // --- Hit detection (this fighter's attack vs opponent) ---
    if (!this._attackHit) {
      const atk = this.getAttackBox();
      if (atk) {
        const body = opponent.getBodyBox();
        if (
          atk.x < body.x + body.w &&
          atk.x + atk.w > body.x &&
          atk.y < body.y + body.h &&
          atk.y + atk.h > body.y
        ) {
          opponent.takeHit(atk.damage, this.facing);
          this._attackHit = true;
        }
      }
    }
  }

  getBodyBox() {
    return {
      x: this.x - this.W / 2,
      y: this.y - this.H,
      w: this.W,
      h: this.H,
    };
  }

  getAttackBox() {
    if (this._attackActive <= 0 || !this._attackType) return null;

    if (this._attackType === 'punch') {
      const boxW = 50;
      const boxH = 40;
      const bx = this.facing === 1
        ? this.x + this.W / 2
        : this.x - this.W / 2 - boxW;
      const by = this.y - this.H + 20; // upper-body height
      return { x: bx, y: by, w: boxW, h: boxH, damage: 8 };
    }

    if (this._attackType === 'kick') {
      const boxW = 65;
      const boxH = 50;
      const bx = this.facing === 1
        ? this.x + this.W / 2
        : this.x - this.W / 2 - boxW;
      const by = this.y - this.H / 2; // lower-body height
      return { x: bx, y: by, w: boxW, h: boxH, damage: 12 };
    }

    return null;
  }

  takeHit(damage, knockbackDir) {
    if (this.state === 'ko') return;
    this.hp = Math.max(0, this.hp - damage);
    this.vx = knockbackDir * 220;
    this._hitTimer = 0.250;
    this._attackTimer = 0;
    this._attackActive = 0;
    this._attackType = null;
    this._attackHit = false;
    this.state = this.hp <= 0 ? 'ko' : 'hit';
  }

  isKO() {
    return this.hp <= 0;
  }

  render(ctx) {
    const { x, y, W, H, color, facing, state } = this;
    const headR = 18;
    const headCX = x;
    const headCY = y - H - headR + 5;

    ctx.save();

    if (state === 'ko') {
      // Lying on back: rotate 90° around feet
      ctx.translate(x, y);
      ctx.rotate(Math.PI / 2 * facing);
      ctx.translate(-x, -y);
    } else if (state === 'hit') {
      ctx.translate(x, y);
      ctx.rotate(0.15 * facing);
      ctx.translate(-x, -y);
    }

    // Body
    ctx.fillStyle = color;
    ctx.fillRect(x - W / 2, y - H, W, H);
    ctx.strokeStyle = '#000';
    ctx.lineWidth = 2;
    ctx.strokeRect(x - W / 2, y - H, W, H);

    // Head
    ctx.beginPath();
    ctx.arc(headCX, headCY, headR, 0, Math.PI * 2);
    ctx.fillStyle = color;
    ctx.fill();
    ctx.stroke();

    // Punch arm
    if (state === 'punch' && this._attackActive > 0) {
      const armW = 50;
      const armH = 14;
      const armX = facing === 1 ? x + W / 2 : x - W / 2 - armW;
      const armY = y - H + 20 + (40 - armH) / 2;
      ctx.fillStyle = color;
      ctx.fillRect(armX, armY, armW, armH);
      ctx.strokeRect(armX, armY, armW, armH);
    }

    // Kick leg
    if (state === 'kick' && this._attackActive > 0) {
      const legW = 65;
      const legH = 18;
      const legX = facing === 1 ? x + W / 2 : x - W / 2 - legW;
      const legY = y - H / 2 + (50 - legH) / 2;
      ctx.fillStyle = color;
      ctx.fillRect(legX, legY, legW, legH);
      ctx.strokeRect(legX, legY, legW, legH);
    }

    ctx.restore();
  }
};
