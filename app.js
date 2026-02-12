const tabs = document.querySelectorAll('.tab');
const panels = document.querySelectorAll('.panel');

const configFields = {
  baseUrl: document.getElementById('base-url'),
  accessKey: document.getElementById('access-key'),
  secretKey: document.getElementById('secret-key'),
};
const configStatus = document.getElementById('config-status');
const STORAGE_KEY = 'tenable.sc.config';

tabs.forEach((tab) => {
  tab.addEventListener('click', () => {
    tabs.forEach((t) => t.classList.remove('is-active'));
    panels.forEach((p) => p.classList.remove('is-active'));
    tab.classList.add('is-active');
    document.getElementById(tab.dataset.tab)?.classList.add('is-active');
  });
});

document.querySelectorAll('[data-open-modal]').forEach((btn) => {
  btn.addEventListener('click', () => {
    const modal = document.getElementById(btn.dataset.openModal);
    if (modal?.showModal) modal.showModal();
  });
});

function setStatus(message, ok = true) {
  if (!configStatus) return;
  configStatus.textContent = message;
  configStatus.style.color = ok ? '#1a7f37' : '#b42318';
}

function loadConfig() {
  const raw = localStorage.getItem(STORAGE_KEY);
  if (!raw) return;

  try {
    const cfg = JSON.parse(raw);
    configFields.baseUrl.value = cfg.baseUrl || '';
    configFields.accessKey.value = cfg.accessKey || '';
    configFields.secretKey.value = cfg.secretKey || '';
    setStatus('Wczytano konfigurację API z localStorage.');
  } catch {
    setStatus('Nie udało się odczytać konfiguracji.', false);
  }
}

function saveConfig() {
  const payload = {
    baseUrl: configFields.baseUrl.value.trim(),
    accessKey: configFields.accessKey.value.trim(),
    secretKey: configFields.secretKey.value.trim(),
  };

  if (!payload.baseUrl || !payload.accessKey || !payload.secretKey) {
    setStatus('Uzupełnij Base URL, Access Key i Secret Key.', false);
    return;
  }

  localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
  setStatus('Zapisano konfigurację API.');
}

function testConfig() {
  const { baseUrl, accessKey, secretKey } = {
    baseUrl: configFields.baseUrl.value.trim(),
    accessKey: configFields.accessKey.value.trim(),
    secretKey: configFields.secretKey.value.trim(),
  };

  if (!baseUrl || !accessKey || !secretKey) {
    setStatus('Najpierw wpisz dane API i zapisz konfigurację.', false);
    return;
  }

  setStatus('Dane wyglądają poprawnie (test lokalny UI).');
}

document.getElementById('save-config')?.addEventListener('click', saveConfig);
document.getElementById('test-config')?.addEventListener('click', testConfig);

loadConfig();
