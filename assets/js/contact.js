(function () {
  'use strict';

  var EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

  var UI_TEXT = {
    tr: {
      nameRequired: 'Ad soyad girin.',
      emailRequired: 'E-posta adresinizi girin.',
      emailInvalid: 'Geçerli bir e-posta adresi girin.',
      messageRequired: 'Mesajınızı girin.',
      validationSummary: 'İşaretli alanları kontrol edin.',
      sendingButton: 'Gönderiliyor...',
      sendingStatus: 'Mesaj gönderiliyor...',
      successStatus: 'Mesajınız gönderildi.',
      errorStatus: 'Mesaj gönderilemedi. Tekrar deneyin ya da doğrudan e-posta gönderin.',
      notConfigured: 'Form henüz etkin değil. Doğrudan e-posta ile ulaşabilirsiniz.'
    },
    en: {
      nameRequired: 'Enter your name.',
      emailRequired: 'Enter your email address.',
      emailInvalid: 'Enter a valid email address.',
      messageRequired: 'Enter your message.',
      validationSummary: 'Check the highlighted fields.',
      sendingButton: 'Sending...',
      sendingStatus: 'Sending message...',
      successStatus: 'Message sent.',
      errorStatus: 'Message could not be sent. Try again or send an email directly.',
      notConfigured: 'The form is not active yet. Reach out directly by email.'
    }
  };

  function getPageLang() {
    var htmlLang = (document.documentElement.getAttribute('lang') || '').toLowerCase();
    return htmlLang.indexOf('en') === 0 ? 'en' : 'tr';
  }

  function setFieldError(field, errorEl, message) {
    if (!field || !errorEl) {
      return;
    }
    var errorClass = field.tagName.toLowerCase() === 'textarea'
      ? 'form-textarea--error'
      : 'form-input--error';

    if (message) {
      field.setAttribute('aria-invalid', 'true');
      field.setAttribute('aria-describedby', errorEl.id);
      field.classList.add(errorClass, 'is-invalid');
      errorEl.textContent = message;
    } else {
      field.removeAttribute('aria-invalid');
      field.removeAttribute('aria-describedby');
      field.classList.remove(errorClass, 'is-invalid');
      errorEl.textContent = '';
    }
  }

  function setStatus(statusEl, type, message) {
    if (!statusEl) {
      return;
    }
    statusEl.classList.remove('form-status--sending', 'form-status--success', 'form-status--error');
    if (type) {
      statusEl.classList.add('form-status--' + type);
    }
    statusEl.textContent = message || '';
  }

  function initContactForm() {
    var form = document.getElementById('contact-form');
    if (!form) {
      return;
    }

    var text = UI_TEXT[getPageLang()];
    var nameField = document.getElementById('contact-name');
    var nameError = document.getElementById('contact-name-error');
    var emailField = document.getElementById('contact-email');
    var emailError = document.getElementById('contact-email-error');
    var messageField = document.getElementById('contact-message');
    var messageError = document.getElementById('contact-message-error');
    var honeypotField = document.getElementById('contact-website');
    var submitBtn = document.getElementById('contact-submit');
    var statusEl = document.getElementById('contact-status');

    if (!nameField || !emailField || !messageField || !submitBtn || !statusEl) {
      return;
    }

    // Keep native HTML5 validation when JS is disabled; enhance progressively when JS runs.
    form.setAttribute('novalidate', '');

    var defaultSubmitLabel = submitBtn.textContent;
    var isSubmitting = false;

    function validateName() {
      var val = nameField.value.trim();
      var msg = val ? '' : text.nameRequired;
      setFieldError(nameField, nameError, msg);
      return !msg;
    }

    function validateEmail() {
      var val = emailField.value.trim();
      var msg = '';
      if (!val) {
        msg = text.emailRequired;
      } else if (!EMAIL_RE.test(val)) {
        msg = text.emailInvalid;
      }
      setFieldError(emailField, emailError, msg);
      return !msg;
    }

    function validateMessage() {
      var val = messageField.value.trim();
      var msg = val ? '' : text.messageRequired;
      setFieldError(messageField, messageError, msg);
      return !msg;
    }

    function clearAllErrors() {
      setFieldError(nameField, nameError, '');
      setFieldError(emailField, emailError, '');
      setFieldError(messageField, messageError, '');
    }

    function validateAll() {
      var firstInvalid = null;
      if (!validateName()) {
        firstInvalid = nameField;
      }
      if (!validateEmail() && !firstInvalid) {
        firstInvalid = emailField;
      }
      if (!validateMessage() && !firstInvalid) {
        firstInvalid = messageField;
      }
      return firstInvalid;
    }

    function hasAnyInvalidField() {
      return nameField.getAttribute('aria-invalid') === 'true'
        || emailField.getAttribute('aria-invalid') === 'true'
        || messageField.getAttribute('aria-invalid') === 'true';
    }

    function bindLiveClear(field, validator) {
      field.addEventListener('input', function () {
        if (field.getAttribute('aria-invalid') === 'true') {
          validator();
          if (!hasAnyInvalidField() && statusEl.textContent === text.validationSummary) {
            setStatus(statusEl, '', '');
          }
        }
      });
    }

    bindLiveClear(nameField, validateName);
    bindLiveClear(emailField, validateEmail);
    bindLiveClear(messageField, validateMessage);

    emailField.addEventListener('blur', function () {
      if (emailField.value.trim() !== '') {
        validateEmail();
      }
    });

    function restoreSubmittingState() {
      isSubmitting = false;
      submitBtn.disabled = false;
      submitBtn.textContent = defaultSubmitLabel;
      form.removeAttribute('aria-busy');
    }

    form.addEventListener('submit', function (event) {
      event.preventDefault();

      if (isSubmitting) {
        return;
      }

      var firstInvalid = validateAll();
      if (firstInvalid) {
        setStatus(statusEl, 'error', text.validationSummary);
        firstInvalid.focus();
        return;
      }

      // Silently accept honeypot-triggered submissions without hitting the backend.
      if (honeypotField && honeypotField.value.trim() !== '') {
        form.reset();
        clearAllErrors();
        setStatus(statusEl, 'success', text.successStatus);
        statusEl.focus();
        return;
      }

      var endpoint = (form.getAttribute('action') || '').trim();
      if (!endpoint || endpoint === 'FORM_ENDPOINT') {
        setStatus(statusEl, 'error', text.notConfigured);
        statusEl.focus();
        return;
      }

      isSubmitting = true;
      submitBtn.disabled = true;
      submitBtn.textContent = text.sendingButton;
      form.setAttribute('aria-busy', 'true');
      setStatus(statusEl, 'sending', text.sendingStatus);

      fetch(endpoint, {
        method: 'POST',
        body: new FormData(form),
        headers: {
          Accept: 'application/json'
        }
      }).then(function (response) {
        var contentType = (response.headers && response.headers.get('content-type')) || '';
        if (contentType.toLowerCase().indexOf('application/json') !== -1) {
          return response.json().catch(function () {
            return null;
          }).then(function (data) {
            return { ok: response.ok, data: data };
          });
        }
        return { ok: response.ok, data: null };
      }).then(function (result) {
        restoreSubmittingState();
        if (result.ok && (!result.data || result.data.success !== false)) {
          form.reset();
          clearAllErrors();
          setStatus(statusEl, 'success', text.successStatus);
        } else {
          setStatus(statusEl, 'error', text.errorStatus);
        }
        statusEl.focus();
      }).catch(function () {
        restoreSubmittingState();
        setStatus(statusEl, 'error', text.errorStatus);
        statusEl.focus();
      });
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initContactForm);
  } else {
    initContactForm();
  }
}());
