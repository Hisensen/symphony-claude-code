window.KOF = window.KOF || {};

(function () {
  const pressed = new Set();

  const bindings = {
    1: {
      left:  'KeyA',
      right: 'KeyD',
      up:    'KeyW',
      down:  'KeyS',
      punch: 'KeyJ',
      kick:  'KeyK',
    },
    2: {
      left:  'ArrowLeft',
      right: 'ArrowRight',
      up:    'ArrowUp',
      down:  'ArrowDown',
      punch: 'Numpad1',
      kick:  'Numpad2',
    },
  };

  // Fallbacks for Player 2 when numpad is unavailable
  const fallbacks = {
    2: {
      punch: 'KeyN',
      kick:  'KeyM',
    },
  };

  const boundCodes = new Set(
    Object.values(bindings[1])
      .concat(Object.values(bindings[2]))
      .concat(Object.values(fallbacks[2]))
  );

  window.addEventListener('keydown', function (e) {
    if (boundCodes.has(e.code)) {
      e.preventDefault();
      pressed.add(e.code);
    }
  });

  window.addEventListener('keyup', function (e) {
    pressed.delete(e.code);
  });

  window.KOF.input = {
    isDown(playerNum, action) {
      const primary = bindings[playerNum] && bindings[playerNum][action];
      if (primary && pressed.has(primary)) return true;
      const fb = fallbacks[playerNum] && fallbacks[playerNum][action];
      if (fb && pressed.has(fb)) return true;
      return false;
    },
  };
}());
