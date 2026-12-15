/**
 * Offline Service Worker Registration, Unlocked Skin Cache & Auto-Sync Queue
 */
(function () {
  const QUEUE_KEY = 'ludo_offline_sync_queue_v1';
  const INV_KEY = 'ludo_cached_inventory_v1';

  // Register Service Worker for true offline playability & check for updates immediately
  if ('serviceWorker' in navigator) {
    window.addEventListener('load', () => {
      navigator.serviceWorker
        .register('/sw.js', { scope: '/' })
        .then((reg) => reg.update().catch(() => {}))
        .catch(() => {});
    });
  }

  // Persist user's real DB coins & unlocked dice skins locally for offline use
  if (window.LUDO_APP_CONFIG?.isAuthenticated && window.LUDO_APP_CONFIG?.playerEconomy) {
    try {
      localStorage.setItem(
        INV_KEY,
        JSON.stringify({
          uid: window.LUDO_APP_CONFIG.userUid,
          updatedAt: Date.now(),
          economy: window.LUDO_APP_CONFIG.playerEconomy,
        })
      );
    } catch (_) {}
  }

  window.LudoOfflineSync = {
    getCachedInventory() {
      try {
        const raw = localStorage.getItem(INV_KEY);
        if (!raw) return null;
        return JSON.parse(raw);
      } catch (_) {
        return null;
      }
    },

    getQueue() {
      try {
        const raw = localStorage.getItem(QUEUE_KEY);
        return raw ? JSON.parse(raw) : [];
      } catch (_) {
        return [];
      }
    },

    enqueueMatch(matchPayload) {
      const queue = this.getQueue();
      if (!queue.some((item) => item.client_match_id === matchPayload.client_match_id)) {
        queue.push(matchPayload);
        localStorage.setItem(QUEUE_KEY, JSON.stringify(queue.slice(-25)));
      }
      this.renderQueueUI();
    },

    async syncPendingMatches(showToast = false) {
      if (!navigator.onLine || !window.LUDO_APP_CONFIG?.isAuthenticated) {
        this.renderQueueUI();
        return { synced: 0, coinsAwarded: 0 };
      }

      const queue = this.getQueue();
      if (!queue.length) {
        this.renderQueueUI();
        return { synced: 0, coinsAwarded: 0 };
      }

      const remaining = [];
      let syncedCount = 0;
      let totalCoinsAwarded = 0;
      let latestCoins = null;

      for (const item of queue) {
        try {
          const res = await fetch('/api/matches/sync-offline/', {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              'X-CSRFToken': window.LUDO_APP_CONFIG.csrfToken,
            },
            body: JSON.stringify(item),
          });
          const data = await res.json();
          if (data.ok) {
            syncedCount += 1;
            totalCoinsAwarded += Number(data.coins_awarded || 0);
            if (data.coins !== undefined && data.coins !== null) {
              latestCoins = data.coins;
            }
          } else {
            // Keep only transient server errors; drop invalid/duplicate payloads cleanly
            if (res.status >= 500) remaining.push(item);
          }
        } catch (_) {
          remaining.push(item);
        }
      }

      localStorage.setItem(QUEUE_KEY, JSON.stringify(remaining));
      if (latestCoins !== null) {
        const navBal = document.getElementById('navCoinBalance');
        if (navBal) navBal.textContent = String(latestCoins);
      }

      if (syncedCount > 0 && showToast && window.showRoyalToast) {
        window.showRoyalToast(
          `Synced ${syncedCount} offline match(es)! Earned +${totalCoinsAwarded} coins.`,
          'success'
        );
      }
      this.renderQueueUI();
      return { synced: syncedCount, coinsAwarded: totalCoinsAwarded };
    },

    renderQueueUI() {
      const badge = document.getElementById('offlineQueueCount');
      const list = document.getElementById('offlineQueueList');
      const queue = this.getQueue();
      if (badge) badge.textContent = String(queue.length);
      if (list) {
        if (!queue.length) {
          list.innerHTML = '<div class="text-secondary small text-center py-3">All offline matches are synced!</div>';
        } else {
          list.innerHTML = queue
            .map(
              (m) => `
              <div class="invite-player-row d-flex justify-content-between align-items-center small">
                <div>
                  <span class="color-badge ${m.winner_color}">${m.winner_color}</span>
                  <strong class="text-white ms-1">${m.winner_name}</strong>
                  <span class="text-secondary ms-1">(${m.speed_mode}, ${m.players.length}P)</span>
                </div>
                <span class="badge bg-warning bg-opacity-20 text-warning">Pending Sync</span>
              </div>
            `
            )
            .join('');
        }
      }
    },
  };

  window.addEventListener('online', () => {
    window.LudoOfflineSync.syncPendingMatches(true);
  });

  document.addEventListener('DOMContentLoaded', () => {
    window.LudoOfflineSync.syncPendingMatches(true);
  });
})();
