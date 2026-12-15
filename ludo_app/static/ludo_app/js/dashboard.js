/**
 * Dashboard Launcher, Game Speed Mode Hints & Registered Player Invites (with SweetAlert2)
 */
(function () {
  const prefersReduced =
    window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Animate Welcome Section (heading fade+slide-up first, then word-by-word description reveal)
  if (!prefersReduced && window.gsap) {
    const welcomeHeading = document.getElementById('welcomeHeading');
    const welcomeDesc = document.getElementById('welcomeDescription');
    if (welcomeHeading || welcomeDesc) {
      const tl = window.gsap.timeline();
      if (welcomeHeading) {
        tl.fromTo(
          welcomeHeading,
          { opacity: 0, y: 18 },
          { opacity: 1, y: 0, duration: 0.68, ease: 'power3.out', clearProps: 'transform,opacity' }
        );
      }
      if (welcomeDesc) {
        const rawText = (welcomeDesc.textContent || '').trim();
        if (rawText) {
          welcomeDesc.setAttribute('aria-label', rawText);
          welcomeDesc.textContent = '';
          const words = rawText.split(/\s+/);
          const wordSpans = [];
          words.forEach((word, idx) => {
            const span = document.createElement('span');
            span.className = 'welcome-word';
            span.textContent = word;
            span.setAttribute('aria-hidden', 'true');
            welcomeDesc.appendChild(span);
            wordSpans.push(span);
            if (idx < words.length - 1) {
              welcomeDesc.appendChild(document.createTextNode(' '));
            }
          });
          tl.fromTo(
            wordSpans,
            { opacity: 0, y: 8 },
            {
              opacity: 1,
              y: 0,
              duration: 0.34,
              stagger: 0.024,
              ease: 'power2.out',
              clearProps: 'transform,opacity',
            },
            welcomeHeading ? '-=0.22' : 0
          );
        }
      }
    }
  }

  // Animate Gaming Statistics counters & XP progress bar smoothly on Dashboard load
  if (!prefersReduced && window.gsap) {
    document.querySelectorAll('.js-stat-counter').forEach((el, idx) => {
      const target = Number(el.dataset.target || el.textContent || 0);
      if (!Number.isFinite(target) || target <= 0) return;
      const counter = { val: 0 };
      window.gsap.to(counter, {
        val: target,
        duration: 0.9,
        delay: 0.08 * idx,
        ease: 'power2.out',
        onUpdate: () => {
          el.textContent = String(Math.round(counter.val));
        },
      });
    });

    const xpBar = document.getElementById('xpProgressBar');
    if (xpBar) {
      const pct = Number(xpBar.dataset.xpPct || 0);
      window.gsap.fromTo(
        xpBar,
        { width: '0%' },
        { width: `${pct}%`, duration: 1.0, delay: 0.2, ease: 'power2.out' }
      );
    }
  }

  const SPEED_HINTS = {
    easy: 'Easy – Relax, learn, and enjoy a beginner-friendly match.',
    medium: 'Medium – Test your skills with balanced AI opponents.',
    fast: 'Fast – Enjoy quick matches and faster gameplay.',
  };

  const hintEl = document.getElementById('speedHintText');
  document.querySelectorAll('input[name="speed"]').forEach((radio) => {
    radio.addEventListener('change', () => {
      if (hintEl && radio.checked) {
        hintEl.textContent = SPEED_HINTS[radio.value] || '';
      }
    });
  });

  // Search filter for registered players
  const searchInput = document.getElementById('inviteUserSearch');
  if (searchInput) {
    searchInput.addEventListener('input', () => {
      const q = searchInput.value.trim().toLowerCase();
      document.querySelectorAll('#registeredUsersList .invite-player-row').forEach((row) => {
        const text = row.dataset.playerName || '';
        row.style.display = text.includes(q) ? '' : 'none';
      });
    });
  }

  const seenInviteIds = new Set();
  let initialInvitesLoaded = false;

  function renderInvitesHtml(incoming, outgoing) {
    if ((!incoming || !incoming.length) && (!outgoing || !outgoing.length)) {
      return `
        <div class="text-center py-5 text-secondary small">
          <i class="fa-solid fa-inbox fs-2 d-block mb-2 opacity-50"></i>
          No pending challenges yet. Invite friends to start a live match!
        </div>
      `;
    }

    const parts = [];
    (incoming || []).forEach((inv) => {
      seenInviteIds.add(inv.invite_id);
      const actions =
        inv.status === 'pending'
          ? `
            <div class="d-flex gap-2">
              <button type="button" class="btn btn-sm btn-success flex-fill btn-respond-invite" data-invite-id="${inv.invite_id}" data-action="accept">
                <i class="bi bi-check-lg me-1"></i>Accept &amp; Play
              </button>
              <button type="button" class="btn btn-sm btn-outline-danger btn-respond-invite" data-invite-id="${inv.invite_id}" data-action="decline">
                Decline
              </button>
            </div>
          `
          : inv.status === 'accepted'
          ? `
            <a href="/play/?mode=friends&speed=${inv.speed_mode}&players=${inv.player_count}&invite=${inv.invite_id}" class="btn btn-sm btn-royal-gold w-100">
              <i class="bi bi-play-fill me-1"></i>Enter Shared Arena
            </a>
          `
          : '';

      parts.push(`
        <div class="invite-player-row">
          <div class="d-flex justify-content-between align-items-start gap-2 mb-2">
            <div class="d-flex align-items-center gap-2">
              <img src="${inv.from_avatar}" alt="${inv.from_name}" class="user-avatar-sm">
              <div>
                <div class="small fw-bold text-white">${inv.from_name} invited you</div>
                <div class="text-secondary" style="font-size: 0.72rem;">
                  <span class="speed-badge ${inv.speed_mode}">${inv.speed_mode}</span> &bull; ${inv.player_count}P
                </div>
              </div>
            </div>
            <span class="badge bg-info bg-opacity-25 text-info text-uppercase">${inv.status}</span>
          </div>
          ${actions}
        </div>
      `);
    });

    (outgoing || []).forEach((inv) => {
      const statusColor =
        inv.status === 'accepted' ? 'bg-success' : inv.status === 'declined' ? 'bg-danger' : 'bg-secondary';
      const actions =
        inv.status === 'accepted'
          ? `
            <a href="/play/?mode=friends&speed=${inv.speed_mode}&players=${inv.player_count}&invite=${inv.invite_id}" class="btn btn-sm btn-royal-gold w-100">
              <i class="bi bi-play-fill me-1"></i>Join Match with ${inv.to_name}
            </a>
          `
          : inv.status === 'pending'
          ? `
            <div class="d-flex gap-2">
              <a href="/play/?mode=friends&speed=${inv.speed_mode}&players=${inv.player_count}&invite=${inv.invite_id}" class="btn btn-sm btn-outline-info flex-fill">
                Start Match Now
              </a>
              <button type="button" class="btn btn-sm btn-outline-secondary btn-respond-invite" data-invite-id="${inv.invite_id}" data-action="cancel">
                Cancel
              </button>
            </div>
          `
          : '';

      parts.push(`
        <div class="invite-player-row">
          <div class="d-flex justify-content-between align-items-center gap-2 mb-2">
            <div>
              <div class="small fw-semibold text-white">To: ${inv.to_name}</div>
              <div class="text-secondary" style="font-size: 0.72rem;">
                <span class="speed-badge ${inv.speed_mode}">${inv.speed_mode}</span> &bull; ${inv.player_count}P
              </div>
            </div>
            <span class="badge ${statusColor} text-uppercase">${inv.status}</span>
          </div>
          ${actions}
        </div>
      `);
    });

    return parts.join('');
  }

  async function respondToInvite(inviteId, action) {
    const res = await fetch('/api/invites/respond/', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': window.LUDO_APP_CONFIG.csrfToken,
      },
      body: JSON.stringify({ invite_id: inviteId, action }),
    });
    const data = await res.json();
    if (!data.ok) throw new Error(data.error || 'Action failed.');
    if (action === 'accept' && data.play_url) {
      window.location.assign(data.play_url);
      return true;
    }
    return false;
  }

  async function notifyNewIncomingInvite(inv) {
    if (!window.Swal) {
      window.showRoyalToast(`${inv.from_name} invited you to play (${inv.speed_mode.toUpperCase()})!`, 'info');
      return;
    }
    const result = await window.Swal.fire({
      title: 'Match Invitation!',
      html: `<strong>${inv.from_name}</strong> invited you to a <strong>${inv.player_count}P ${inv.speed_mode.toUpperCase()}</strong> Ludo match.`,
      imageUrl: inv.from_avatar || undefined,
      imageWidth: 64,
      imageHeight: 64,
      showCancelButton: true,
      confirmButtonText: 'Accept & Play',
      cancelButtonText: 'Decline',
      confirmButtonColor: '#10b981',
      cancelButtonColor: '#ef4444',
      customClass: { popup: 'royal-swal-popup' },
    });
    if (result.isConfirmed) {
      await respondToInvite(inv.invite_id, 'accept');
    } else if (result.dismiss === window.Swal.DismissReason.cancel) {
      await respondToInvite(inv.invite_id, 'decline');
      await refreshInvites();
    }
  }

  async function refreshInvites() {
    const container = document.getElementById('invitesContainer');
    if (!container) return;
    try {
      const res = await fetch('/api/invites/');
      const data = await res.json();
      if (data.ok) {
        if (initialInvitesLoaded) {
          const freshPending = (data.incoming || []).find(
            (inv) => inv.status === 'pending' && !seenInviteIds.has(inv.invite_id)
          );
          if (freshPending) {
            seenInviteIds.add(freshPending.invite_id);
            notifyNewIncomingInvite(freshPending).catch(() => {});
          }
        }
        initialInvitesLoaded = true;
        container.innerHTML = renderInvitesHtml(data.incoming, data.outgoing);
      }
    } catch (_) {}
  }

  // Send Invite with SweetAlert2 feedback
  document.getElementById('registeredUsersList')?.addEventListener('click', async (e) => {
    const btn = e.target.closest('.btn-send-invite');
    if (!btn) return;
    const toUid = btn.dataset.toUid;
    const toName = btn.dataset.toName;
    const speedMode = document.getElementById('inviteSpeedSelect')?.value || 'medium';
    const playerCount = document.getElementById('invitePlayersSelect')?.value || 2;

    try {
      btn.disabled = true;
      const res = await fetch('/api/invites/send/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': window.LUDO_APP_CONFIG.csrfToken,
        },
        body: JSON.stringify({
          to_uid: toUid,
          speed_mode: speedMode,
          player_count: Number(playerCount),
        }),
      });
      const data = await res.json();
      if (!data.ok) throw new Error(data.error || 'Could not send invite.');
      if (window.Swal) {
        window.Swal.fire({
          icon: 'success',
          title: 'Invitation Sent!',
          text: `${toName} has been invited to a ${playerCount}P ${speedMode.toUpperCase()} match.`,
          timer: 2000,
          showConfirmButton: false,
          customClass: { popup: 'royal-swal-popup' },
        });
      } else {
        window.showRoyalToast(`Invite sent to ${toName} (${speedMode.toUpperCase()})!`, 'success');
      }
      await refreshInvites();
    } catch (err) {
      window.showRoyalToast(err.message || 'Invite failed.', 'danger');
    } finally {
      btn.disabled = false;
    }
  });

  // Accept / Decline / Cancel Invite
  document.getElementById('invitesContainer')?.addEventListener('click', async (e) => {
    const btn = e.target.closest('.btn-respond-invite');
    if (!btn) return;
    const inviteId = btn.dataset.inviteId;
    const action = btn.dataset.action;

    if (action === 'cancel' && window.Swal) {
      const confirmCancel = await window.Swal.fire({
        title: 'Cancel Invitation?',
        text: 'This pending match invitation will be withdrawn.',
        icon: 'warning',
        showCancelButton: true,
        confirmButtonText: 'Yes, Cancel',
        confirmButtonColor: '#ef4444',
        cancelButtonColor: '#334155',
        customClass: { popup: 'royal-swal-popup' },
      });
      if (!confirmCancel.isConfirmed) return;
    }

    try {
      btn.disabled = true;
      const redirected = await respondToInvite(inviteId, action);
      if (!redirected) await refreshInvites();
    } catch (err) {
      window.showRoyalToast(err.message || 'Could not update invite.', 'danger');
      btn.disabled = false;
    }
  });

  document.getElementById('btnRefreshInvites')?.addEventListener('click', refreshInvites);
  if (document.getElementById('invitesContainer')) {
    refreshInvites();
    setInterval(refreshInvites, 8000);
  }
})();
