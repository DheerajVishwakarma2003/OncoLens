/* OncoLens — main.js */
'use strict';

// ── Theme ────────────────────────────────────────────────────────────────────
const THEME_KEY = 'oncolens-theme';
const root      = document.documentElement;
const themeBtn  = document.getElementById('theme-toggle');

function applyTheme(theme) {
  root.setAttribute('data-theme', theme);
  if (themeBtn) themeBtn.textContent = theme === 'dark' ? '🌙' : '☀️';
}

function initTheme() {
  const saved = localStorage.getItem(THEME_KEY) || 'dark';
  applyTheme(saved);
}

themeBtn && themeBtn.addEventListener('click', () => {
  const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
  applyTheme(next);
  localStorage.setItem(THEME_KEY, next);
});

initTheme();

// ── Mobile nav ───────────────────────────────────────────────────────────────
const hamburger    = document.getElementById('hamburger');
const mobileDrawer = document.getElementById('mobile-drawer');

hamburger && hamburger.addEventListener('click', () => {
  const open = mobileDrawer.style.display === 'flex';
  mobileDrawer.style.display = open ? 'none' : 'flex';
});

// ── Flash auto-dismiss ───────────────────────────────────────────────────────
document.querySelectorAll('.alert').forEach((el, i) => {
  setTimeout(() => {
    el.style.transition = 'opacity 0.5s ease, transform 0.5s ease';
    el.style.opacity = '0';
    el.style.transform = 'translateX(20px)';
    setTimeout(() => el.remove(), 500);
  }, 4000 + i * 500);
});

// ── Accordion ────────────────────────────────────────────────────────────────
document.querySelectorAll('.accordion-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    const item   = btn.closest('.accordion-item');
    const body   = item.querySelector('.accordion-body');
    const isOpen = body.classList.contains('open');

    // Close all in same accordion
    const parent = item.closest('.accordion');
    parent.querySelectorAll('.accordion-body.open').forEach(b => b.classList.remove('open'));
    parent.querySelectorAll('.accordion-btn.open').forEach(b => b.classList.remove('open'));

    if (!isOpen) {
      body.classList.add('open');
      btn.classList.add('open');
    }
  });
});

// ── Intersection observer — fade-in on scroll ────────────────────────────────
const observer = new IntersectionObserver(entries => {
  entries.forEach(e => {
    if (e.isIntersecting) {
      e.target.style.opacity    = '1';
      e.target.style.transform  = 'none';
      observer.unobserve(e.target);
    }
  });
}, { threshold: 0.1 });

document.querySelectorAll('.fade-in, .fade-in-2, .fade-in-3').forEach(el => {
  el.style.opacity   = '0';
  el.style.transform = 'translateY(20px)';
  el.style.transition = 'opacity 0.6s ease, transform 0.6s ease';
  observer.observe(el);
});
