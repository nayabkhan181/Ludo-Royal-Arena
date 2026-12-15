/**
 * Ludo Royal Arena — Complete 4-Player Ludo Engine, 15x15 Board Renderer,
 * Animated 3D Dice, Step-by-Step Token Hopping & Tactical AI.
 */
(function () {
  const COLORS = ['red', 'green', 'yellow', 'blue'];

  const COLOR_META = {
    red: { label: 'Red', startOffset: 0, botName: 'Crimson Bot', baseRow: 0, baseCol: 0 },
    green: { label: 'Green', startOffset: 13, botName: 'Emerald Bot', baseRow: 0, baseCol: 9 },
    yellow: { label: 'Yellow', startOffset: 26, botName: 'Solar Bot', baseRow: 9, baseCol: 9 },
    blue: { label: 'Blue', startOffset: 39, botName: 'Cobalt Bot', baseRow: 9, baseCol: 0 },
  };

  // Exact 52-cell clockwise outer track (row, col) in 0..14
  const OUTER_TRACK = [
    [6, 1], [6, 2], [6, 3], [6, 4], [6, 5],
    [5, 6], [4, 6], [3, 6], [2, 6], [1, 6], [0, 6],
    [0, 7], [0, 8],
    [1, 8], [2, 8], [3, 8], [4, 8], [5, 8],
    [6, 9], [6, 10], [6, 11], [6, 12], [6, 13], [6, 14],
    [7, 14], [8, 14],
    [8, 13], [8, 12], [8, 11], [8, 10], [8, 9],
    [9, 8], [10, 8], [11, 8], [12, 8], [13, 8], [14, 8],
    [14, 7], [14, 6],
    [13, 6], [12, 6], [11, 6], [10, 6], [9, 6],
    [8, 5], [8, 4], [8, 3], [8, 2], [8, 1], [8, 0],
    [7, 0], [6, 0],
  ];

  // Safe outer track indices (4 start squares + 4 star squares)
  const SAFE_TRACK_INDICES = new Set([0, 8, 13, 21, 26, 34, 39, 47]);
  const STAR_ONLY_INDICES = new Set([8, 21, 34, 47]);

  // 5-cell colored home stretch for each color (progress 51..55)
  const HOME_STRETCH = {
    red: [[7, 1], [7, 2], [7, 3], [7, 4], [7, 5]],
    green: [[1, 7], [2, 7], [3, 7], [4, 7], [5, 7]],
    yellow: [[7, 13], [7, 12], [7, 11], [7, 10], [7, 9]],
    blue: [[13, 7], [12, 7], [11, 7], [10, 7], [9, 7]],
  };

  // Center finish triangle coordinates (row, col) for progress === 56
  const FINISH_SPOTS = {
    red: [[6.65, 6.28], [7.0, 6.32], [7.35, 6.28], [7.0, 6.56]],
    green: [[6.28, 6.65], [6.32, 7.0], [6.28, 7.35], [6.56, 7.0]],
    yellow: [[6.65, 7.72], [7.0, 7.68], [7.35, 7.72], [7.0, 7.44]],
    blue: [[7.72, 6.65], [7.68, 7.0], [7.72, 7.35], [7.44, 7.0]],
  };

  // Dice cube target orientations for faces 1..6 (exact orthogonal angles inside .dice-tilt-frame)
  const DICE_TRANSFORMS = {
    1: 'rotateX(0deg) rotateY(0deg)',
    2: 'rotateX(0deg) rotateY(-90deg)',
    3: 'rotateX(-90deg) rotateY(0deg)',
    4: 'rotateX(90deg) rotateY(0deg)',
    5: 'rotateX(0deg) rotateY(90deg)',
    6: 'rotateX(0deg) rotateY(180deg)',
  };

  const DICE_ANGLES = {
    1: { x: 0, y: 0 },
    2: { x: 0, y: -90 },
    3: { x: -90, y: 0 },
    4: { x: 90, y: 0 },
    5: { x: 0, y: 90 },
    6: { x: 0, y: 180 },
  };

  const config = window.LUDO_MATCH_CONFIG || {
    mode: 'vs_ai',
    speedMode: 'medium',
    playerCount: 4,
    preferredColor: 'red',
    invitedPlayers: [],
    user: null,
  };

  const SPEED_SETTINGS = {
    easy: {
      label: 'Easy',
      rollMs: 520,
      hopMs: 165,
      botThinkMs: 520,
      aiStyle: 'casual',
    },
    medium: {
      label: 'Medium',
      rollMs: 460,
      hopMs: 140,
      botThinkMs: 400,
      aiStyle: 'smart',
    },
    fast: {
      label: 'Fast',
      rollMs: 300,
      hopMs: 85,
      botThinkMs: 220,
      aiStyle: 'smart',
    },
  };

  let currentSpeedMode = SPEED_SETTINGS[config.speedMode] ? config.speedMode : 'medium';

  const boardEl = document.getElementById('ludoBoard');
  const boardFrameEl = document.getElementById('boardFrame');
  const diceCubeEl = document.getElementById('diceCube');
  const btnRollDice = document.getElementById('btnRollDice');
  const dicePromptEl = document.getElementById('dicePrompt');
  const turnColorBadgeEl = document.getElementById('turnColorBadge');
  const turnPlayerNameEl = document.getElementById('turnPlayerName');
  const turnPlayerAvatarEl = document.getElementById('turnPlayerAvatar');
  const turnPlayerCoinsEl = document.getElementById('turnPlayerCoins');
  const turnDiceSkinBadgeEl = document.getElementById('turnDiceSkinBadge');
  const turnStatusPillEl = document.getElementById('turnStatusPill');
  const currentDiceValueBadgeEl = document.getElementById('currentDiceValueBadge');
  const diceResultBadgeEl = document.getElementById('diceResultBadge');
  const nextTurnNameEl = document.getElementById('nextTurnName');
  const turnCounterEl = document.getElementById('turnCounter');
  const matchTimerEl = document.getElementById('matchTimer');
  const matchLogEl = document.getElementById('matchLogList');
  const hudLeftEl = document.getElementById('playerHudLeft');
  const hudRightEl = document.getElementById('playerHudRight');
  const speedBadgeEl = document.getElementById('arenaSpeedBadge');
  const speedSelectEl = document.getElementById('arenaSpeedSelect');
  const playerDiceSelectorsEl = document.getElementById('playerDiceSelectors');

  const FALLBACK_SKIN = {
    slug: 'classic-ivory',
    name: 'Classic Ivory',
    css_class: 'dice-skin-classic',
  };

  const BOT_DEFAULT_SKINS = {
    red: { slug: 'crimson-ruby', name: 'Crimson Ruby', css_class: 'dice-skin-ruby' },
    green: { slug: 'emerald-neon', name: 'Emerald Neon', css_class: 'dice-skin-neon' },
    yellow: { slug: 'solar-gold', name: 'Solar Crown Gold', css_class: 'dice-skin-gold' },
    blue: { slug: 'cobalt-sapphire', name: 'Cobalt Sapphire', css_class: 'dice-skin-sapphire' },
  };

  let state = null;
  let timerInterval = null;
  let tokenLayerEl = null;
  let diceRot = { x: -16, y: 20 };
  const tokenElements = new Map();
  const yardSlotElements = new Map();
  const homeBaseElements = new Map();

  function getOfflineOrAvailableSkins() {
    const cached = window.LudoOfflineSync?.getCachedInventory();
    if (cached?.economy?.owned_skins?.length) {
      return cached.economy.owned_skins;
    }
    if (Array.isArray(config.availableSkins) && config.availableSkins.length) {
      return config.availableSkins;
    }
    return [FALLBACK_SKIN];
  }

  function buildPlayersFromConfig() {
    const count = config.playerCount || 4;
    const speedCfg = SPEED_SETTINGS[currentSpeedMode] || SPEED_SETTINGS.medium;
    let activeColors;
    if (count === 2) {
      const pref = config.preferredColor || 'red';
      const opposite = { red: 'yellow', yellow: 'red', green: 'blue', blue: 'green' };
      activeColors = [pref, opposite[pref]];
    } else if (count === 3) {
      const idx = COLORS.indexOf(config.preferredColor || 'red');
      activeColors = [0, 1, 2].map((o) => COLORS[(idx + o) % 4]);
    } else {
      const idx = COLORS.indexOf(config.preferredColor || 'red');
      activeColors = [0, 1, 2, 3].map((o) => COLORS[(idx + o) % 4]);
    }

    const invited = Array.isArray(config.invitedPlayers) ? config.invitedPlayers : [];
    const cached = window.LudoOfflineSync?.getCachedInventory();

    return activeColors.map((color, slotIdx) => {
      const invitedSeat = invited[slotIdx] || null;
      const isPrimary = slotIdx === 0;
      const isHumanInvite = Boolean(invitedSeat);
      const isBot = config.mode === 'vs_ai' && !isPrimary && !isHumanInvite;
      const userObj = invitedSeat || (isPrimary ? config.user : null);

      const name = userObj
        ? userObj.displayName
        : isBot
        ? COLOR_META[color].botName
        : `Player ${slotIdx + 1}`;
      const avatar = userObj?.avatarUrl
        ? userObj.avatarUrl
        : isBot
        ? `https://api.dicebear.com/9.x/bottts/svg?seed=${color}Bot`
        : `https://api.dicebear.com/9.x/avataaars/svg?seed=Player${color}`;

      let diceSkin = FALLBACK_SKIN;
      if (userObj?.diceSkin) {
        diceSkin = userObj.diceSkin;
      } else if (isPrimary && cached?.economy?.equipped_skin) {
        diceSkin = cached.economy.equipped_skin;
      } else if (isBot && BOT_DEFAULT_SKINS[color]) {
        diceSkin = BOT_DEFAULT_SKINS[color];
      }

      const coins = userObj && typeof userObj.coins === 'number'
        ? userObj.coins
        : (isPrimary && typeof cached?.economy?.coins === 'number' ? cached.economy.coins : null);

      const tokens = [-1, -1, -1, -1];

      return {
        slot: slotIdx,
        color,
        name,
        isBot,
        isPrimaryUser: isPrimary && Boolean(userObj || cached?.uid),
        uid: userObj ? userObj.uid : (isPrimary ? cached?.uid || null : null),
        avatarUrl: avatar,
        coins,
        diceSkin,
        tokens,
        captures: 0,
        sixes: 0,
      };
    });
  }

  const PAWN_PALETTE = {
    red: { main: '#e11d24', dark: '#991b1b', light: '#fca5a5', stroke: '#7f1d1d' },
    green: { main: '#10b981', dark: '#047857', light: '#a7f3d0', stroke: '#064e3b' },
    yellow: { main: '#f59e0b', dark: '#b45309', light: '#fde68a', stroke: '#78350f' },
    blue: { main: '#2563eb', dark: '#1e40af', light: '#93c5fd', stroke: '#1e3a8a' },
  };

  function createPawnSvg(color) {
    const p = PAWN_PALETTE[color] || PAWN_PALETTE.red;
    return `
      <svg viewBox="0 0 64 80" class="pawn-svg" aria-hidden="true">
        <ellipse cx="32" cy="73.5" rx="21" ry="4.8" fill="rgba(15,23,42,0.32)"/>
        <path d="M10 65 C10 57 54 57 54 65 C54 72.5 10 72.5 10 65 Z" fill="${p.dark}" stroke="${p.stroke}" stroke-width="2"/>
        <path d="M12 63.5 C12 56.5 52 56.5 52 63.5 C52 69 12 69 12 63.5 Z" fill="${p.main}"/>
        <path d="M25 27 C24 41 18 53 12.5 62 C24 66 40 66 51.5 62 C46 53 40 41 39 27 Z" fill="${p.main}" stroke="${p.stroke}" stroke-width="2" stroke-linejoin="round"/>
        <path d="M35 28 C37 42 42 53 49.5 61.5 C44 63.5 39 64 36 64 C37 52 35.5 40 33.5 28 Z" fill="${p.dark}" opacity="0.48"/>
        <path d="M26 32 C24.5 43 20.5 52 17 58.5 C19.5 59.8 22.5 59.8 24.5 57 C26.5 49 28 40 28.5 32 Z" fill="${p.light}" opacity="0.58"/>
        <circle cx="32" cy="18" r="13.2" fill="${p.main}" stroke="${p.stroke}" stroke-width="2"/>
        <path d="M22 14 A11 11 0 0 1 36 7.5 A10 10 0 0 0 23.5 20.5 A11 11 0 0 1 22 14 Z" fill="${p.light}" opacity="0.65"/>
        <circle cx="26.5" cy="13" r="3" fill="#ffffff" opacity="0.72"/>
      </svg>
    `;
  }

  function buildBoardDOM() {
    boardEl.innerHTML = '';
    yardSlotElements.clear();
    homeBaseElements.clear();
    tokenElements.clear();

    // Build lookup map of outer track & home stretch cells
    const outerLookup = new Map();
    OUTER_TRACK.forEach(([r, c], idx) => outerLookup.set(`${r},${c}`, idx));

    const stretchLookup = new Map();
    Object.entries(HOME_STRETCH).forEach(([color, cells]) => {
      cells.forEach(([r, c]) => stretchLookup.set(`${r},${c}`, color));
    });

    // 1. Render 4 Corner Home Bases
    COLORS.forEach((color) => {
      const base = document.createElement('div');
      base.className = `home-base ${color}`;
      const inner = document.createElement('div');
      inner.className = 'home-inner';
      for (let t = 0; t < 4; t++) {
        const slot = document.createElement('div');
        slot.className = `yard-slot ${color}`;
        slot.dataset.color = color;
        slot.dataset.tokenIdx = String(t);
        inner.appendChild(slot);
        yardSlotElements.set(`${color}-${t}`, slot);
      }
      base.appendChild(inner);
      boardEl.appendChild(base);
      homeBaseElements.set(color, base);
    });

    // 2. Render Center 3x3 Home Finish Triangle
    const center = document.createElement('div');
    center.className = 'center-home';
    center.innerHTML = `
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        <polygon points="0,0 50,50 0,100" fill="#ef4444" stroke="#1e293b" stroke-width="1.5"/>
        <polygon points="0,0 100,0 50,50" fill="#10b981" stroke="#1e293b" stroke-width="1.5"/>
        <polygon points="100,0 100,100 50,50" fill="#f59e0b" stroke="#1e293b" stroke-width="1.5"/>
        <polygon points="0,100 100,100 50,50" fill="#3b82f6" stroke="#1e293b" stroke-width="1.5"/>
      </svg>
      <div class="center-crown"><i class="bi bi-trophy-fill"></i></div>
    `;
    boardEl.appendChild(center);

    // 3. Render 72 Track & Stretch Cells
    for (let r = 0; r < 15; r++) {
      for (let c = 0; c < 15; c++) {
        const inCorner =
          (r < 6 && c < 6) ||
          (r < 6 && c > 8) ||
          (r > 8 && c < 6) ||
          (r > 8 && c > 8);
        const inCenter = r >= 6 && r <= 8 && c >= 6 && c <= 8;
        if (inCorner || inCenter) continue;

        const cell = document.createElement('div');
        cell.className = 'board-cell';
        cell.style.gridRow = String(r + 1);
        cell.style.gridColumn = String(c + 1);

        const key = `${r},${c}`;
        if (outerLookup.has(key)) {
          const idx = outerLookup.get(key);
          if (idx === 0) cell.classList.add('start-red');
          else if (idx === 13) cell.classList.add('start-green');
          else if (idx === 26) cell.classList.add('start-yellow');
          else if (idx === 39) cell.classList.add('start-blue');
          else if (STAR_ONLY_INDICES.has(idx)) cell.classList.add('safe-cell');
        } else if (stretchLookup.has(key)) {
          cell.classList.add(`stretch-${stretchLookup.get(key)}`);
        }

        boardEl.appendChild(cell);
      }
    }

    // 4. Token Overlay Layer
    tokenLayerEl = document.createElement('div');
    tokenLayerEl.className = 'token-layer';
    boardEl.appendChild(tokenLayerEl);

    state.players.forEach((player) => {
      for (let i = 0; i < 4; i++) {
        const tok = document.createElement('button');
        tok.type = 'button';
        tok.className = `ludo-token ${player.color} in-home`;
        tok.title = `${player.name} — Token ${i + 1}`;
        tok.dataset.color = player.color;
        tok.dataset.idx = String(i);
        tok.innerHTML = createPawnSvg(player.color);
        tok.addEventListener('click', () => handleHumanTokenClick(player.color, i));
        const slotEl = yardSlotElements.get(`${player.color}-${i}`);
        (slotEl || tokenLayerEl).appendChild(tok);
        tokenElements.set(`${player.color}-${i}`, tok);
      }
    });
  }

  function getTrackIndex(color, progress) {
    if (progress < 0 || progress > 50) return null;
    return (COLOR_META[color].startOffset + progress) % 52;
  }

  function getProgressCoords(color, tokenIdx, progress) {
    if (progress === -1) {
      // Measure yard slot relative to tokenLayerEl (the exact containing block of .ludo-token)
      const slotEl = yardSlotElements.get(`${color}-${tokenIdx}`);
      const layerEl = tokenLayerEl || boardEl;
      if (slotEl && layerEl && layerEl.clientWidth > 0) {
        const lRect = layerEl.getBoundingClientRect();
        const sRect = slotEl.getBoundingClientRect();
        if (lRect.width > 0 && lRect.height > 0) {
          return {
            leftPct: ((sRect.left + sRect.width / 2 - lRect.left) / lRect.width) * 100,
            topPct: ((sRect.top + sRect.height / 2 - lRect.top) / lRect.height) * 100,
          };
        }
      }
      const meta = COLOR_META[color];
      const rOff = tokenIdx < 2 ? 1.95 : 4.05;
      const cOff = tokenIdx % 2 === 0 ? 1.95 : 4.05;
      return {
        leftPct: ((meta.baseCol + cOff) / 15) * 100,
        topPct: ((meta.baseRow + rOff) / 15) * 100,
      };
    }

    if (progress === 56) {
      const [fr, fc] = FINISH_SPOTS[color][tokenIdx];
      return {
        leftPct: ((fc + 0.5) / 15) * 100,
        topPct: ((fr + 0.5) / 15) * 100,
      };
    }

    let rc;
    if (progress <= 50) {
      rc = OUTER_TRACK[getTrackIndex(color, progress)];
    } else {
      rc = HOME_STRETCH[color][progress - 51];
    }
    return {
      leftPct: ((rc[1] + 0.5) / 15) * 100,
      topPct: ((rc[0] + 0.5) / 15) * 100,
    };
  }

  function positionAllTokens(options = {}) {
    const { animate = false, activeKey = null, capturedKeys = [] } = options;
    const speedCfg = SPEED_SETTINGS[currentSpeedMode] || SPEED_SETTINGS.medium;

    // Group active track/stretch tokens that share the same square so they stack cleanly
    const cellGroups = new Map();
    state.players.forEach((player) => {
      player.tokens.forEach((prog, idx) => {
        if (prog >= 0 && prog <= 55) {
          const coordKey =
            prog <= 50
              ? `T-${getTrackIndex(player.color, prog)}`
              : `S-${player.color}-${prog}`;
          if (!cellGroups.has(coordKey)) cellGroups.set(coordKey, []);
          cellGroups.get(coordKey).push({ color: player.color, idx, prog });
        }
      });
    });

    const clusterOffsets2 = [
      [-1.15, 0],
      [1.15, 0],
    ];
    const clusterOffsets4 = [
      [-1.15, -1.15],
      [1.15, -1.15],
      [-1.15, 1.15],
      [1.15, 1.15],
      [0, 0],
    ];

    state.players.forEach((player) => {
      player.tokens.forEach((prog, idx) => {
        const key = `${player.color}-${idx}`;
        const el = tokenElements.get(key);
        if (!el) return;

        const slotEl = yardSlotElements.get(key);
        if (prog === -1) {
          el.classList.remove('finished');
          if (animate && window.gsap && capturedKeys.includes(key) && el.parentElement === tokenLayerEl) {
            const homeCoords = getProgressCoords(player.color, idx, -1);
            el.classList.add('gsap-moving');
            el.style.width = '4.9%';
            el.style.height = '4.9%';
            window.gsap.to(el, {
              left: `${homeCoords.leftPct}%`,
              top: `${homeCoords.topPct}%`,
              xPercent: -50,
              yPercent: -50,
              rotation: '+=360',
              duration: 0.42,
              ease: 'back.out(1.4)',
              onComplete: () => {
                el.classList.remove('gsap-moving');
                el.classList.add('in-home');
                el.style.left = '';
                el.style.top = '';
                el.style.width = '';
                el.style.height = '';
                window.gsap.set(el, { clearProps: 'transform' });
                if (slotEl) slotEl.appendChild(el);
              },
            });
            return;
          }

          el.classList.remove('gsap-moving');
          el.classList.add('in-home');
          el.style.left = '';
          el.style.top = '';
          el.style.width = '';
          el.style.height = '';
          if (window.gsap) {
            window.gsap.killTweensOf(el);
            window.gsap.set(el, { clearProps: 'transform' });
          }
          if (slotEl && el.parentElement !== slotEl) {
            slotEl.appendChild(el);
          }
          return;
        }

        // Token is on the board (0..56): promote from home slot to tokenLayerEl at its exact slot center
        if (el.parentElement !== tokenLayerEl && tokenLayerEl) {
          const origin = getProgressCoords(player.color, idx, -1);
          el.classList.remove('in-home');
          el.style.left = `${origin.leftPct}%`;
          el.style.top = `${origin.topPct}%`;
          tokenLayerEl.appendChild(el);
        }

        const base = getProgressCoords(player.color, idx, prog);
        let dx = 0;
        let dy = 0;
        let scale = 1;

        if (prog >= 0 && prog <= 55) {
          const coordKey =
            prog <= 50
              ? `T-${getTrackIndex(player.color, prog)}`
              : `S-${player.color}-${prog}`;
          const group = cellGroups.get(coordKey) || [];
          if (group.length === 2) {
            const posInGroup = group.findIndex((g) => g.color === player.color && g.idx === idx);
            const offset = clusterOffsets2[posInGroup % clusterOffsets2.length];
            dx = offset[0];
            dy = offset[1];
            scale = 0.62;
          } else if (group.length > 2) {
            const posInGroup = group.findIndex((g) => g.color === player.color && g.idx === idx);
            const offset = clusterOffsets4[posInGroup % clusterOffsets4.length];
            dx = offset[0];
            dy = offset[1];
            scale = 0.56;
          }
        }

        const targetLeft = `${base.leftPct + dx}%`;
        const targetTop = `${base.topPct + dy}%`;
        el.classList.toggle('finished', prog === 56);
        el.style.width = prog === 56 ? '3.5%' : `${4.8 * scale}%`;
        el.style.height = prog === 56 ? '4.3%' : `${5.8 * scale}%`;

        el.classList.remove('gsap-moving');
        if (window.gsap) {
          window.gsap.killTweensOf(el);
          window.gsap.set(el, { clearProps: 'transform' });
        }
        el.style.left = targetLeft;
        el.style.top = targetTop;
      });
    });
  }

  function getLegalMoves(player, dice) {
    const legal = [];
    if (!Number.isInteger(dice) || dice < 1 || dice > 6) return legal;
    player.tokens.forEach((prog, idx) => {
      if (prog === -1) {
        // Strictly require a 6 to bring a token out of home/base
        if (dice === 6) legal.push(idx);
      } else if (prog < 56 && prog + dice <= 56) {
        legal.push(idx);
      }
    });
    return legal;
  }

  function isLocalHumanTurn(player) {
    if (!player || player.isBot) return false;
    if (config.mode === 'friends' && player.uid && window.LUDO_APP_CONFIG?.userUid) {
      return player.uid === window.LUDO_APP_CONFIG.userUid;
    }
    return true;
  }

  function applyActiveDiceSkin(player) {
    if (!diceCubeEl || !player) return;
    const skin = player.diceSkin || FALLBACK_SKIN;
    const keepGsap = diceCubeEl.classList.contains('gsap-rolling');
    diceCubeEl.className = `dice-cube ${skin.css_class || 'dice-skin-classic'}${keepGsap ? ' gsap-rolling' : ''}`;
    if (turnDiceSkinBadgeEl) {
      turnDiceSkinBadgeEl.innerHTML = `<i class="fa-solid fa-dice me-1"></i>${skin.name}`;
    }
  }

  function setTurnStatus(label, icon = 'fa-dice') {
    if (turnStatusPillEl) {
      turnStatusPillEl.innerHTML = `<i class="fa-solid ${icon}"></i> ${label}`;
    }
  }

  function renderDiceCustomizeModal() {
    if (!playerDiceSelectorsEl || !state) return;
    const ownedSkins = getOfflineOrAvailableSkins();
    const allSkins = Array.isArray(config.allSkins) && config.allSkins.length ? config.allSkins : ownedSkins;

    playerDiceSelectorsEl.innerHTML = state.players
      .map((p) => {
        const list = p.isPrimaryUser ? ownedSkins : allSkins;
        const options = list
          .map(
            (s) =>
              `<option value="${s.slug}" ${s.slug === p.diceSkin?.slug ? 'selected' : ''}>${s.name} (${s.rarity_label || s.rarity || 'Skin'})</option>`
          )
          .join('');
        return `
          <div class="p-3 rounded-3 bg-white bg-opacity-5 border border-white border-opacity-10 d-flex align-items-center justify-content-between gap-2 flex-wrap">
            <div class="d-flex align-items-center gap-2">
              <img src="${p.avatarUrl}" alt="${p.name}" class="user-avatar-sm">
              <div>
                <div class="fw-semibold small text-white">${p.name}</div>
                <span class="color-badge ${p.color}">${p.color}</span>
              </div>
            </div>
            <select class="form-select form-select-sm royal-input js-player-skin-select" style="width: auto; min-width: 170px;" data-slot="${p.slot}">
              ${options}
            </select>
          </div>
        `;
      })
      .join('');
  }

  function renderPlayerHUDs() {
    hudLeftEl.innerHTML = '';
    hudRightEl.innerHTML = '';

    const activePlayer = state.players[state.currentTurnIdx];
    const nextPlayer = state.players[(state.currentTurnIdx + 1) % state.players.length];

    state.players.forEach((p, idx) => {
      const finishedCount = p.tokens.filter((t) => t === 56).length;
      const isTurn = idx === state.currentTurnIdx && !state.finished;
      const coinPill =
        p.coins !== null && p.coins !== undefined
          ? `<span class="badge bg-warning bg-opacity-25 text-warning font-mono" style="font-size:0.65rem;"><i class="fa-solid fa-coins me-1"></i>${p.coins}</span>`
          : '';

      const card = document.createElement('div');
      card.className = `player-hud-card ${p.color} ${isTurn ? 'active-player' : ''}`;
      card.innerHTML = `
        <div class="hud-color-strip ${p.color}"></div>
        <div class="d-flex align-items-center justify-content-between gap-2 mb-2 ps-2">
          <div class="d-flex align-items-center gap-2 min-w-0 flex-grow-1" style="overflow: hidden;">
            <img src="${p.avatarUrl}" alt="${p.name}" class="user-avatar-sm flex-shrink-0">
            <div class="min-w-0 flex-grow-1">
              <div class="fw-bold text-white small d-flex align-items-center gap-1 flex-wrap">
                <span class="text-truncate">${p.name}</span>
                ${p.isBot ? '<span class="badge bg-secondary bg-opacity-50" style="font-size:0.62rem;">AI</span>' : ''}
                ${coinPill}
              </div>
              <div class="text-secondary text-truncate" style="font-size:0.7rem;">
                ${finishedCount}/4 Home &bull; ${p.captures}⚔ &bull; <span class="text-info">${p.diceSkin?.name || 'Classic'}</span>
              </div>
            </div>
          </div>
          ${isTurn ? '<span class="turn-badge flex-shrink-0">Active</span>' : `<span class="color-badge ${p.color} flex-shrink-0">${p.color}</span>`}
        </div>
        <div class="progress bg-dark bg-opacity-75 ms-2" style="height: 6px; border-radius: 99px;">
          <div class="progress-bar bg-${p.color === 'yellow' ? 'warning' : p.color === 'green' ? 'success' : p.color === 'blue' ? 'primary' : 'danger'}"
               style="width: ${(finishedCount / 4) * 100}%"></div>
        </div>
      `;

      // Left column gets Red & Blue; Right column gets Green & Yellow
      if (p.color === 'red' || p.color === 'blue') {
        hudLeftEl.appendChild(card);
      } else {
        hudRightEl.appendChild(card);
      }
    });

    // Highlight active corner base on board
    homeBaseElements.forEach((el, color) => {
      el.classList.toggle('active-turn', !state.finished && activePlayer.color === color);
    });

    // Persistent Current Turn Panel Updates (never hidden when turn ends)
    turnColorBadgeEl.className = `color-badge ${activePlayer.color}`;
    turnColorBadgeEl.textContent = activePlayer.color.toUpperCase();
    turnPlayerNameEl.textContent = activePlayer.name;
    if (turnPlayerAvatarEl) turnPlayerAvatarEl.src = activePlayer.avatarUrl;
    if (turnPlayerCoinsEl) {
      if (activePlayer.coins !== null && activePlayer.coins !== undefined) {
        turnPlayerCoinsEl.style.display = 'inline-flex';
        turnPlayerCoinsEl.innerHTML = `<i class="fa-solid fa-coins me-1"></i>${activePlayer.coins}`;
      } else {
        turnPlayerCoinsEl.style.display = activePlayer.isBot ? 'inline-flex' : 'none';
        turnPlayerCoinsEl.innerHTML = activePlayer.isBot ? '<i class="fa-solid fa-robot me-1"></i>AI' : '';
      }
    }
    if (nextTurnNameEl && nextPlayer) {
      nextTurnNameEl.innerHTML = `<span class="color-badge ${nextPlayer.color} me-1">${nextPlayer.color}</span>${nextPlayer.name}`;
    }
    applyActiveDiceSkin(activePlayer);
    turnCounterEl.textContent = String(state.totalTurns);
  }

  function addLog(color, text) {
    const item = document.createElement('div');
    item.className = `match-log-item ${color}`;
    item.textContent = text;
    matchLogEl.prepend(item);
    while (matchLogEl.children.length > 35) {
      matchLogEl.removeChild(matchLogEl.lastChild);
    }
  }

  function setSelectableTokens(indices) {
    const activePlayer = state.players[state.currentTurnIdx];
    tokenElements.forEach((el) => el.classList.remove('selectable'));
    if (activePlayer.isBot) return;
    indices.forEach((idx) => {
      const el = tokenElements.get(`${activePlayer.color}-${idx}`);
      if (el) el.classList.add('selectable');
    });
  }

  async function animateDiceRoll(value) {
    const speedCfg = SPEED_SETTINGS[currentSpeedMode] || SPEED_SETTINGS.medium;
    window.LudoAudioEngine?.playRoll();

    if (window.gsap && diceCubeEl) {
      const target = DICE_ANGLES[value] || DICE_ANGLES[1];
      const totalSec = Math.max(0.28, speedCfg.rollMs / 1000);
      diceCubeEl.classList.add('gsap-rolling');
      window.gsap.killTweensOf(diceCubeEl);

      // Compute forward angular deltas using full 360/720-degree multiples so the exact rolled face lands cleanly
      const curModX = ((diceRot.x % 360) + 360) % 360;
      const curModY = ((diceRot.y % 360) + 360) % 360;
      const targetModX = ((target.x % 360) + 360) % 360;
      const targetModY = ((target.y % 360) + 360) % 360;
      const deltaX = 360 + ((targetModX - curModX + 360) % 360);
      const deltaY = 720 + ((targetModY - curModY + 360) % 360);

      diceRot = {
        x: diceRot.x + deltaX,
        y: diceRot.y + deltaY,
      };

      if (btnRollDice) {
        window.gsap.fromTo(
          btnRollDice,
          { scale: 1 },
          { scale: 1.07, duration: totalSec * 0.45, yoyo: true, repeat: 1, ease: 'sine.inOut' }
        );
      }

      await new Promise((resolve) => {
        window.gsap.to(diceCubeEl, {
          rotationX: diceRot.x,
          rotationY: diceRot.y,
          rotationZ: 0,
          duration: totalSec,
          ease: 'power3.out',
          onComplete: resolve,
        });
      });
      return;
    }

    if (diceCubeEl) {
      diceCubeEl.classList.remove('gsap-rolling');
      diceCubeEl.classList.add('rolling');
      await new Promise((r) => setTimeout(r, speedCfg.rollMs));
      diceCubeEl.classList.remove('rolling');
      diceCubeEl.style.transform = DICE_TRANSFORMS[value] || DICE_TRANSFORMS[1];
    }
  }

  function requestHumanRoll() {
    if (!state || state.finished || state.busy || state.rollInFlight || state.moveInFlight || state.phase !== 'roll') return;
    if (btnRollDice?.disabled) return;
    const activePlayer = state.players[state.currentTurnIdx];
    if (!isLocalHumanTurn(activePlayer)) return;
    executeRoll();
  }

  async function executeRoll() {
    if (!state || state.finished || state.busy || state.rollInFlight || state.moveInFlight || state.phase !== 'roll') return;
    const speedCfg = SPEED_SETTINGS[currentSpeedMode] || SPEED_SETTINGS.medium;
    state.rollInFlight = true;
    state.busy = true;
    btnRollDice.disabled = true;
    btnRollDice.classList.remove('ready-to-roll');

    try {
      const player = state.players[state.currentTurnIdx];
      let dice;
      let legal;
      let forfeitedTripleSix = false;

      if (state.matchToken && !config.isOffline && navigator.onLine) {
        const rollResp = await fetch('/api/game/roll/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': window.LUDO_APP_CONFIG?.csrfToken || '',
          },
          body: JSON.stringify({ match_token: state.matchToken }),
        });
        const rollData = await rollResp.json();
        if (!rollResp.ok || !rollData.ok) {
          throw new Error(rollData.error || 'Could not roll dice.');
        }
        dice = rollData.dice;
        legal = Array.isArray(rollData.legal_moves) ? rollData.legal_moves : [];
        forfeitedTripleSix = Boolean(rollData.forfeited_triple_six);
        state.consecutiveSixes = rollData.state?.consecutive_sixes ?? 0;
        if (dice === 6) player.sixes += 1;
      } else {
        dice = Math.floor(Math.random() * 6) + 1;
        if (dice === 6) {
          player.sixes += 1;
          state.consecutiveSixes += 1;
        } else {
          state.consecutiveSixes = 0;
        }
        forfeitedTripleSix = state.consecutiveSixes >= 3;
        legal = forfeitedTripleSix ? [] : getLegalMoves(player, dice);
      }

      state.diceValue = dice;
      setTurnStatus('Rolling...', 'fa-spinner fa-spin');
      dicePromptEl.textContent = `${player.name} rolling...`;
      await animateDiceRoll(dice);

      if (currentDiceValueBadgeEl) {
        currentDiceValueBadgeEl.innerHTML = `<i class="fa-solid fa-dice text-warning me-1"></i>Rolled: <strong class="text-warning font-mono ms-1">${dice}</strong>`;
        if (window.gsap) {
          window.gsap.fromTo(currentDiceValueBadgeEl, { scale: 0.8 }, { scale: 1, duration: 0.3, ease: 'back.out(2)' });
        }
      }
      if (diceResultBadgeEl) {
        diceResultBadgeEl.innerHTML = `Last Roll: <strong class="text-warning font-mono ms-1">${dice}</strong>`;
        if (window.gsap) {
          window.gsap.fromTo(diceResultBadgeEl, { scale: 0.85 }, { scale: 1, duration: 0.25, ease: 'power2.out' });
        }
      }

      // Three consecutive 6s rule
      if (forfeitedTripleSix) {
        addLog(player.color, `${player.name} rolled three 6s in a row — turn forfeited!`);
        setTurnStatus('Turn Complete', 'fa-forward');
        dicePromptEl.textContent = `Triple 6! Turn passes.`;
        state.consecutiveSixes = 0;
        await new Promise((r) => setTimeout(r, 600));
        state.busy = false;
        state.rollInFlight = false;
        advanceTurn();
        return;
      }

      addLog(player.color, `${player.name} rolled a ${dice}.`);

      if (legal.length === 0) {
        setTurnStatus('No Moves', 'fa-forward');
        dicePromptEl.textContent = `Rolled ${dice} — no legal moves.`;
        await new Promise((r) => setTimeout(r, 550));
        state.busy = false;
        state.rollInFlight = false;
        advanceTurn();
        return;
      }

      state.phase = 'move';
      state.legalMoves = legal;
      state.rollInFlight = false;

      if (player.isBot) {
        setTurnStatus('AI Moving...', 'fa-robot');
        dicePromptEl.textContent = `${player.name} rolled ${dice} — choosing move...`;
        await new Promise((r) => setTimeout(r, speedCfg.botThinkMs));
        state.busy = false;
        const chosenIdx = chooseBotMove(player, dice, legal);
        await performTokenMove(chosenIdx);
      } else {
        // Highlight ONLY legally movable tokens and require the player to select one
        setSelectableTokens(legal);
        setTurnStatus('Select a Token', 'fa-hand-pointer');
        dicePromptEl.textContent = `Rolled ${dice}! Select a highlighted token to move.`;
        state.busy = false;
      }
    } catch (err) {
      console.error('Dice roll error:', err);
      state.busy = false;
      state.rollInFlight = false;
      const active = state.players[state.currentTurnIdx];
      if (active && isLocalHumanTurn(active) && state.phase === 'roll') {
        btnRollDice.disabled = false;
        btnRollDice.classList.add('ready-to-roll');
      }
    }
  }

  function handleHumanTokenClick(color, tokenIdx) {
    if (state.finished || state.busy || state.moveInFlight || state.rollInFlight || state.phase !== 'move') return;
    const activePlayer = state.players[state.currentTurnIdx];
    if (!isLocalHumanTurn(activePlayer) || activePlayer.color !== color) return;
    if (activePlayer.tokens[tokenIdx] === -1 && state.diceValue !== 6) return;
    if (!state.legalMoves.includes(tokenIdx)) return;
    performTokenMove(tokenIdx);
  }

  async function performTokenMove(tokenIdx) {
    if (state.busy || state.moveInFlight || state.finished || state.phase !== 'move') return;
    const speedCfg = SPEED_SETTINGS[currentSpeedMode] || SPEED_SETTINGS.medium;
    const player = state.players[state.currentTurnIdx];
    const dice = state.diceValue;
    if (!player || player.tokens[tokenIdx] === undefined) return;
    if (player.tokens[tokenIdx] === -1 && dice !== 6) return;
    if (!state.legalMoves.includes(tokenIdx)) return;

    state.moveInFlight = true;
    state.busy = true;
    setSelectableTokens([]);

    let serverMove = null;
    if (state.matchToken && !config.isOffline && navigator.onLine) {
      try {
        const moveResp = await fetch('/api/game/move/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': window.LUDO_APP_CONFIG?.csrfToken || '',
          },
          body: JSON.stringify({ match_token: state.matchToken, token_idx: tokenIdx }),
        });
        const moveData = await moveResp.json();
        if (!moveResp.ok || !moveData.ok) {
          throw new Error(moveData.error || 'Illegal move rejected by server.');
        }
        serverMove = moveData.move;
      } catch (err) {
        console.error('Move validation error:', err);
        state.moveInFlight = false;
        state.busy = false;
        if (!player.isBot && state.legalMoves.length > 0) {
          setSelectableTokens(state.legalMoves);
        }
        return;
      }
    }

    const oldProg = player.tokens[tokenIdx];
    const newProg = oldProg === -1 ? 0 : oldProg + dice;

    // Step-by-step hop animation
    const moveKey = `${player.color}-${tokenIdx}`;
    const tokEl = tokenElements.get(moveKey);
    if (oldProg === -1) {
      player.tokens[tokenIdx] = 0;
      if (tokEl) tokEl.classList.add('hopping');
      window.LudoAudioEngine?.playHop();
      positionAllTokens({ animate: true, activeKey: moveKey });
      await new Promise((r) => setTimeout(r, speedCfg.hopMs + 30));
      if (tokEl) tokEl.classList.remove('hopping');
    } else {
      for (let step = oldProg + 1; step <= newProg; step++) {
        player.tokens[tokenIdx] = step;
        if (tokEl) tokEl.classList.add('hopping');
        window.LudoAudioEngine?.playHop();
        positionAllTokens({ animate: true, activeKey: moveKey });
        await new Promise((r) => setTimeout(r, speedCfg.hopMs));
        if (tokEl) tokEl.classList.remove('hopping');
      }
    }
    if (tokEl) tokEl.classList.remove('hopping');
    positionAllTokens({ animate: false });

    let bonusRoll = serverMove ? Boolean(serverMove.bonus_roll) : dice === 6;

    // Check Capture on outer track (0..50)
    if (newProg >= 0 && newProg <= 50) {
      const landedTrack = getTrackIndex(player.color, newProg);
      if (!SAFE_TRACK_INDICES.has(landedTrack)) {
        const capturedKeys = [];
        state.players.forEach((opp) => {
          if (opp.color === player.color) return;
          opp.tokens.forEach((oppProg, oppIdx) => {
            if (oppProg >= 0 && oppProg <= 50 && getTrackIndex(opp.color, oppProg) === landedTrack) {
              opp.tokens[oppIdx] = -1;
              capturedKeys.push(`${opp.color}-${oppIdx}`);
              addLog(player.color, `${player.name} captured ${opp.name}'s token!`);
            }
          });
        });
        if (capturedKeys.length > 0) {
          player.captures += capturedKeys.length;
          if (!serverMove) bonusRoll = true;
          window.LudoAudioEngine?.playCapture();
          if (boardFrameEl) {
            boardFrameEl.classList.remove('capture-flash');
            void boardFrameEl.offsetWidth;
            boardFrameEl.classList.add('capture-flash');
          }
          if (tokenLayerEl) {
            const capCoords = getProgressCoords(player.color, tokenIdx, newProg);
            const ring = document.createElement('div');
            ring.className = 'capture-ring';
            ring.style.left = `${capCoords.leftPct}%`;
            ring.style.top = `${capCoords.topPct}%`;
            tokenLayerEl.appendChild(ring);
            setTimeout(() => ring.remove(), 600);
          }
          positionAllTokens({ animate: true, capturedKeys });
        }
      }
    }

    // Check Home Finish
    if (newProg === 56) {
      if (!serverMove) bonusRoll = true;
      window.LudoAudioEngine?.playHome();
      addLog(player.color, `${player.name} guided a token into the Royal Crown!`);
    }

    renderPlayerHUDs();

    // Check Victory Condition (all 4 tokens at 56)
    if (player.tokens.every((t) => t === 56)) {
      state.moveInFlight = false;
      await finishMatch(player);
      state.busy = false;
      return;
    }

    if (bonusRoll) {
      state.phase = 'roll';
      state.legalMoves = [];
      state.moveInFlight = false;
      state.busy = false;
      setTurnStatus('Bonus Roll!', 'fa-bolt');
      dicePromptEl.textContent = `${player.name} earned a BONUS roll!`;
      if (player.isBot) {
        await new Promise((r) => setTimeout(r, speedCfg.botThinkMs));
        executeRoll();
      } else if (isLocalHumanTurn(player)) {
        btnRollDice.disabled = false;
        btnRollDice.classList.add('ready-to-roll');
      }
      return;
    }

    state.moveInFlight = false;
    state.busy = false;
    advanceTurn();
  }

  function advanceTurn() {
    const speedCfg = SPEED_SETTINGS[currentSpeedMode] || SPEED_SETTINGS.medium;
    state.consecutiveSixes = 0;
    state.currentTurnIdx = (state.currentTurnIdx + 1) % state.players.length;
    state.totalTurns += 1;
    state.phase = 'roll';
    state.legalMoves = [];
    renderPlayerHUDs();

    const nextPlayer = state.players[state.currentTurnIdx];
    if (nextPlayer.isBot) {
      btnRollDice.disabled = true;
      btnRollDice.classList.remove('ready-to-roll');
      setTurnStatus('AI Rolling...', 'fa-robot');
      dicePromptEl.textContent = `${nextPlayer.name} is preparing to roll...`;
      setTimeout(() => executeRoll(), speedCfg.botThinkMs);
    } else {
      btnRollDice.disabled = false;
      btnRollDice.classList.add('ready-to-roll');
      setTurnStatus('Your Turn — Roll!', 'fa-dice');
      dicePromptEl.textContent = `${nextPlayer.name}'s turn — Click dice or press Space!`;
    }
  }

  function chooseBotMove(bot, dice, legal) {
    const speedCfg = SPEED_SETTINGS[currentSpeedMode] || SPEED_SETTINGS.medium;
    if (speedCfg.aiStyle === 'casual' && Math.random() < 0.45) {
      return legal[Math.floor(Math.random() * legal.length)];
    }

    let bestIdx = legal[0];
    let bestScore = -9999;

    legal.forEach((idx) => {
      const oldProg = bot.tokens[idx];
      const newProg = oldProg === -1 ? 0 : oldProg + dice;
      let score = 0;

      if (newProg === 56) score += 140;
      if (oldProg === -1) score += 85;
      if (oldProg <= 50 && newProg >= 51) score += 70;

      if (newProg >= 0 && newProg <= 50) {
        const targetTrack = getTrackIndex(bot.color, newProg);
        if (SAFE_TRACK_INDICES.has(targetTrack)) {
          score += 48;
        } else {
          // Check capture opportunity
          const canCapture = state.players.some(
            (opp) =>
              opp.color !== bot.color &&
              opp.tokens.some((op) => op >= 0 && op <= 50 && getTrackIndex(opp.color, op) === targetTrack)
          );
          if (canCapture) score += 155;
        }
      }

      // Danger check: reward moving away from opponent behind within 1..6 steps
      if (oldProg >= 0 && oldProg <= 50) {
        const oldTrack = getTrackIndex(bot.color, oldProg);
        if (!SAFE_TRACK_INDICES.has(oldTrack)) {
          const inDanger = state.players.some(
            (opp) =>
              opp.color !== bot.color &&
              opp.tokens.some((op) => {
                if (op < 0 || op > 50) return false;
                const oppTrack = getTrackIndex(opp.color, op);
                const dist = (oldTrack - oppTrack + 52) % 52;
                return dist >= 1 && dist <= 6;
              })
          );
          if (inDanger) score += 42;
        } else {
          score -= 10; // Slight preference to hold safe star if other moves exist
        }
      }

      score += newProg * 0.55;
      if (score > bestScore) {
        bestScore = score;
        bestIdx = idx;
      }
    });

    return bestIdx;
  }

  async function finishMatch(winner) {
    state.finished = true;
    clearInterval(timerInterval);
    btnRollDice.disabled = true;
    btnRollDice.classList.remove('ready-to-roll');
    setTurnStatus('Match Complete', 'fa-trophy');
    window.LudoAudioEngine.playWin();
    addLog(winner.color, `🏆 ${winner.name} WON the Royal Arena match!`);

    const durationSeconds = Math.max(5, Math.floor((Date.now() - state.startedAt) / 1000));

    document.getElementById('victoryTitle').textContent = `${winner.name} Wins!`;
    document.getElementById('victorySubtitle').textContent = `${COLOR_META[winner.color].label} conquered the board in ${state.totalTurns} turns.`;

    const standingsHtml = [...state.players]
      .sort((a, b) => {
        if (a.color === winner.color) return -1;
        if (b.color === winner.color) return 1;
        return b.tokens.filter((t) => t === 56).length - a.tokens.filter((t) => t === 56).length;
      })
      .map((p) => {
        const fin = p.tokens.filter((t) => t === 56).length;
        return `
          <div class="d-flex justify-content-between align-items-center py-1 border-bottom border-white border-opacity-10">
            <div class="d-flex align-items-center gap-2">
              <span class="color-badge ${p.color}">${p.color}</span>
              <span class="fw-semibold text-white">${p.name}</span>
            </div>
            <span class="small font-mono text-secondary">${fin}/4 Home &bull; ${p.captures}⚔</span>
          </div>
        `;
      })
      .join('');
    document.getElementById('victoryStandings').innerHTML = standingsHtml;

    const modalEl = document.getElementById('victoryModal');
    const modal = new bootstrap.Modal(modalEl);
    modal.show();

    if (window.confetti && !(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches)) {
      window.confetti({ particleCount: 95, spread: 75, origin: { y: 0.6 } });
      setTimeout(() => window.confetti({ particleCount: 55, spread: 90, origin: { y: 0.5 } }), 350);
    }

    const syncStatusEl = document.getElementById('victorySyncStatus');
    const clientMatchId = `match-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    const payload = {
      client_match_id: clientMatchId,
      mode: config.mode,
      speed_mode: currentSpeedMode,
      winner_color: winner.color,
      winner_name: winner.name,
      winner_uid: winner.uid,
      duration_seconds: durationSeconds,
      total_turns: state.totalTurns,
      players: state.players.map((p) => ({
        slot: p.slot,
        color: p.color,
        name: p.name,
        is_bot: p.isBot,
        is_primary_user: p.isPrimaryUser,
        uid: p.uid,
        avatar_url: p.avatarUrl,
        finished_tokens: p.tokens.filter((t) => t === 56).length,
        captures: p.captures,
        sixes: p.sixes,
      })),
    };

    if (config.isOffline || !navigator.onLine) {
      window.LudoOfflineSync?.enqueueMatch(payload);
      if (navigator.onLine && window.LUDO_APP_CONFIG?.isAuthenticated) {
        const syncRes = await window.LudoOfflineSync.syncPendingMatches(false);
        syncStatusEl.innerHTML = `<span class="text-success fw-semibold"><i class="fa-solid fa-coins text-warning me-1"></i>Offline match synced! +${syncRes.coinsAwarded} coins credited.</span>`;
      } else {
        syncStatusEl.innerHTML = `<span class="text-info fw-semibold"><i class="fa-solid fa-plane-departure me-1"></i>Saved offline! Rewards will sync automatically when online.</span>`;
      }
      return;
    }

    try {
      const res = await fetch('/api/matches/record/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': window.LUDO_APP_CONFIG.csrfToken,
        },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (data.ok) {
        if (data.coins !== null && data.coins !== undefined) {
          const navBal = document.getElementById('navCoinBalance');
          if (navBal) navBal.textContent = String(data.coins);
        }
        const coinNote = data.coins_awarded > 0 ? ` Earned <strong class="text-warning">+${data.coins_awarded} Coins</strong>!` : '';
        syncStatusEl.innerHTML = `<span class="text-success fw-semibold"><i class="bi bi-cloud-check-fill me-1"></i>Match saved &amp; leaderboard updated!${coinNote}</span>`;
      } else {
        throw new Error(data.error || 'Sync failed.');
      }
    } catch (err) {
      window.LudoOfflineSync?.enqueueMatch(payload);
      syncStatusEl.innerHTML = `<span class="text-warning"><i class="bi bi-exclamation-triangle me-1"></i>Connection issue — match queued for auto-sync.</span>`;
    }
  }

  async function startMatch() {
    clearInterval(timerInterval);
    state = {
      matchToken: null,
      players: buildPlayersFromConfig(),
      currentTurnIdx: 0,
      phase: 'roll',
      diceValue: 1,
      consecutiveSixes: 0,
      totalTurns: 1,
      legalMoves: [],
      busy: false,
      rollInFlight: false,
      moveInFlight: false,
      finished: false,
      startedAt: Date.now(),
    };

    if (!config.isOffline && window.LUDO_APP_CONFIG?.isAuthenticated && navigator.onLine) {
      btnRollDice.disabled = true;
      btnRollDice.classList.remove('ready-to-roll');
      try {
        const startResp = await fetch('/api/game/start/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': window.LUDO_APP_CONFIG?.csrfToken || '',
          },
          body: JSON.stringify({
            mode: config.mode,
            speed_mode: currentSpeedMode,
            players: state.players.map((p) => ({
              color: p.color,
              name: p.name,
              uid: p.uid,
              is_bot: p.isBot,
            })),
          }),
        });
        const startData = await startResp.json();
        if (startResp.ok && startData.ok) {
          state.matchToken = startData.match_token;
        }
      } catch (_) {}
    }

    if (speedBadgeEl) {
      speedBadgeEl.className = `speed-badge ${currentSpeedMode}`;
      speedBadgeEl.textContent = `${SPEED_SETTINGS[currentSpeedMode].label} Mode`;
    }

    matchLogEl.innerHTML = '';
    diceRot = { x: DICE_ANGLES[1].x, y: DICE_ANGLES[1].y };
    if (window.gsap) {
      diceCubeEl.classList.add('gsap-rolling');
      window.gsap.killTweensOf(diceCubeEl);
      window.gsap.set(diceCubeEl, {
        rotationX: diceRot.x,
        rotationY: diceRot.y,
        rotationZ: 0,
      });
    } else {
      diceCubeEl.style.transform = DICE_TRANSFORMS[1];
    }
    if (currentDiceValueBadgeEl) {
      currentDiceValueBadgeEl.textContent = 'Dice: 1';
    }
    if (diceResultBadgeEl) {
      diceResultBadgeEl.textContent = 'Last Roll: —';
    }
    buildBoardDOM();
    renderPlayerHUDs();
    renderDiceCustomizeModal();

    // Wait a tick for layout measurement so yard slots position accurately
    requestAnimationFrame(() => positionAllTokens());
    addLog(
      state.players[0].color,
      `Match started (${SPEED_SETTINGS[currentSpeedMode].label} Mode)! ${state.players[0].name} goes first.`
    );

    timerInterval = setInterval(() => {
      const secs = Math.floor((Date.now() - state.startedAt) / 1000);
      const mm = String(Math.floor(secs / 60)).padStart(2, '0');
      const ss = String(secs % 60).padStart(2, '0');
      matchTimerEl.textContent = `${mm}:${ss}`;
    }, 1000);

    if (state.players[0].isBot) {
      btnRollDice.disabled = true;
      btnRollDice.classList.remove('ready-to-roll');
      setTurnStatus('AI Rolling...', 'fa-robot');
      setTimeout(() => executeRoll(), 520);
    } else {
      btnRollDice.disabled = false;
      btnRollDice.classList.add('ready-to-roll');
      setTurnStatus('Your Turn — Roll!', 'fa-dice');
      dicePromptEl.textContent = `${state.players[0].name}'s turn — Click dice or press Space!`;
    }
  }

  speedSelectEl?.addEventListener('change', () => {
    const val = speedSelectEl.value;
    if (SPEED_SETTINGS[val]) {
      currentSpeedMode = val;
      startMatch();
    }
  });

  // Per-player individual dice skin selector inside match
  playerDiceSelectorsEl?.addEventListener('change', async (e) => {
    const sel = e.target.closest('.js-player-skin-select');
    if (!sel || !state) return;
    const slot = Number(sel.dataset.slot);
    const slug = sel.value;
    const all = Array.isArray(config.allSkins) && config.allSkins.length ? config.allSkins : getOfflineOrAvailableSkins();
    const chosen = all.find((s) => s.slug === slug) || FALLBACK_SKIN;

    const player = state.players.find((p) => p.slot === slot);
    if (!player) return;
    player.diceSkin = chosen;
    renderPlayerHUDs();

    // Persist primary signed-in player's dice skin selection to their account
    if (player.isPrimaryUser && window.LUDO_APP_CONFIG?.isAuthenticated && navigator.onLine) {
      try {
        await fetch('/api/shop/equip-skin/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': window.LUDO_APP_CONFIG.csrfToken,
          },
          body: JSON.stringify({ skin_slug: slug }),
        });
      } catch (_) {}
    }
  });

  // Event Listeners
  btnRollDice?.addEventListener('click', requestHumanRoll);

  document.addEventListener('keydown', (e) => {
    if (e.code === 'Space' && !e.target.matches('input, textarea, select')) {
      e.preventDefault();
      requestHumanRoll();
    }
  });

  window.addEventListener('resize', () => {
    if (state) positionAllTokens();
  });

  window.addEventListener('load', () => {
    if (state) positionAllTokens();
  });

  if (typeof ResizeObserver !== 'undefined' && boardEl) {
    const boardResizeObserver = new ResizeObserver(() => {
      if (state) positionAllTokens();
    });
    boardResizeObserver.observe(boardEl);
  }

  document.getElementById('btnToggleSound')?.addEventListener('click', () => {
    const engine = window.LudoAudioEngine;
    engine.enabled = !engine.enabled;
    const icon = document.getElementById('soundIcon');
    icon.className = engine.enabled ? 'bi bi-volume-up-fill' : 'bi bi-volume-mute-fill text-danger';
  });

  document.getElementById('btnRestartMatch')?.addEventListener('click', async () => {
    if (window.Swal) {
      const res = await window.Swal.fire({
        title: 'Restart Match?',
        text: 'All tokens will return to their starting yards.',
        icon: 'warning',
        showCancelButton: true,
        confirmButtonText: 'Restart',
        confirmButtonColor: '#f59e0b',
        cancelButtonColor: '#334155',
        customClass: { popup: 'royal-swal-popup' },
      });
      if (!res.isConfirmed) return;
    }
    startMatch();
  });
  // Elevate modals to document.body so parent stacking contexts (<main>, transforms, z-index)
  // never trap them behind Bootstrap's .modal-backdrop
  const victoryModalEl = document.getElementById('victoryModal');
  const diceCustomizeModalEl = document.getElementById('diceCustomizeModal');
  [victoryModalEl, diceCustomizeModalEl].forEach((m) => {
    if (m && m.parentElement !== document.body) {
      document.body.appendChild(m);
    }
  });

  function hideVictoryModal() {
    if (!victoryModalEl) return;
    if (typeof bootstrap !== 'undefined' && bootstrap.Modal) {
      try {
        bootstrap.Modal.getOrCreateInstance(victoryModalEl).hide();
      } catch (_) {}
    }
    victoryModalEl.classList.remove('show');
    victoryModalEl.style.display = 'none';
    victoryModalEl.setAttribute('aria-hidden', 'true');
    victoryModalEl.removeAttribute('aria-modal');
    victoryModalEl.removeAttribute('role');
    document.querySelectorAll('.modal-backdrop').forEach((bd) => bd.remove());
    document.body.classList.remove('modal-open');
    document.body.style.removeProperty('overflow');
    document.body.style.removeProperty('padding-right');
  }

  let playAgainLocked = false;
  const btnPlayAgain = document.getElementById('btnPlayAgain');
  if (btnPlayAgain) {
    btnPlayAgain.addEventListener('click', async (e) => {
      e.preventDefault();
      if (playAgainLocked) return;
      playAgainLocked = true;
      btnPlayAgain.disabled = true;
      try {
        hideVictoryModal();
        await startMatch();
      } finally {
        btnPlayAgain.disabled = false;
        playAgainLocked = false;
      }
    });
  }

  const btnVictoryLeaderboard = document.getElementById('btnVictoryLeaderboard');
  if (btnVictoryLeaderboard) {
    btnVictoryLeaderboard.addEventListener('click', (e) => {
      e.preventDefault();
      const targetUrl = btnVictoryLeaderboard.getAttribute('href') || '/leaderboard/';
      hideVictoryModal();
      window.location.assign(targetUrl);
    });
  }

  // Boot Arena
  startMatch();
})();
