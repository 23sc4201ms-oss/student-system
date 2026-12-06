const menuButton = document.querySelector('.menu-toggle');
const navigation = document.querySelector('#main-navigation');

function closeMenu() {
  document.body.classList.remove('navigation-open');
  menuButton?.setAttribute('aria-expanded', 'false');
}

menuButton?.addEventListener('click', () => {
  const isOpen = document.body.classList.toggle('navigation-open');
  menuButton.setAttribute('aria-expanded', String(isOpen));
});
document.addEventListener('click', (event) => {
  if (!navigation?.contains(event.target) && !menuButton?.contains(event.target)) closeMenu();
});
navigation?.addEventListener('click', (event) => {
  if (event.target.closest('a')) closeMenu();
});
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && document.body.classList.contains('navigation-open')) {
    closeMenu();
    menuButton?.focus();
  }
});

function setFormBusy(form) {
  const button = form.querySelector('button[type="submit"]');
  if (!button) return;
  if (!button.dataset.originalLabel) {
    button.dataset.originalLabel = button.textContent.trim();
  }
  button.disabled = true;
  button.textContent = form.dataset.busyLabel || 'Saving...';
}

window.addEventListener('pageshow', (event) => {
  if (!event.persisted) return;
  document.querySelectorAll('form').forEach((form) => {
    delete form.dataset.confirmed;
    const button = form.querySelector('button[type="submit"]');
    if (button && button.dataset.originalLabel) {
      button.disabled = false;
      button.textContent = button.dataset.originalLabel;
    }
  });
});

const confirmDialog = document.querySelector('[data-confirm-dialog]');
const confirmTitle = document.querySelector('#confirmation-title');
const confirmDescription = document.querySelector('#confirmation-description');
const confirmAccept = document.querySelector('[data-confirm-accept]');
let pendingConfirmForm = null;

if (confirmDialog) {
  confirmDialog.addEventListener('close', () => {
    const form = pendingConfirmForm;
    pendingConfirmForm = null;
    if (confirmDialog.returnValue === 'confirm' && form) {
      form.dataset.confirmed = 'true';
      setFormBusy(form);
      form.submit();
    }
    confirmDialog.returnValue = '';
  });
}

document.querySelectorAll('form[data-confirm]').forEach((form) => {
  form.addEventListener('submit', (event) => {
    if (form.dataset.confirmed === 'true') {
      setFormBusy(form);
      return;
    }
    event.preventDefault();
    const message = form.dataset.confirm || 'Are you sure you want to continue?';
    if (!confirmDialog || typeof confirmDialog.showModal !== 'function') {
      if (window.confirm(message)) {
        form.dataset.confirmed = 'true';
        setFormBusy(form);
        form.submit();
      }
      return;
    }
    pendingConfirmForm = form;
    if (confirmTitle) confirmTitle.textContent = form.dataset.confirmTitle || 'Confirm action';
    if (confirmDescription) confirmDescription.textContent = message;
    if (confirmAccept) confirmAccept.textContent = form.dataset.confirmButton || 'Confirm';
    confirmDialog.returnValue = '';
    confirmDialog.showModal();
  });
});

document.querySelectorAll('form[data-record-form]:not([data-confirm])').forEach((form) => {
  form.addEventListener('submit', (event) => {
    if (!event.defaultPrevented) setFormBusy(form);
  });
});

function dismissToast(toast) {
  const region = toast.closest('.toast-region');
  toast.remove();
  if (region && !region.querySelector('[data-toast]')) {
    region.remove();
  }
}

document.querySelectorAll('[data-toast]').forEach((toast) => {
  const closeButton = toast.querySelector('[data-toast-close]');
  closeButton?.addEventListener('click', () => dismissToast(toast));

  const delay = Number.parseInt(toast.dataset.autoDismiss || '', 10);
  if (!Number.isFinite(delay) || delay <= 0) return;

  let timerId = window.setTimeout(() => dismissToast(toast), delay);
  const pause = () => {
    if (timerId) {
      window.clearTimeout(timerId);
      timerId = 0;
    }
  };
  const resume = () => {
    pause();
    timerId = window.setTimeout(() => dismissToast(toast), delay);
  };
  toast.addEventListener('mouseenter', pause);
  toast.addEventListener('mouseleave', resume);
  toast.addEventListener('focusin', pause);
  toast.addEventListener('focusout', resume);
});
