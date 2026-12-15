/**
 * Dice Skins Shop Interactions, Live 3D Previews, Equip & Coin Updates
 */
(function () {
  function spinPreviewDice(cube) {
    if (!cube) return;
    if (window.gsap) {
      window.gsap.fromTo(
        cube,
        { rotationX: -16, rotationY: 22 },
        { rotationX: '+=360', rotationY: '+=540', duration: 0.75, ease: 'power2.out' }
      );
    } else {
      cube.classList.add('rolling');
      setTimeout(() => cube.classList.remove('rolling'), 550);
    }
  }

  document.querySelectorAll('.js-preview-spin').forEach((stage) => {
    stage.addEventListener('click', () => {
      spinPreviewDice(stage.querySelector('.dice-cube'));
    });
  });

  // Filter buttons
  document.querySelectorAll('.js-shop-filter').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.js-shop-filter').forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');
      const filter = btn.dataset.filter;

      document.querySelectorAll('.shop-skin-col').forEach((col) => {
        const isAnim = col.dataset.animated === 'true';
        const rarity = col.dataset.rarity;
        const isOwned = col.dataset.owned === 'true';

        let show = true;
        if (filter === 'animated') show = isAnim;
        else if (filter === 'legendary') show = rarity === 'epic' || rarity === 'legendary';
        else if (filter === 'owned') show = isOwned;

        col.style.display = show ? '' : 'none';
      });
    });
  });

  function updateBalances(coins) {
    const target = Number(coins || 0);
    const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    ['shopCoinBalance', 'navCoinBalance'].forEach((id) => {
      const el = document.getElementById(id);
      if (!el) return;
      if (!reduced && window.gsap) {
        const start = Number(el.textContent || target);
        const obj = { val: start };
        window.gsap.to(obj, {
          val: target,
          duration: 0.65,
          ease: 'power2.out',
          onUpdate: () => {
            el.textContent = String(Math.round(obj.val));
          },
        });
      } else {
        el.textContent = String(target);
      }
    });
  }

  async function refreshTransactionsTable() {
    const tbody = document.getElementById('txHistoryBody');
    if (!tbody) return;
    try {
      const res = await fetch('/api/economy/transactions/');
      const data = await res.json();
      if (data.ok && Array.isArray(data.transactions)) {
        tbody.innerHTML = data.transactions
          .map(
            (tx) => `
            <tr>
              <td>
                <div class="fw-semibold small text-white">${tx.tx_label}</div>
                <div class="text-secondary" style="font-size: 0.72rem;">${tx.description}</div>
              </td>
              <td class="font-mono fw-bold ${tx.amount >= 0 ? 'text-success' : 'text-danger'}">
                ${tx.amount >= 0 ? '+' : ''}${tx.amount}
              </td>
              <td class="font-mono text-warning">${tx.balance_after}</td>
              <td class="font-mono small text-secondary">${tx.created_at}</td>
            </tr>
          `
          )
          .join('');
      }
    } catch (_) {}
  }

  function renderCatalogCardsState(catalog, equippedSkin) {
    const label = document.getElementById('shopEquippedLabel');
    if (label && equippedSkin) label.textContent = equippedSkin.name;

    catalog.forEach((skin) => {
      const card = document.querySelector(`.skin-card[data-skin-slug="${skin.slug}"]`);
      if (!card) return;
      const col = card.closest('.shop-skin-col');
      if (col) col.dataset.owned = skin.is_owned ? 'true' : 'false';
      card.classList.toggle('border-warning', skin.is_equipped);
      card.classList.toggle('border-opacity-75', skin.is_equipped);

      const footer = card.querySelector('.pt-2.border-top');
      if (!footer) return;
      if (skin.is_equipped) {
        footer.innerHTML = `
          <button type="button" class="btn btn-success w-100 fw-semibold" disabled data-slug="${skin.slug}">
            <i class="fa-solid fa-circle-check me-1"></i> Equipped
          </button>`;
      } else if (skin.is_owned) {
        footer.innerHTML = `
          <button type="button" class="btn btn-outline-warning w-100 fw-semibold js-equip-skin" data-slug="${skin.slug}" data-name="${skin.name}">
            <i class="fa-solid fa-hand-pointer me-1"></i> Equip Skin
          </button>`;
      } else if (skin.can_afford) {
        footer.innerHTML = `
          <button type="button" class="btn btn-royal-gold w-100 fw-bold js-buy-skin" data-slug="${skin.slug}" data-name="${skin.name}" data-price="${skin.price}">
            <i class="fa-solid fa-coins me-1"></i> Buy for ${skin.price} Coins
          </button>`;
      } else {
        footer.innerHTML = `
          <button type="button" class="btn btn-outline-secondary w-100 fw-semibold js-buy-skin" data-slug="${skin.slug}" data-name="${skin.name}" data-price="${skin.price}">
            <i class="fa-solid fa-lock me-1"></i> Locked &bull; ${skin.price} Coins
          </button>`;
      }
    });
  }

  // Delegated Buy & Equip actions
  document.getElementById('shopCatalogGrid')?.addEventListener('click', async (e) => {
    const buyBtn = e.target.closest('.js-buy-skin');
    const equipBtn = e.target.closest('.js-equip-skin');

    if (buyBtn) {
      const slug = buyBtn.dataset.slug;
      const name = buyBtn.dataset.name;
      const price = buyBtn.dataset.price;

      if (window.Swal) {
        const confirm = await window.Swal.fire({
          title: `Unlock ${name}?`,
          text: `This will deduct ${price} coins from your balance and equip ${name}.`,
          icon: 'question',
          showCancelButton: true,
          confirmButtonText: `Buy (${price} Coins)`,
          confirmButtonColor: '#f59e0b',
          cancelButtonColor: '#334155',
          customClass: { popup: 'royal-swal-popup' },
        });
        if (!confirm.isConfirmed) return;
      }

      try {
        buyBtn.disabled = true;
        const res = await fetch('/api/shop/buy-skin/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': window.LUDO_APP_CONFIG.csrfToken,
          },
          body: JSON.stringify({ skin_slug: slug }),
        });
        const data = await res.json();
        if (!data.ok) throw new Error(data.error || 'Purchase failed.');
        updateBalances(data.coins);
        renderCatalogCardsState(data.catalog, data.equipped_skin);
        await refreshTransactionsTable();
        if (window.confetti && !(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches)) {
          window.confetti({ particleCount: 55, spread: 60, origin: { y: 0.7 } });
        }
        if (window.Swal) {
          window.Swal.fire({
            icon: 'success',
            title: `${name} Unlocked!`,
            text: 'Your new dice skin is now equipped for matches.',
            timer: 2000,
            showConfirmButton: false,
            customClass: { popup: 'royal-swal-popup animate__animated animate__zoomIn' },
          });
        }
      } catch (err) {
        window.showRoyalToast(err.message || 'Could not purchase skin.', 'warning');
        buyBtn.disabled = false;
      }
      return;
    }

    if (equipBtn) {
      const slug = equipBtn.dataset.slug;
      const name = equipBtn.dataset.name;
      try {
        equipBtn.disabled = true;
        const res = await fetch('/api/shop/equip-skin/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': window.LUDO_APP_CONFIG.csrfToken,
          },
          body: JSON.stringify({ skin_slug: slug }),
        });
        const data = await res.json();
        if (!data.ok) throw new Error(data.error || 'Could not equip skin.');
        renderCatalogCardsState(data.catalog, data.equipped_skin);
        window.showRoyalToast(`Equipped ${name}!`, 'success');
      } catch (err) {
        window.showRoyalToast(err.message || 'Could not equip skin.', 'danger');
        equipBtn.disabled = false;
      }
    }
  });
})();
