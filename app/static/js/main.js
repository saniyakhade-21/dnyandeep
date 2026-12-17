document.querySelectorAll('.flash').forEach(el => setTimeout(() => el.classList.add('fade'), 4500));

const promoSlides = document.querySelectorAll('[data-promo-slide]');
if (promoSlides.length > 1) {
  let activePromoSlide = 0;
  window.setInterval(() => {
    promoSlides[activePromoSlide].classList.remove('is-active');
    promoSlides[activePromoSlide].setAttribute('aria-hidden', 'true');
    activePromoSlide = (activePromoSlide + 1) % promoSlides.length;
    promoSlides[activePromoSlide].classList.add('is-active');
    promoSlides[activePromoSlide].setAttribute('aria-hidden', 'false');
  }, 4000);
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
