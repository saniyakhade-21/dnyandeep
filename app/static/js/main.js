document.querySelectorAll('.flash').forEach(el => setTimeout(() => el.classList.add('fade'), 4500));

const promoSlides = document.querySelectorAll('[data-promo-slide]');
if (promoSlides.length > 1) {
  let activePromoSlide = 0;
  const promoDots = document.querySelectorAll('[data-promo-to]');
  const promoToggle = document.querySelector('[data-promo-toggle]');
  const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let promoTimer;
  let promoPaused = prefersReducedMotion;

  const showPromoSlide = index => {
    activePromoSlide = (index + promoSlides.length) % promoSlides.length;
    promoSlides.forEach((slide, slideIndex) => {
      const isActive = slideIndex === activePromoSlide;
      slide.classList.toggle('is-active', isActive);
      slide.setAttribute('aria-hidden', String(!isActive));
    });
    promoDots.forEach((dot, dotIndex) => {
      const isActive = dotIndex === activePromoSlide;
      dot.classList.toggle('is-active', isActive);
      if (isActive) dot.setAttribute('aria-current', 'true');
      else dot.removeAttribute('aria-current');
    });
  };

  const updatePromoTimer = () => {
    window.clearInterval(promoTimer);
    if (!promoPaused) {
      promoTimer = window.setInterval(() => showPromoSlide(activePromoSlide + 1), 4000);
    }
    if (promoToggle) {
      promoToggle.textContent = promoPaused ? 'Play' : 'Pause';
      promoToggle.setAttribute('aria-label', `${promoPaused ? 'Play' : 'Pause'} slideshow`);
    }
  };

  document.querySelector('[data-promo-prev]')?.addEventListener('click', () => showPromoSlide(activePromoSlide - 1));
  document.querySelector('[data-promo-next]')?.addEventListener('click', () => showPromoSlide(activePromoSlide + 1));
  promoDots.forEach((dot, index) => dot.addEventListener('click', () => showPromoSlide(index)));
  promoToggle?.addEventListener('click', () => {
    promoPaused = !promoPaused;
    updatePromoTimer();
  });
  updatePromoTimer();
}

const menuToggle = document.querySelector('[data-menu-toggle]');
const primaryNavigation = document.getElementById('primary-navigation');
if (menuToggle && primaryNavigation) {
  menuToggle.addEventListener('click', () => {
    const expanded = menuToggle.getAttribute('aria-expanded') === 'true';
    menuToggle.setAttribute('aria-expanded', String(!expanded));
    primaryNavigation.classList.toggle('open', !expanded);
  });
}

document.querySelectorAll('.public-post-card').forEach(card => {
  const tabs = card.querySelectorAll('[data-resource-tab]');
  if (!tabs.length) return;

  tabs.forEach(tab => {
    tab.addEventListener('click', () => {
      const target = tab.dataset.resourceTab;
      tabs.forEach(candidate => {
        const active = candidate === tab;
        candidate.classList.toggle('is-active', active);
        candidate.setAttribute('aria-selected', String(active));
      });
      card.querySelectorAll('[data-resource-panel]').forEach(panel => {
        const active = panel.dataset.resourcePanel === target;
        panel.classList.toggle('is-active', active);
        panel.hidden = !active;
      });
    });
  });
});

const imageDialog = document.querySelector('.image-zoom-dialog');
if (imageDialog) {
  const image = imageDialog.querySelector('.image-zoom-target');
  const viewport = imageDialog.querySelector('.image-zoom-viewport');
  let zoom = 1;

  const setZoom = value => {
    zoom = Math.min(4, Math.max(1, value));
    image.style.transform = `scale(${zoom})`;
  };

  document.querySelectorAll('.post-image-trigger').forEach(button => {
    button.addEventListener('click', () => {
      image.src = button.dataset.imageSrc;
      image.alt = button.dataset.imageAlt || '';
      setZoom(1);
      imageDialog.showModal();
    });
  });

  imageDialog.querySelectorAll('[data-zoom-action]').forEach(button => {
    button.addEventListener('click', () => {
      const action = button.dataset.zoomAction;
      if (action === 'in') setZoom(zoom + 0.25);
      if (action === 'out') setZoom(zoom - 0.25);
      if (action === 'reset') setZoom(1);
      if (action === 'close') imageDialog.close();
    });
  });

  viewport.addEventListener('wheel', event => {
    if (!imageDialog.open) return;
    event.preventDefault();
    setZoom(zoom + (event.deltaY < 0 ? 0.1 : -0.1));
  }, { passive: false });

  imageDialog.addEventListener('click', event => {
    if (event.target === imageDialog) imageDialog.close();
  });
}
