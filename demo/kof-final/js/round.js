window.KOF = window.KOF || {};
window.KOF.Round = class Round {
  constructor({ duration = 60 } = {}) {
    this.duration = duration;
    this.timeLeft = duration;
    this.message = null;
    this.winner = null;
    this.ended = false;
    this.fightActive = false;

    this._phase = 'intro';
    this._introTimer = 0;
    this._overTimer = 0;
  }

  update(dt, p1, p2) {
    if (this.ended) {
      return {
        fightActive: false,
        ended: true,
        winner: this.winner,
        message: this.message,
        timeLeft: this.timeLeft,
      };
    }

    if (this._phase === 'intro') {
      this._introTimer += dt;

      if (this._introTimer < 1.0) {
        this.message = 'READY';
        this.fightActive = false;
      } else if (this._introTimer < 2.0) {
        this.message = 'FIGHT!';
        this.fightActive = false;
      } else {
        this._phase = 'fight';
        this.message = null;
        this.fightActive = true;
      }
    }

    if (this._phase === 'fight') {
      this.timeLeft = Math.max(0, this.timeLeft - dt);

      const p1KO = p1.isKO();
      const p2KO = p2.isKO();

      if (p1KO || p2KO) {
        if (p1KO && p2KO) {
          this.winner = 0;
        } else if (p1KO) {
          this.winner = 2;
        } else {
          this.winner = 1;
        }
        this._phase = 'over';
        this._overTimer = 0;
        this._overByKO = true;
        this.message = 'K.O.!';
        this.fightActive = false;
      } else if (this.timeLeft <= 0) {
        if (p1.hp > p2.hp) {
          this.winner = 1;
        } else if (p2.hp > p1.hp) {
          this.winner = 2;
        } else {
          this.winner = 0;
        }
        this._phase = 'over';
        this._overTimer = 0;
        this._overByKO = false;
        this.message = 'TIME UP';
        this.fightActive = false;
      }
    }

    if (this._phase === 'over') {
      this._overTimer += dt;

      if (!this._overByKO) {
        if (this._overTimer < 1.0) {
          this.message = 'TIME UP';
        } else {
          this.message = 'K.O.!';
        }
      } else {
        this.message = 'K.O.!';
      }

      if (this._overTimer >= 3.0) {
        this.ended = true;
      }

      this.fightActive = false;
    }

    return {
      fightActive: this.fightActive,
      ended: this.ended,
      winner: this.winner,
      message: this.message,
      timeLeft: this.timeLeft,
    };
  }
};
