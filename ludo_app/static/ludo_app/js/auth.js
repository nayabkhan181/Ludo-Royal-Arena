/**
 * Google Sign-In, Instant Profile Sign-In, AOS Init & SweetAlert2 Toast Utilities
 */
(function () {
  const prefersReducedMotion = () =>
    window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Dark / Light Mode Theme Switcher (persists in localStorage, defaults to dark)
  const THEME_STORAGE_KEY = 'ludo_royal_theme';

  function applyTheme(theme, animate) {
    const resolved = theme === 'light' ? 'light' : 'dark';
    const root = document.documentElement;
    if (animate && !prefersReducedMotion()) {
      root.classList.add('theme-transitioning');
      window.setTimeout(() => root.classList.remove('theme-transitioning'), 360);
    }
    root.setAttribute('data-theme', resolved);
    root.setAttribute('data-bs-theme', resolved);
    try {
      localStorage.setItem(THEME_STORAGE_KEY, resolved);
    } catch (e) {}

    document.querySelectorAll('.js-theme-toggle').forEach((btn) => {
      const icon = btn.querySelector('.js-theme-icon');
      const nextLabel = resolved === 'light' ? 'Switch to Dark Mode' : 'Switch to Light Mode';
      btn.setAttribute('aria-label', nextLabel);
      btn.setAttribute('title', nextLabel);
      if (icon) {
        icon.classList.toggle('fa-moon', resolved === 'dark');
        icon.classList.toggle('fa-sun', resolved === 'light');
        if (animate && !prefersReducedMotion() && window.gsap) {
          window.gsap.fromTo(
            icon,
            { rotate: -90, scale: 0.75 },
            { rotate: 0, scale: 1, duration: 0.35, ease: 'back.out(1.7)', clearProps: 'transform' }
          );
        }
      }
    });
  }

  window.applyLudoTheme = applyTheme;

  let initialTheme = 'dark';
  try {
    if (localStorage.getItem(THEME_STORAGE_KEY) === 'light') initialTheme = 'light';
  } catch (e) {}
  applyTheme(initialTheme, false);

  document.addEventListener('click', (e) => {
    const btn = e.target.closest('.js-theme-toggle');
    if (!btn) return;
    const current = document.documentElement.getAttribute('data-theme') === 'light' ? 'light' : 'dark';
    applyTheme(current === 'light' ? 'dark' : 'light', true);
  });

  window.addEventListener('storage', (e) => {
    if (e.key === THEME_STORAGE_KEY) {
      applyTheme(e.newValue === 'light' ? 'light' : 'dark', false);
    }
  });

  // Initialize AOS (Animate On Scroll) respecting reduced-motion accessibility
  if (window.AOS) {
    window.AOS.init({
      duration: 550,
      easing: 'ease-out-cubic',
      once: true,
      offset: 30,
      disable: prefersReducedMotion,
    });
  }

  window.showRoyalToast = function (message, variant = 'info') {
    const iconMap = {
      success: 'success',
      danger: 'error',
      warning: 'warning',
      info: 'info',
    };

    if (window.Swal) {
      const Toast = window.Swal.mixin({
        toast: true,
        position: 'bottom-end',
        showConfirmButton: false,
        timer: 3200,
        timerProgressBar: true,
        customClass: {
          popup: 'royal-swal-toast',
        },
      });
      Toast.fire({
        icon: iconMap[variant] || 'info',
        title: message,
      });
      return;
    }

    const container = document.getElementById('toastContainer');
    if (!container) return;

    const toastEl = document.createElement('div');
    toastEl.className = `toast align-items-center text-bg-${variant} border-0`;
    toastEl.setAttribute('role', 'alert');
    toastEl.innerHTML = `
      <div class="d-flex">
        <div class="toast-body fw-semibold">${message}</div>
        <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
      </div>
    `;
    container.appendChild(toastEl);
    const toast = new bootstrap.Toast(toastEl, { delay: 3200 });
    toast.show();
    toastEl.addEventListener('hidden.bs.toast', () => toastEl.remove());
  };

  function showAuthError(msg, containerEl) {
    const scope = containerEl?.closest('.modal-body, .royal-card') || document;
    const alertEl = scope.querySelector('.js-auth-alert') || document.getElementById('authAlert');
    const okEl = scope.querySelector('.js-auth-success');
    if (okEl) okEl.classList.add('d-none');
    if (!alertEl) return;
    alertEl.textContent = msg;
    alertEl.classList.remove('d-none');
  }

  function showAuthSuccess(msg, containerEl) {
    const scope = containerEl?.closest('.modal-body, .royal-card') || document;
    const okEl = scope.querySelector('.js-auth-success');
    const alertEl = scope.querySelector('.js-auth-alert') || document.getElementById('authAlert');
    if (alertEl) alertEl.classList.add('d-none');
    if (!okEl) return;
    okEl.textContent = msg;
    okEl.classList.remove('d-none');
  }

  function clearAuthError(containerEl) {
    const scope = containerEl?.closest('.modal-body, .royal-card') || document;
    const alertEl = scope.querySelector('.js-auth-alert') || document.getElementById('authAlert');
    const okEl = scope.querySelector('.js-auth-success');
    if (alertEl) alertEl.classList.add('d-none');
    if (okEl) okEl.classList.add('d-none');
  }

  function getNextUrl(el) {
    const card = el?.closest('.js-auth-card') || document.querySelector('.js-auth-card');
    if (card?.dataset?.nextUrl) return card.dataset.nextUrl;
    const params = new URLSearchParams(window.location.search);
    return params.get('next') || '';
  }

  function redirectToDashboard(data) {
    const targetUrl = data?.redirect_url || '/';
    const modalEl = document.getElementById('authModal');
    if (modalEl && typeof bootstrap !== 'undefined') {
      bootstrap.Modal.getInstance(modalEl)?.hide();
    }

    const preloader = document.getElementById('ludoPreloader');
    const bar = document.getElementById('preloaderProgressBar');
    const pct = document.getElementById('preloaderPercent');
    const statusText = document.getElementById('preloaderStatusText');
    const dice = document.getElementById('preloaderDice');

    if (!preloader || prefersReducedMotion()) {
      window.location.assign(targetUrl);
      return;
    }

    preloader.classList.remove('d-none');
    const steps = [
      'Authenticating Player Profile...',
      'Syncing Coins & Dice Collection...',
      'Loading Arena Statistics...',
      'Entering Ludo Royal Arena...',
    ];

    if (window.gsap && dice) {
      window.gsap.fromTo(preloader, { opacity: 0 }, { opacity: 1, duration: 0.22 });
      window.gsap.to(dice, {
        rotationX: 540,
        rotationY: 720,
        duration: 1.35,
        ease: 'power2.inOut',
      });
      const progressObj = { val: 0 };
      window.gsap.to(progressObj, {
        val: 100,
        duration: 1.3,
        ease: 'power2.inOut',
        onUpdate: () => {
          const p = Math.round(progressObj.val);
          if (bar) bar.style.width = `${p}%`;
          if (pct) pct.textContent = `${p}%`;
          if (statusText) {
            const idx = Math.min(steps.length - 1, Math.floor((p / 100) * steps.length));
            statusText.textContent = steps[idx];
          }
        },
        onComplete: () => {
          window.gsap.to(preloader, {
            opacity: 0,
            duration: 0.2,
            onComplete: () => window.location.assign(targetUrl),
          });
        },
      });
    } else {
      let p = 0;
      const timer = setInterval(() => {
        p += 12;
        if (p > 100) p = 100;
        if (bar) bar.style.width = `${p}%`;
        if (pct) pct.textContent = `${p}%`;
        if (p >= 100) {
          clearInterval(timer);
          window.location.assign(targetUrl);
        }
      }, 120);
    }
  }

  // Auth card pane switching (Sign In / Register / Forgot Password)
  const tabSignIn = document.getElementById('authTabSignIn');
  const tabRegister = document.getElementById('authTabRegister');
  const paneSignIn = document.getElementById('authSignInPane');
  const paneRegister = document.getElementById('authRegisterPane');
  const paneForgot = document.getElementById('authForgotPane');
  const btnShowForgot = document.getElementById('btnShowForgotPassword');
  const btnBackToSignIn = document.getElementById('btnBackToSignIn');

  function showAuthPane(mode) {
    clearAuthError(paneSignIn || document.body);
    if (paneSignIn) paneSignIn.classList.toggle('d-none', mode !== 'signin');
    if (paneRegister) paneRegister.classList.toggle('d-none', mode !== 'register');
    if (paneForgot) paneForgot.classList.toggle('d-none', mode !== 'forgot');
    if (tabSignIn) tabSignIn.classList.toggle('active', mode !== 'register');
    if (tabRegister) tabRegister.classList.toggle('active', mode === 'register');
  }

  if (tabSignIn) tabSignIn.addEventListener('click', () => showAuthPane('signin'));
  if (tabRegister) tabRegister.addEventListener('click', () => showAuthPane('register'));
  if (btnShowForgot) btnShowForgot.addEventListener('click', () => showAuthPane('forgot'));
  if (btnBackToSignIn) btnBackToSignIn.addEventListener('click', () => showAuthPane('signin'));

  async function submitGooglePayload(payload, triggerBtn) {
    try {
      if (triggerBtn) triggerBtn.disabled = true;
      const res = await fetch('/api/auth/google/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': window.LUDO_APP_CONFIG.csrfToken,
        },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!data.ok) {
        throw new Error(data.error || 'Google sign-in failed.');
      }
      redirectToDashboard(data);
    } catch (err) {
      showAuthError(err.message || 'Could not sign in.', triggerBtn || document.body);
    } finally {
      if (triggerBtn) triggerBtn.disabled = false;
    }
  }

  // Initialize Google Identity Services when GOOGLE_CLIENT_ID is configured
  const googleClientId = window.LUDO_APP_CONFIG?.googleClientId || '';
  if (googleClientId) {
    window.addEventListener('load', () => {
      if (window.google?.accounts?.id) {
        window.google.accounts.id.initialize({
          client_id: googleClientId,
          callback: (response) => {
            if (response?.credential) {
              submitGooglePayload({
                id_token: response.credential,
                next: getNextUrl(document.body),
              });
            }
          },
        });
      }
    });
  }

  // Continue with Google Sign-In (works on both modal & inline login card)
  document.querySelectorAll('.js-google-signin-btn').forEach((btnGoogle) => {
    btnGoogle.addEventListener('click', async () => {
      clearAuthError(btnGoogle);
      if (googleClientId && window.google?.accounts?.id) {
        window.google.accounts.id.prompt((notification) => {
          if (notification.isNotDisplayed() || notification.isSkippedMoment()) {
            submitGooglePayload(
              {
                display_name: 'Alex Rivera',
                email: 'alex.rivera@gmail.com',
                favorite_color: 'red',
                next: getNextUrl(btnGoogle),
              },
              btnGoogle
            );
          }
        });
        return;
      }

      const scope = btnGoogle.closest('.modal-body, .royal-card') || document;
      const nameInput = scope.querySelector('.js-demo-name') || document.getElementById('regDisplayName') || document.getElementById('demoDisplayName');
      const emailInput = scope.querySelector('.js-demo-email') || document.getElementById('loginEmail') || document.getElementById('demoEmail');
      const colorInput = scope.querySelector('.js-demo-color') || document.getElementById('regColor') || document.getElementById('demoColor');

      const payload = {
        display_name: (nameInput?.value || 'Alex Rivera').trim(),
        email: (emailInput?.value || 'alex.rivera@gmail.com').trim(),
        favorite_color: colorInput?.value || 'red',
        next: getNextUrl(btnGoogle),
      };
      await submitGooglePayload(payload, btnGoogle);
    });
  });

  // Email & Password Sign In
  document.querySelectorAll('.js-login-form').forEach((loginForm) => {
    loginForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      clearAuthError(loginForm);
      const email = document.getElementById('loginEmail')?.value?.trim() || '';
      const password = document.getElementById('loginPassword')?.value || '';
      try {
        const res = await fetch('/api/auth/login/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': window.LUDO_APP_CONFIG.csrfToken,
          },
          body: JSON.stringify({ email, password, next: getNextUrl(loginForm) }),
        });
        const data = await res.json();
        if (!data.ok) throw new Error(data.error || 'Sign-in failed.');
        redirectToDashboard(data);
      } catch (err) {
        showAuthError(err.message || 'Could not sign in.', loginForm);
      }
    });
  });

  // Account Registration
  document.querySelectorAll('.js-register-form').forEach((regForm) => {
    regForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      clearAuthError(regForm);
      const payload = {
        display_name: document.getElementById('regDisplayName')?.value?.trim() || '',
        email: document.getElementById('regEmail')?.value?.trim() || '',
        password: document.getElementById('regPassword')?.value || '',
        favorite_color: document.getElementById('regColor')?.value || 'red',
        next: getNextUrl(regForm),
      };
      try {
        const res = await fetch('/api/auth/register/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': window.LUDO_APP_CONFIG.csrfToken,
          },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!data.ok) throw new Error(data.error || 'Registration failed.');
        redirectToDashboard(data);
      } catch (err) {
        showAuthError(err.message || 'Could not create account.', regForm);
      }
    });
  });

  // Forgot Password Reset
  document.querySelectorAll('.js-forgot-form').forEach((forgotForm) => {
    forgotForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      clearAuthError(forgotForm);
      const email = document.getElementById('forgotEmail')?.value?.trim() || '';
      const newPassword = document.getElementById('forgotNewPassword')?.value || '';
      try {
        const res = await fetch('/api/auth/forgot-password/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': window.LUDO_APP_CONFIG.csrfToken,
          },
          body: JSON.stringify({ email, new_password: newPassword }),
        });
        const data = await res.json();
        if (!data.ok) throw new Error(data.error || 'Could not reset password.');
        showAuthPane('signin');
        const loginEmail = document.getElementById('loginEmail');
        if (loginEmail) loginEmail.value = email;
        showAuthSuccess(data.message || 'Password updated! Please sign in.', forgotForm);
      } catch (err) {
        showAuthError(err.message || 'Password reset failed.', forgotForm);
      }
    });
  });

  // Instant Profile Sign-In button on login card
  document.querySelectorAll('.js-instant-demo-btn').forEach((btn) => {
    btn.addEventListener('click', async () => {
      clearAuthError(btn);
      try {
        btn.disabled = true;
        const res = await fetch('/api/auth/demo/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': window.LUDO_APP_CONFIG.csrfToken,
          },
          body: JSON.stringify({
            display_name: 'Alex Rivera',
            email: 'alex.rivera@gmail.com',
            favorite_color: 'red',
            next: getNextUrl(btn),
          }),
        });
        const data = await res.json();
        if (!data.ok) throw new Error(data.error || 'Sign-in failed.');
        redirectToDashboard(data);
      } catch (err) {
        showAuthError(err.message || 'Could not sign in.', btn);
      } finally {
        btn.disabled = false;
      }
    });
  });

  // Modal Instant Profile Sign-In / Email & Password Form
  document.querySelectorAll('.js-demo-auth-form').forEach((demoForm) => {
    demoForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      clearAuthError(demoForm);
      const passwordInput = demoForm.querySelector('.js-demo-password');
      const payload = {
        display_name: demoForm.querySelector('.js-demo-name').value.trim(),
        email: demoForm.querySelector('.js-demo-email').value.trim(),
        password: passwordInput ? passwordInput.value : '',
        favorite_color: demoForm.querySelector('.js-demo-color').value,
        next: getNextUrl(demoForm),
      };
      try {
        const res = await fetch('/api/auth/demo/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': window.LUDO_APP_CONFIG.csrfToken,
          },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!data.ok) throw new Error(data.error || 'Sign-in failed.');
        redirectToDashboard(data);
      } catch (err) {
        showAuthError(err.message || 'Could not sign in.', demoForm);
      }
    });
  });

  // Logout with SweetAlert2 Confirmation (works from Navbar and Profile page)
  document.querySelectorAll('.js-logout-btn, #btnLogout').forEach((btnLogout) => {
    btnLogout.addEventListener('click', async () => {
      if (window.Swal) {
        const result = await window.Swal.fire({
          title: 'Sign Out?',
          text: 'Your stats and match history remain safely saved.',
          icon: 'question',
          showCancelButton: true,
          confirmButtonText: 'Yes, Sign Out',
          confirmButtonColor: '#ef4444',
          cancelButtonColor: '#334155',
          customClass: { popup: 'royal-swal-popup' },
        });
        if (!result.isConfirmed) return;
      }
      const res = await fetch('/api/auth/logout/', {
        method: 'POST',
        headers: { 'X-CSRFToken': window.LUDO_APP_CONFIG.csrfToken },
      });
      const data = await res.json().catch(() => ({}));
      window.location.assign(data.redirect_url || '/login/');
    });
  });
})();
